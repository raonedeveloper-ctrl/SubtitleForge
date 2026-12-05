from __future__ import annotations

import re

from ..errors import ParseError
from ..models import SubtitleCue, SubtitleDocument, SubtitleFormat
from ..utils import format_timestamp, normalize_newlines, parse_timestamp, strip_utf8_bom
from .base import BaseParser

TIMELINE_RE = re.compile(
    r"^(?P<start>(?:\d{2,}:)?\d{2}:\d{2}\.\d{1,3})\s*-->\s*"
    r"(?P<end>(?:\d{2,}:)?\d{2}:\d{2}\.\d{1,3})(?P<settings>.*)$"
)


class VTTParser(BaseParser):
    format = SubtitleFormat.VTT

    def parse(self, text: str, *, source_name: str | None = None) -> SubtitleDocument:
        normalized = normalize_newlines(strip_utf8_bom(text))
        if not normalized.strip():
            return SubtitleDocument(
                cues=[], format=self.format, source_name=source_name, metadata={"empty": True}
            )

        lines = normalized.split("\n")
        # Find WEBVTT header
        if not lines or not lines[0].lstrip("\ufeff").strip().upper().startswith("WEBVTT"):
            # Some VTT files may be missing header; be lenient but record
            header_lines: list[str] = []
            body_start = 0
            parse_issues = ["Missing WEBVTT header; parsed leniently"]
        else:
            # Header ends at first blank line
            header_lines = []
            i = 0
            while i < len(lines):
                header_lines.append(lines[i])
                if lines[i].strip() == "":
                    i += 1
                    break
                # if next line is blank
                if i + 1 < len(lines) and lines[i + 1].strip() == "":
                    i += 2
                    break
                i += 1
            body_start = i
            parse_issues = []

        body = "\n".join(lines[body_start:]).strip("\n")
        blocks = re.split(r"\n\s*\n+", body) if body.strip() else []
        cues: list[SubtitleCue] = []
        notes: list[str] = []
        styles: list[str] = []

        for block in blocks:
            raw_lines = block.split("\n")
            # trim outer empties
            while raw_lines and raw_lines[0].strip() == "":
                raw_lines.pop(0)
            while raw_lines and raw_lines[-1].strip() == "":
                raw_lines.pop()
            if not raw_lines:
                continue

            first = raw_lines[0].strip()
            upper = first.upper()
            if upper.startswith("NOTE"):
                notes.append("\n".join(raw_lines))
                continue
            if upper.startswith("STYLE"):
                styles.append("\n".join(raw_lines))
                continue
            if upper.startswith("REGION"):
                # Preserve as metadata note; not fully modeled
                notes.append("\n".join(raw_lines))
                parse_issues.append(
                    "REGION block preserved as metadata; region rendering is not fully modeled"
                )
                continue

            # Cue block: optional identifier, then timeline
            timeline_idx = None
            for i, line in enumerate(raw_lines[:3]):
                if "-->" in line:
                    timeline_idx = i
                    break
            if timeline_idx is None:
                parse_issues.append("Skipped block without timestamp line")
                continue

            cue_id = None
            if timeline_idx == 1:
                cue_id = raw_lines[0].strip() or None
            elif timeline_idx > 1:
                # Unusual; join as cue id
                cue_id = " ".join(line.strip() for line in raw_lines[:timeline_idx]).strip() or None

            m = TIMELINE_RE.match(raw_lines[timeline_idx].strip())
            if not m:
                parse_issues.append(
                    f"Malformed VTT timestamp line: {raw_lines[timeline_idx].strip()!r}"
                )
                continue
            try:
                start_ms = parse_timestamp(m.group("start"), source_format="vtt")
                end_ms = parse_timestamp(m.group("end"), source_format="vtt")
            except Exception as exc:
                parse_issues.append(str(exc))
                continue

            settings_str = m.group("settings").strip()
            cue_settings: dict[str, str] = {}
            if settings_str:
                for part in settings_str.split():
                    if ":" in part:
                        k, v = part.split(":", 1)
                        cue_settings[k.strip()] = v.strip()
                    else:
                        cue_settings[part] = "true"

            text_lines = raw_lines[timeline_idx + 1 :]
            cue_text = "\n".join(text_lines).rstrip()
            cues.append(
                SubtitleCue(
                    index=len(cues) + 1,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=cue_text,
                    settings={"vtt_cue_id": cue_id, "vtt_settings": cue_settings},
                )
            )

        if not cues and body.strip():
            # maybe it was a single cue without blank separation after header
            # try parsing the whole thing as cues
            maybe = self._parse_fallback(body, parse_issues)
            cues.extend(maybe)

        if not cues and body.strip() and not notes and not styles:
            raise ParseError("No valid VTT cues were found in the file")

        header = "\n".join(header_lines).rstrip() if header_lines else "WEBVTT"
        doc = SubtitleDocument(
            cues=cues,
            format=self.format,
            source_name=source_name,
            header=header,
            styles=styles,
            metadata={"parse_issues": parse_issues, "notes": notes},
        )
        doc.reindex()
        return doc

    def _parse_fallback(self, body: str, parse_issues: list[str]) -> list[SubtitleCue]:
        # Attempt to parse cue lines directly
        cues: list[SubtitleCue] = []
        lines = body.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if "-->" in line:
                m = TIMELINE_RE.match(line)
                if m:
                    try:
                        start_ms = parse_timestamp(m.group("start"), source_format="vtt")
                        end_ms = parse_timestamp(m.group("end"), source_format="vtt")
                        i += 1
                        text_lines = []
                        while i < len(lines) and lines[i].strip() != "" and "-->" not in lines[i]:
                            text_lines.append(lines[i])
                            i += 1
                        cues.append(
                            SubtitleCue(
                                index=len(cues) + 1,
                                start_ms=start_ms,
                                end_ms=end_ms,
                                text="\n".join(text_lines).rstrip(),
                                settings={"vtt_settings": {}},
                            )
                        )
                        continue
                    except Exception:
                        parse_issues.append(f"Fallback parse failed at line: {line!r}")
            i += 1
        return cues

    def render(self, document: SubtitleDocument) -> str:
        out: list[str] = ["WEBVTT", ""]
        # Preserve simple style blocks if they exist
        for style in document.styles:
            if style.strip():
                out.append(style.strip())
                out.append("")

        for cue in document.cues:
            start = format_timestamp(cue.start_ms, target_format="vtt")
            end = format_timestamp(cue.end_ms, target_format="vtt")
            settings = cue.settings.get("vtt_settings") or {}
            settings_str = ""
            if isinstance(settings, dict) and settings:
                parts = []
                for k, v in settings.items():
                    if v == "true":
                        parts.append(str(k))
                    else:
                        parts.append(f"{k}:{v}")
                settings_str = " " + " ".join(parts)
            cue_id = cue.settings.get("vtt_cue_id")
            if cue_id:
                out.append(str(cue_id))
            out.append(f"{start} --> {end}{settings_str}")
            text = cue.text.replace("\r\n", "\n").replace("\r", "\n")
            if text:
                out.extend(text.split("\n"))
            else:
                out.append("")  # empty cue text line
            out.append("")
        return "\n".join(out).rstrip() + "\n"

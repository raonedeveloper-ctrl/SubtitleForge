from __future__ import annotations

import re

from ..errors import ParseError
from ..models import SubtitleCue, SubtitleDocument, SubtitleFormat
from ..utils import format_ass_timestamp, normalize_newlines, parse_ass_timestamp, strip_utf8_bom
from .base import BaseParser

OVERRIDE_TAG_RE = re.compile(r"\{[^}]*\}")
ASS_NEWLINE_RE = re.compile(r"\\[Nn]")
ASS_HARD_SPACE_RE = re.compile(r"\\h")


def _strip_ass_tags(text: str) -> str:
    # Convert \N/\n to newlines, \h to non-breaking space, remove {...} tags
    text = ASS_NEWLINE_RE.sub("\n", text)
    text = ASS_HARD_SPACE_RE.sub("\u00a0", text)
    text = OVERRIDE_TAG_RE.sub("", text)
    return text


def _escape_ass_text(text: str) -> str:
    # Minimal escaping for plain text going into ASS
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N")


class ASSParser(BaseParser):
    def __init__(self, format: SubtitleFormat = SubtitleFormat.ASS):
        self.format = format

    def parse(self, text: str, *, source_name: str | None = None) -> SubtitleDocument:
        normalized = normalize_newlines(strip_utf8_bom(text))
        if not normalized.strip():
            return SubtitleDocument(
                cues=[], format=self.format, source_name=source_name, metadata={"empty": True}
            )

        lines = normalized.split("\n")
        section = None
        script_info: list[str] = []
        styles: list[str] = []
        events_format: list[str] | None = None
        cues: list[SubtitleCue] = []
        parse_issues: list[str] = []
        other_sections: dict[str, list[str]] = {}
        current_other: str | None = None

        for raw in lines:
            line = raw.rstrip("\n")
            stripped = line.strip()
            if not stripped:
                # keep blank lines inside sections? mostly ignore
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped.upper()
                if section not in {"[SCRIPT INFO]", "[V4+ STYLES]", "[V4 STYLES]", "[EVENTS]"}:
                    current_other = stripped
                    other_sections.setdefault(current_other, [])
                else:
                    current_other = None
                continue

            if section == "[SCRIPT INFO]":
                script_info.append(line)
                continue
            if section in {"[V4+ STYLES]", "[V4 STYLES]"}:
                styles.append(line)
                continue
            if section == "[EVENTS]":
                if stripped.lower().startswith("format:"):
                    fmt = stripped.split(":", 1)[1]
                    events_format = [f.strip() for f in fmt.split(",")]
                    continue
                if stripped.lower().startswith("dialogue:") or stripped.lower().startswith(
                    "comment:"
                ):
                    kind, payload = stripped.split(":", 1)
                    kind = kind.strip().lower()
                    if kind != "dialogue":
                        # keep comments in metadata
                        continue
                    if not events_format:
                        # default common format
                        events_format = [
                            "Layer",
                            "Start",
                            "End",
                            "Style",
                            "Name",
                            "MarginL",
                            "MarginR",
                            "MarginV",
                            "Effect",
                            "Text",
                        ]
                        parse_issues.append("Missing Events Format line; used default ASS format")
                    # Split into len(events_format) fields; Text is last and may contain commas
                    n = len(events_format)
                    parts = payload.split(",", n - 1)
                    parts = [p.strip() for p in parts]
                    if len(parts) < n:
                        parts += [""] * (n - len(parts))
                    record = dict(zip(events_format, parts, strict=False))
                    try:
                        start_ms = parse_ass_timestamp(record.get("Start", ""))
                        end_ms = parse_ass_timestamp(record.get("End", ""))
                    except Exception as exc:
                        parse_issues.append(f"Skipped dialogue with invalid timestamp: {exc}")
                        continue
                    raw_text = record.get("Text", "")
                    plain = _strip_ass_tags(raw_text).strip()
                    cue = SubtitleCue(
                        index=len(cues) + 1,
                        start_ms=start_ms,
                        end_ms=end_ms,
                        text=plain,
                        style=(record.get("Style") or None),
                        settings={
                            "ass_kind": "Dialogue",
                            "ass_layer": record.get("Layer", "0"),
                            "ass_name": record.get("Name", ""),
                            "ass_margin_l": record.get("MarginL", "0"),
                            "ass_margin_r": record.get("MarginR", "0"),
                            "ass_margin_v": record.get("MarginV", "0"),
                            "ass_effect": record.get("Effect", ""),
                            "ass_text_raw": raw_text,
                        },
                    )
                    cues.append(cue)
                    continue
                # unknown events line
                continue

            if current_other:
                other_sections.setdefault(current_other, []).append(line)

        if (
            not cues
            and ("[EVENTS]" not in [s.upper() for s in other_sections])
            and not any(line.strip().lower().startswith("dialogue:") for line in lines)
        ):
            # Could still be an ASS-like file with no dialogues
            if "[script info]" in normalized.lower() or "[events]" in normalized.lower():
                pass
            else:
                raise ParseError("No valid ASS/SSA content was found in the file")

        header = "[Script Info]\n" + "\n".join(script_info) if script_info else "[Script Info]"
        doc = SubtitleDocument(
            cues=cues,
            format=self.format,
            source_name=source_name,
            header=header,
            styles=styles,
            metadata={
                "parse_issues": parse_issues,
                "events_format": events_format
                or [
                    "Layer",
                    "Start",
                    "End",
                    "Style",
                    "Name",
                    "MarginL",
                    "MarginR",
                    "MarginV",
                    "Effect",
                    "Text",
                ],
                "other_sections": other_sections,
                "script_info": script_info,
            },
        )
        doc.reindex()
        return doc

    def render(self, document: SubtitleDocument) -> str:
        # Render as ASS (v4+). Preserve script info/styles when available.
        script_info = document.metadata.get("script_info")
        if isinstance(script_info, list) and script_info:
            script_block = "[Script Info]\n" + "\n".join(script_info)
        elif document.header:
            script_block = document.header
        else:
            script_block = (
                "[Script Info]\n"
                "ScriptType: v4.00+\n"
                "PlayResX: 1920\n"
                "PlayResY: 1080\n"
                "ScaledBorderAndShadow: yes\n"
                "WrapStyle: 2\n"
                "YCbCr Matrix: TV.601"
            )

        styles = document.styles
        if not styles:
            styles = [
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
                "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                "Alignment, MarginL, MarginR, MarginV, Encoding",
                "Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,"
                "0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1",
            ]

        events_format = document.metadata.get("events_format") or [
            "Layer",
            "Start",
            "End",
            "Style",
            "Name",
            "MarginL",
            "MarginR",
            "MarginV",
            "Effect",
            "Text",
        ]
        if not isinstance(events_format, list):
            events_format = [
                "Layer",
                "Start",
                "End",
                "Style",
                "Name",
                "MarginL",
                "MarginR",
                "MarginV",
                "Effect",
                "Text",
            ]

        # ASS requires the Text field to be last because it may contain commas.
        events_format = [key for key in events_format if key != "Text"] + ["Text"]

        out: list[str] = []
        out.append(script_block.rstrip())
        out.append("")
        out.append("[V4+ Styles]")
        out.extend(styles)
        out.append("")
        out.append("[Events]")
        out.append("Format: " + ", ".join(events_format))

        for cue in document.cues:
            start = format_ass_timestamp(cue.start_ms)
            end = format_ass_timestamp(cue.end_ms)
            settings = cue.settings or {}
            raw_text = settings.get("ass_text_raw")
            if raw_text is None:
                raw_text = _escape_ass_text(cue.text or "")
            record = {
                "Layer": str(settings.get("ass_layer", "0")),
                "Start": start,
                "End": end,
                "Style": str(cue.style or settings.get("ass_style", "Default")),
                "Name": str(settings.get("ass_name", "")),
                "MarginL": str(settings.get("ass_margin_l", "0")),
                "MarginR": str(settings.get("ass_margin_r", "0")),
                "MarginV": str(settings.get("ass_margin_v", "0")),
                "Effect": str(settings.get("ass_effect", "")),
                "Text": str(raw_text),
            }
            # Render in format order; Text must be last in our format
            values: list[str] = []
            for key in events_format:
                if key == "Text":
                    continue
                values.append(record.get(key, ""))
            # Ensure Text is last
            values.append(record.get("Text", ""))
            out.append("Dialogue: " + ",".join(values))

        return "\n".join(out).rstrip() + "\n"

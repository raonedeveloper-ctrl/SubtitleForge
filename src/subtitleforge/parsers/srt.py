from __future__ import annotations

import re

from ..errors import ParseError
from ..models import SubtitleCue, SubtitleDocument, SubtitleFormat
from ..utils import format_timestamp, normalize_newlines, parse_timestamp, strip_utf8_bom
from .base import BaseParser

TIMELINE_RE = re.compile(
    r"^(?P<start>\d{1,2}:\d{2}:\d{2}[,\.]\d{1,3})\s*-->\s*(?P<end>\d{1,2}:\d{2}:\d{2}[,\.]\d{1,3})(?P<trailing>.*)$"
)


class SRTParser(BaseParser):
    format = SubtitleFormat.SRT

    def parse(self, text: str, *, source_name: str | None = None) -> SubtitleDocument:
        normalized = normalize_newlines(strip_utf8_bom(text)).strip("\n")
        if not normalized.strip():
            return SubtitleDocument(
                cues=[], format=self.format, source_name=source_name, metadata={"empty": True}
            )

        # Split on blank lines (one or more)
        blocks = re.split(r"\n\s*\n+", normalized)
        cues: list[SubtitleCue] = []
        issues: list[str] = []

        for block_index, block in enumerate(blocks, start=1):
            lines = [ln for ln in block.split("\n") if ln is not None]
            # remove leading/trailing empty lines
            while lines and lines[0].strip() == "":
                lines.pop(0)
            while lines and lines[-1].strip() == "":
                lines.pop()
            if not lines:
                continue

            # Find timeline line
            timeline_idx = None
            for i, line in enumerate(lines[:3]):  # usually 0 or 1
                if "-->" in line:
                    timeline_idx = i
                    break
            if timeline_idx is None:
                # Try to be forgiving: skip blocks without timeline but record
                issues.append(f"Block {block_index}: missing timestamp line")
                continue

            timeline_line = lines[timeline_idx].strip()
            m = TIMELINE_RE.match(timeline_line)
            if not m:
                issues.append(f"Block {block_index}: malformed timestamp line")
                continue

            try:
                start_ms = parse_timestamp(m.group("start"), source_format="srt")
                end_ms = parse_timestamp(m.group("end"), source_format="srt")
            except Exception as exc:
                issues.append(f"Block {block_index}: {exc}")
                continue

            # Determine index
            cue_index = len(cues) + 1
            if timeline_idx > 0:
                # Possible numeric index line
                candidate = lines[timeline_idx - 1].strip()
                if candidate.isdigit():
                    try:
                        cue_index = int(candidate)
                    except ValueError:
                        cue_index = len(cues) + 1

            text_lines = lines[timeline_idx + 1 :]
            cue_text = "\n".join(text_lines).rstrip()
            cues.append(
                SubtitleCue(
                    index=cue_index,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=cue_text,
                    settings={"raw_timeline_trailing": m.group("trailing").strip()},
                )
            )

        if not cues and normalized.strip():
            # If we saw something but parsed nothing, it's a parse error
            raise ParseError("No valid SRT cues were found in the file")

        doc = SubtitleDocument(
            cues=cues,
            format=self.format,
            source_name=source_name,
            metadata={"parse_issues": issues},
        )
        # normalize indexes to sequential order for internal consistency
        doc.reindex()
        return doc

    def render(self, document: SubtitleDocument) -> str:
        lines: list[str] = []
        for i, cue in enumerate(document.cues, start=1):
            start = format_timestamp(cue.start_ms, target_format="srt")
            end = format_timestamp(cue.end_ms, target_format="srt")
            lines.append(str(i))
            lines.append(f"{start} --> {end}")
            text = cue.text.replace("\r\n", "\n").replace("\r", "\n")
            if text:
                lines.extend(text.split("\n"))
            lines.append("")  # blank separator
        return "\n".join(lines).rstrip() + "\n"

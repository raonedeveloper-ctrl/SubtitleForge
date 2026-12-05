from __future__ import annotations

from pathlib import Path

from ..errors import ParseError, UnsupportedFormatError, ValidationError
from ..models import SubtitleDocument, SubtitleFormat
from ..utils import (
    MAX_CUES,
    MAX_UPLOAD_BYTES,
    guess_format_from_name,
    is_binary_data,
    normalize_newlines,
    read_text_bytes,
    strip_utf8_bom,
)


class BaseParser:
    format: SubtitleFormat

    def parse(self, text: str, *, source_name: str | None = None) -> SubtitleDocument:
        raise NotImplementedError

    def render(self, document: SubtitleDocument) -> str:
        raise NotImplementedError


def get_parser(fmt: SubtitleFormat | str) -> BaseParser:
    from .ass import ASSParser
    from .srt import SRTParser
    from .vtt import VTTParser

    format_obj = fmt if isinstance(fmt, SubtitleFormat) else SubtitleFormat.from_string(fmt)
    if format_obj == SubtitleFormat.SRT:
        return SRTParser()
    if format_obj == SubtitleFormat.VTT:
        return VTTParser()
    if format_obj in {SubtitleFormat.ASS, SubtitleFormat.SSA}:
        return ASSParser(format=format_obj)
    raise UnsupportedFormatError(f"No parser for format: {fmt}")


def detect_format(name: str | None, content: str) -> SubtitleFormat:
    if name:
        guessed = guess_format_from_name(name)
        if guessed:
            return SubtitleFormat.from_string(guessed)

    stripped = strip_utf8_bom(content).lstrip()
    first = stripped.splitlines()[0].strip().upper() if stripped else ""
    if first.startswith("WEBVTT"):
        return SubtitleFormat.VTT
    if "[SCRIPT INFO]" in stripped.upper() or "[EVENTS]" in stripped.upper():
        # Distinguish SSA/ASS loosely; default to ASS
        if "SCRIPTTYPE: V4.00+" in stripped.upper() or stripped.lower().endswith(".ass"):
            return SubtitleFormat.ASS
        return SubtitleFormat.ASS
    # SRT heuristic: number line + timestamp with -->
    lines = normalize_newlines(stripped).split("\n")
    for i in range(min(len(lines), 10)):
        if "-->" in lines[i] and "," in lines[i]:
            return SubtitleFormat.SRT
        if lines[i].strip().isdigit() and i + 1 < len(lines) and "-->" in lines[i + 1]:
            return SubtitleFormat.SRT
    # VTT timestamp style
    for i in range(min(len(lines), 20)):
        if "-->" in lines[i] and "." in lines[i]:
            return SubtitleFormat.VTT
    raise UnsupportedFormatError(
        "Could not detect subtitle format. Please specify the format explicitly."
    )


def parse_subtitle_text(
    text: str,
    *,
    source_name: str | None = None,
    fmt: SubtitleFormat | str | None = None,
) -> SubtitleDocument:
    if not isinstance(text, str):
        raise ValidationError("Subtitle content must be text")
    normalized = normalize_newlines(strip_utf8_bom(text))
    if len(normalized.strip()) == 0:
        # Empty file: return empty doc but keep format if known
        format_obj = (
            fmt
            if isinstance(fmt, SubtitleFormat)
            else SubtitleFormat.from_string(fmt)
            if fmt
            else (
                SubtitleFormat.from_string(guess_format_from_name(source_name) or "srt")
                if source_name and guess_format_from_name(source_name)
                else SubtitleFormat.SRT
            )
        )
        return SubtitleDocument(
            cues=[], format=format_obj, source_name=source_name, metadata={"empty": True}
        )

    format_obj = (
        fmt
        if isinstance(fmt, SubtitleFormat)
        else SubtitleFormat.from_string(fmt)
        if fmt
        else detect_format(source_name, normalized)
    )
    parser = get_parser(format_obj)
    doc = parser.parse(normalized, source_name=source_name)
    doc.format = format_obj
    doc.source_name = source_name
    if len(doc.cues) > MAX_CUES:
        raise ParseError(f"Subtitle file contains too many cues ({len(doc.cues)} > {MAX_CUES})")
    return doc


def read_subtitle_file(path: Path, *, fmt: SubtitleFormat | str | None = None) -> SubtitleDocument:
    if not path.exists() or not path.is_file():
        raise ParseError(f"File not found: {path}")
    data = path.read_bytes()
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValidationError(
            f"File is too large ({len(data)} bytes). Maximum supported size is {MAX_UPLOAD_BYTES} bytes."
        )
    if is_binary_data(data):
        raise ParseError("File appears to be binary, not a supported subtitle text file")
    text, info = read_text_bytes(data)
    doc = parse_subtitle_text(text, source_name=path.name, fmt=fmt)
    doc.metadata.update({"encoding": info.get("encoding"), "bom": info.get("bom")})
    return doc

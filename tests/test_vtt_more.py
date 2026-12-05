from __future__ import annotations

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers.base import parse_subtitle_text
from subtitleforge.parsers.vtt import VTTParser


def test_vtt_missing_header_is_parsed_leniently() -> None:
    doc = VTTParser().parse("00:00:01.000 --> 00:00:02.000\nHello\n")
    assert len(doc.cues) == 1
    assert any("header" in issue.lower() for issue in doc.metadata["parse_issues"])


def test_vtt_note_and_style_blocks_are_preserved() -> None:
    text = """WEBVTT

NOTE keep this comment

STYLE
::cue { color: yellow; }

00:00:01.000 --> 00:00:02.000
Hello
"""
    doc = VTTParser().parse(text)
    assert len(doc.cues) == 1
    assert any("keep this comment" in note for note in doc.metadata["notes"])
    assert doc.styles


def test_vtt_malformed_block_is_skipped_with_issue() -> None:
    text = """WEBVTT

00:00:01.000 -> 00:00:02.000
Bad arrow

00:00:03.000 --> 00:00:04.000
Good
"""
    doc = VTTParser().parse(text)
    assert len(doc.cues) == 1
    assert doc.cues[0].text == "Good"
    assert doc.metadata["parse_issues"]


def test_empty_file_keeps_known_format() -> None:
    doc = parse_subtitle_text("", source_name="empty.vtt")
    assert doc.format == SubtitleFormat.VTT
    assert doc.cues == []
    assert doc.metadata.get("empty") is True

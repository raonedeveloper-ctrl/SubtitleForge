from __future__ import annotations

import pytest

from subtitleforge.errors import ParseError
from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers.base import detect_format, parse_subtitle_text
from subtitleforge.utils import format_timestamp, parse_timestamp


def test_parse_and_format_timestamp_round_trip() -> None:
    ms = parse_timestamp("01:02:03,456", source_format="srt")
    assert ms == ((1 * 3600 + 2 * 60 + 3) * 1000 + 456)
    assert format_timestamp(ms, target_format="srt") == "01:02:03,456"
    assert format_timestamp(ms, target_format="vtt") == "01:02:03.456"


def test_parse_vtt_short_timestamp() -> None:
    assert parse_timestamp("02:03.400", source_format="vtt") == 123400


def test_invalid_timestamp_raises() -> None:
    with pytest.raises(ParseError):
        parse_timestamp("nope", source_format="srt")


def test_detect_format() -> None:
    assert detect_format("a.srt", "1\n00:00:01,000 --> 00:00:02,000\nHi") == SubtitleFormat.SRT
    assert (
        detect_format("a.vtt", "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi") == SubtitleFormat.VTT
    )
    assert detect_format("a.ass", "[Script Info]\n[Events]") == SubtitleFormat.ASS


def test_parse_subtitle_text_unicode() -> None:
    text = "1\n00:00:01,000 --> 00:00:02,000\nनमस्ते दुनिया\n\n"
    doc = parse_subtitle_text(text, source_name="hi.srt")
    assert doc.cues[0].text == "नमस्ते दुनिया"

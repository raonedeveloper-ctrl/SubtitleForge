from __future__ import annotations

import textwrap

import pytest

from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat


@pytest.fixture
def sample_srt_text() -> str:
    return textwrap.dedent(
        """\
        1
        00:00:01,000 --> 00:00:02,000
        Hello world

        2
        00:00:03,500 --> 00:00:05,000
        Second line
        with two lines
        """
    )


@pytest.fixture
def sample_vtt_text() -> str:
    return textwrap.dedent(
        """\
        WEBVTT

        00:00:01.000 --> 00:00:02.000
        Hello world

        00:00:03.500 --> 00:00:05.000
        Second line
        with two lines
        """
    )


@pytest.fixture
def sample_ass_text() -> str:
    return textwrap.dedent(
        """\
        [Script Info]
        ScriptType: v4.00+
        PlayResX: 1920
        PlayResY: 1080

        [V4+ Styles]
        Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
        Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1

        [Events]
        Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
        Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello world
        Dialogue: 0,0:00:03.50,0:00:05.00,Default,,0,0,0,,Second line\\Nwith two lines
        """
    )


@pytest.fixture
def sample_document() -> SubtitleDocument:
    return SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=1000, end_ms=2000, text="Hello world"),
            SubtitleCue(index=2, start_ms=3500, end_ms=5000, text="Second line\nwith two lines"),
        ],
        format=SubtitleFormat.SRT,
        source_name="sample.srt",
    )


@pytest.fixture
def malformed_srt_text() -> str:
    return textwrap.dedent(
        """\
        1
        00:00:02,000 --> 00:00:01,000
        Bad timing

        2
        00:00:03,000 --> 00:00:04,000

        3
        00:00:03,500 --> 00:00:04,500
        Overlap
        """
    )

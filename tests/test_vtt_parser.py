from __future__ import annotations

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers.vtt import VTTParser


def test_parse_vtt_basic(sample_vtt_text: str) -> None:
    doc = VTTParser().parse(sample_vtt_text, source_name="sample.vtt")
    assert doc.format == SubtitleFormat.VTT
    assert len(doc.cues) == 2
    assert doc.cues[0].start_ms == 1000
    assert doc.cues[0].end_ms == 2000
    assert doc.cues[0].text == "Hello world"


def test_render_vtt_includes_header() -> None:
    parser = VTTParser()
    doc = parser.parse("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi\n")
    out = parser.render(doc)
    assert out.startswith("WEBVTT")
    assert "00:00:01.000 --> 00:00:02.000" in out


def test_vtt_with_settings_and_cue_id() -> None:
    text = """WEBVTT

intro
00:00:01.000 --> 00:00:02.000 align:start position:10%
Hello
"""
    doc = VTTParser().parse(text)
    assert len(doc.cues) == 1
    assert doc.cues[0].settings.get("vtt_cue_id") == "intro"
    assert doc.cues[0].settings.get("vtt_settings", {}).get("align") == "start"


def test_vtt_mm_ss_timestamp() -> None:
    text = """WEBVTT

00:01.500 --> 00:03.000
Short form
"""
    doc = VTTParser().parse(text)
    assert doc.cues[0].start_ms == 1500
    assert doc.cues[0].end_ms == 3000

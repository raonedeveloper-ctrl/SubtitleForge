from __future__ import annotations

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers.srt import SRTParser


def test_parse_srt_basic(sample_srt_text: str) -> None:
    doc = SRTParser().parse(sample_srt_text, source_name="sample.srt")
    assert doc.format == SubtitleFormat.SRT
    assert len(doc.cues) == 2
    assert doc.cues[0].start_ms == 1000
    assert doc.cues[0].end_ms == 2000
    assert doc.cues[0].text == "Hello world"
    assert doc.cues[1].text == "Second line\nwith two lines"


def test_render_srt_round_trip(sample_srt_text: str) -> None:
    parser = SRTParser()
    doc = parser.parse(sample_srt_text)
    rendered = parser.render(doc)
    assert "00:00:01,000 --> 00:00:02,000" in rendered
    assert "Hello world" in rendered
    # round trip parse
    doc2 = parser.parse(rendered)
    assert len(doc2.cues) == 2
    assert doc2.cues[1].text == "Second line\nwith two lines"


def test_parse_srt_with_bom_and_crlf() -> None:
    text = "\ufeff1\r\n00:00:01,000 --> 00:00:02,000\r\nHi\r\n\r\n"
    doc = SRTParser().parse(text)
    assert len(doc.cues) == 1
    assert doc.cues[0].text == "Hi"


def test_parse_srt_skips_malformed_block_but_keeps_valid() -> None:
    text = """1
00:00:01,000 --> 00:00:02,000
Good

oops
not a timestamp

2
00:00:03,000 --> 00:00:04,000
Also good
"""
    doc = SRTParser().parse(text)
    assert len(doc.cues) == 2
    assert doc.cues[0].text == "Good"
    assert doc.cues[1].text == "Also good"

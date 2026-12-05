from __future__ import annotations

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers.ass import ASSParser


def test_parse_ass_basic(sample_ass_text: str) -> None:
    doc = ASSParser().parse(sample_ass_text, source_name="sample.ass")
    assert doc.format == SubtitleFormat.ASS
    assert len(doc.cues) == 2
    assert doc.cues[0].start_ms == 1000
    assert doc.cues[0].end_ms == 2000
    assert doc.cues[0].text == "Hello world"
    # \N becomes newline
    assert doc.cues[1].text == "Second line\nwith two lines"


def test_ass_round_trip_preserves_dialogues(sample_ass_text: str) -> None:
    parser = ASSParser()
    doc = parser.parse(sample_ass_text)
    rendered = parser.render(doc)
    assert "[Events]" in rendered
    assert "Dialogue:" in rendered
    doc2 = parser.parse(rendered)
    assert len(doc2.cues) == 2
    assert doc2.cues[1].start_ms == 3500


def test_ass_strips_override_tags() -> None:
    text = """[Script Info]
ScriptType: v4.00+

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\b1}Bold{\\b0} text
"""
    doc = ASSParser().parse(text)
    assert doc.cues[0].text == "Bold text"

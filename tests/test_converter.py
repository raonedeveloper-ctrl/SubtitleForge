from __future__ import annotations

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers import parse_subtitle_text
from subtitleforge.services.converter import SubtitleConverter


def test_convert_srt_to_vtt(sample_srt_text: str) -> None:
    result = SubtitleConverter().convert_text(sample_srt_text, "vtt", source_name="movie.srt")
    assert result.output_name == "movie.vtt"
    assert result.output_text.startswith("WEBVTT")
    assert "00:00:01.000 --> 00:00:02.000" in result.output_text


def test_convert_vtt_to_srt(sample_vtt_text: str) -> None:
    result = SubtitleConverter().convert_text(sample_vtt_text, "srt", source_name="movie.vtt")
    assert result.output_name == "movie.srt"
    assert "00:00:01,000 --> 00:00:02,000" in result.output_text


def test_convert_ass_to_srt_warns_about_styling(sample_ass_text: str) -> None:
    result = SubtitleConverter().convert_text(sample_ass_text, "srt", source_name="ep.ass")
    assert result.output_name == "ep.srt"
    assert any("styling" in w.lower() for w in result.warnings)
    assert "Hello world" in result.output_text


def test_convert_srt_to_ass(sample_srt_text: str) -> None:
    result = SubtitleConverter().convert_text(sample_srt_text, "ass", source_name="movie.srt")
    assert result.output_name == "movie.ass"
    assert "[Events]" in result.output_text
    assert "Dialogue:" in result.output_text


def test_convert_preserves_cue_count(sample_srt_text: str) -> None:
    result = SubtitleConverter().convert_text(sample_srt_text, "vtt", source_name="x.srt")
    doc = parse_subtitle_text(result.output_text, fmt=SubtitleFormat.VTT)
    assert len(doc.cues) == 2

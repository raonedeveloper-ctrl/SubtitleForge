from __future__ import annotations

from pathlib import Path

import pytest

from subtitleforge.models import SubtitleFormat
from subtitleforge.parsers import read_subtitle_file
from subtitleforge.services.converter import SubtitleConverter
from subtitleforge.services.validator import SubtitleValidator

FIXTURES = Path(__file__).parent / "fixtures" / "samples"


@pytest.mark.parametrize(
    ("name", "expected_format", "expected_cues"),
    [
        ("workshop.srt", SubtitleFormat.SRT, 3),
        ("workshop.vtt", SubtitleFormat.VTT, 3),
        ("workshop.ass", SubtitleFormat.ASS, 3),
        ("multilingual.srt", SubtitleFormat.SRT, 3),
    ],
)
def test_sample_fixtures_parse(
    name: str, expected_format: SubtitleFormat, expected_cues: int
) -> None:
    doc = read_subtitle_file(FIXTURES / name)
    assert doc.format == expected_format
    assert len(doc.cues) == expected_cues


def test_multilingual_fixture_preserves_unicode() -> None:
    doc = read_subtitle_file(FIXTURES / "multilingual.srt")
    assert "नमस्ते" in doc.cues[0].text
    assert "日本語" in doc.cues[1].text
    assert "مرحبا" in doc.cues[2].text

    result = SubtitleConverter().convert_document(doc, SubtitleFormat.VTT)
    assert "नमस्ते" in result.output_text
    assert "日本語" in result.output_text


def test_broken_fixture_is_reported() -> None:
    doc = read_subtitle_file(FIXTURES / "broken.srt")
    report = SubtitleValidator().validate_document(doc, source_name="broken.srt")
    codes = {issue.code for issue in report.issues}
    assert "END_BEFORE_START" in codes
    assert "EMPTY_CUE_TEXT" in codes
    assert "OVERLAP" in codes
    assert "LONG_LINE" in codes
    assert report.ok is False


def test_ass_fixture_round_trip() -> None:
    doc = read_subtitle_file(FIXTURES / "workshop.ass")
    result = SubtitleConverter().convert_document(doc, SubtitleFormat.SRT)
    assert "Welcome back to the workshop." in result.output_text
    # override tags are stripped in plain text conversion
    assert "{\\i1}" not in result.output_text
    assert "Today we're building a small" in result.output_text

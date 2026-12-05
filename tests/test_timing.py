from __future__ import annotations

import pytest

from subtitleforge.errors import ValidationError
from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat
from subtitleforge.services.timing import SubtitleTiming


def test_apply_positive_offset(sample_document: SubtitleDocument) -> None:
    result = SubtitleTiming().apply_offset(sample_document, 1500)
    assert result.document.cues[0].start_ms == 2500
    assert result.document.cues[0].end_ms == 3500
    assert result.clamped_cues == 0


def test_apply_negative_offset_clamps(sample_document: SubtitleDocument) -> None:
    result = SubtitleTiming().apply_offset(sample_document, -2000)
    # first cue would go negative; clamped to 0 preserving duration
    assert result.document.cues[0].start_ms == 0
    assert result.document.cues[0].end_ms == 1000
    assert result.clamped_cues >= 1
    assert len(result.warnings) > 0


def test_apply_negative_offset_no_negative_timestamps() -> None:
    doc = SubtitleDocument(
        cues=[SubtitleCue(index=1, start_ms=500, end_ms=1000, text="Hi")],
        format=SubtitleFormat.SRT,
    )
    result = SubtitleTiming().apply_offset(doc, -1000)
    assert result.document.cues[0].start_ms >= 0
    assert result.document.cues[0].end_ms >= result.document.cues[0].start_ms


def test_fps_conversion() -> None:
    doc = SubtitleDocument(
        cues=[SubtitleCue(index=1, start_ms=1000, end_ms=2000, text="Hi")],
        format=SubtitleFormat.SRT,
    )
    result = SubtitleTiming().convert_fps(doc, 25.0, 24.0)
    # ratio 25/24 = 1.041666...
    assert result.document.cues[0].start_ms == 1042
    assert result.document.cues[0].end_ms == 2083
    assert any("rounding" in w.lower() for w in result.warnings)


def test_fps_invalid() -> None:
    doc = SubtitleDocument(cues=[], format=SubtitleFormat.SRT)
    with pytest.raises(ValidationError):
        SubtitleTiming().convert_fps(doc, 0, 24)


def test_preview_offset(sample_document: SubtitleDocument) -> None:
    preview = SubtitleTiming().preview_offset(sample_document, 500)
    assert len(preview) == 2
    assert preview[0]["after_start_ms"] == 1500

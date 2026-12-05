from __future__ import annotations

from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat
from subtitleforge.services.validator import SubtitleValidator


def test_validator_detects_errors(malformed_srt_text: str) -> None:
    report = SubtitleValidator().validate_text(malformed_srt_text, source_name="bad.srt", fmt="srt")
    codes = {i.code for i in report.issues}
    assert "END_BEFORE_START" in codes
    assert "EMPTY_CUE_TEXT" in codes
    assert "OVERLAP" in codes
    assert report.error_count >= 2
    assert report.ok is False


def test_validator_clean_file(sample_srt_text: str) -> None:
    report = SubtitleValidator().validate_text(sample_srt_text, source_name="ok.srt", fmt="srt")
    assert report.error_count == 0
    assert report.ok is True


def test_validator_detects_duplicate_cues() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=1000, end_ms=2000, text="Hello"),
            SubtitleCue(index=2, start_ms=1000, end_ms=2000, text="Hello"),
        ],
        format=SubtitleFormat.SRT,
        source_name="dup.srt",
    )
    report = SubtitleValidator().validate_document(doc)
    assert any(i.code == "DUPLICATE_CUE" for i in report.issues)


def test_validator_detects_out_of_order() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=5000, end_ms=6000, text="Later"),
            SubtitleCue(index=2, start_ms=1000, end_ms=2000, text="Earlier"),
        ],
        format=SubtitleFormat.SRT,
        source_name="order.srt",
    )
    report = SubtitleValidator().validate_document(doc)
    assert any(i.code == "OUT_OF_ORDER" for i in report.issues)


def test_validator_empty_file() -> None:
    report = SubtitleValidator().validate_text("", source_name="empty.srt", fmt="srt")
    assert any(i.code == "EMPTY_FILE" for i in report.issues)

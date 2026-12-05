from __future__ import annotations

import pytest

from subtitleforge.errors import UnsupportedFormatError
from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat
from subtitleforge.services.batch import BatchItem, BatchProcessor
from subtitleforge.services.converter import SubtitleConverter
from subtitleforge.services.timing import SubtitleTiming
from subtitleforge.utils import is_binary_data, read_text_bytes, sanitize_filename


def test_unsupported_conversion_raises() -> None:
    doc = SubtitleDocument(
        cues=[SubtitleCue(index=1, start_ms=0, end_ms=1000, text="Hi")],
        format=SubtitleFormat.SRT,
    )
    with pytest.raises(UnsupportedFormatError):
        SubtitleConverter().convert_document(doc, SubtitleFormat.SSA)


def test_timing_drop_invalid() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=100, end_ms=500, text="short"),
            SubtitleCue(index=2, start_ms=5000, end_ms=6000, text="long"),
        ],
        format=SubtitleFormat.SRT,
    )
    result = SubtitleTiming().apply_offset(doc, -1000, drop_invalid=True)
    assert len(result.document.cues) == 1
    assert result.document.cues[0].text == "long"
    assert result.dropped_cues == 1


def test_batch_validate_and_offset(sample_srt_text: str) -> None:
    items = [
        BatchItem(name="a.srt", data=sample_srt_text.encode("utf-8")),
        BatchItem(name="bad.srt", data=b"not a subtitle at all"),
    ]
    processor = BatchProcessor()
    validation = processor.validate_batch(items)
    assert validation.total == 2
    assert validation.succeeded == 2  # both files produce a validation report

    offset = processor.offset_batch(items, offset_ms=500)
    assert offset.succeeded == 1
    assert offset.failed == 1
    assert "00:00:01,500" in offset.outputs[0].content


def test_read_text_bytes_cp1252_fallback() -> None:
    data = "Café déjà vu".encode("cp1252")
    text, info = read_text_bytes(data)
    assert "Caf" in text
    assert info["fallback_used"] is True


def test_read_text_bytes_utf8_bom() -> None:
    data = "\ufeffHello".encode("utf-8")
    text, info = read_text_bytes(data)
    assert text == "Hello"
    assert info["bom"] is True


def test_is_binary_data() -> None:
    assert is_binary_data(b"\x00\x01\x02") is True
    assert is_binary_data(b"1\n00:00:01,000 --> 00:00:02,000\nHi\n") is False


def test_sanitize_windows_reserved_name() -> None:
    assert sanitize_filename("CON.srt").startswith("_")
    assert sanitize_filename("") == "subtitle"

from __future__ import annotations

from subtitleforge.services.batch import BatchItem, BatchProcessor
from subtitleforge.services.cleanup import CleanupOptions


def _srt_bytes(text: str) -> bytes:
    return text.encode("utf-8")


def test_batch_convert(sample_srt_text: str) -> None:
    items = [BatchItem(name="a.srt", data=_srt_bytes(sample_srt_text))]
    summary = BatchProcessor().convert_batch(items, target_format="vtt")
    assert summary.total == 1
    assert summary.succeeded == 1
    assert summary.failed == 0
    assert summary.outputs[0].name == "a.vtt"
    assert "WEBVTT" in summary.outputs[0].content


def test_batch_one_invalid_does_not_block_others(sample_srt_text: str) -> None:
    items = [
        BatchItem(name="good.srt", data=_srt_bytes(sample_srt_text)),
        BatchItem(name="bad.srt", data=b"\x00\x01\x02binary"),
    ]
    summary = BatchProcessor().convert_batch(items, target_format="vtt")
    assert summary.total == 2
    assert summary.succeeded == 1
    assert summary.failed == 1
    assert any(r.success for r in summary.results)
    assert any(not r.success for r in summary.results)


def test_batch_zip_contains_outputs(sample_srt_text: str) -> None:
    items = [BatchItem(name="a.srt", data=_srt_bytes(sample_srt_text))]
    processor = BatchProcessor()
    summary = processor.convert_batch(items, target_format="vtt")
    zip_bytes = processor.build_zip(summary.outputs)
    assert zip_bytes[:2] == b"PK"


def test_batch_clean(sample_srt_text: str) -> None:
    items = [BatchItem(name="a.srt", data=_srt_bytes(sample_srt_text))]
    summary = BatchProcessor().clean_batch(
        items, options=CleanupOptions(fix_numbering=True, normalize_whitespace=True)
    )
    assert summary.succeeded == 1
    assert summary.outputs[0].name == "a.srt"

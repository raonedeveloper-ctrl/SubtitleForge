from __future__ import annotations

from fastapi.testclient import TestClient

from subtitleforge.api.app import create_app

client = TestClient(create_app())


def test_convert_rejects_unsupported_target(sample_srt_text: str) -> None:
    res = client.post(
        "/api/convert",
        data={"target_format": "xyz"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 400


def test_merge_requires_two_files(sample_srt_text: str) -> None:
    res = client.post(
        "/api/merge",
        data={"output_format": "srt"},
        files=[("files", ("a.srt", sample_srt_text.encode("utf-8"), "text/plain"))],
    )
    assert res.status_code == 400
    assert "two" in res.json()["detail"].lower()


def test_split_invalid_points(sample_srt_text: str) -> None:
    res = client.post(
        "/api/split",
        data={"split_points_ms": "not-a-number"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 400


def test_clean_apply_returns_headers(sample_srt_text: str) -> None:
    res = client.post(
        "/api/clean",
        data={"fix_numbering": "true", "trim_text": "true"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    assert res.headers.get("x-subtitleforge-changes")
    assert "Hello world" in res.text


def test_offset_generate_negative_clamped(sample_srt_text: str) -> None:
    res = client.post(
        "/api/offset",
        data={"offset_ms": "-5000"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    warnings = res.headers.get("x-subtitleforge-warnings", "")
    assert "clamped" in warnings.lower()
    assert "00:00:00,000" in res.text

from __future__ import annotations

from fastapi.testclient import TestClient

from subtitleforge.api.app import create_app

client = TestClient(create_app())


def test_health() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_index_page() -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "SubtitleForge" in res.text


def test_validate_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/validate",
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    data = res.json()
    assert "error_count" in data
    assert data["ok"] is True


def test_convert_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/convert",
        data={"target_format": "vtt"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    assert "WEBVTT" in res.text
    assert "attachment;" in res.headers.get("content-disposition", "")


def test_offset_preview_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/offset",
        data={"offset_ms": "500", "dry_run": "true"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    data = res.json()
    assert "preview" in data
    assert data["preview"][0]["after_start_ms"] == 1500


def test_merge_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/merge",
        data={"output_format": "srt"},
        files=[
            ("files", ("a.srt", sample_srt_text.encode("utf-8"), "text/plain")),
            ("files", ("b.srt", sample_srt_text.encode("utf-8"), "text/plain")),
        ],
    )
    assert res.status_code == 200
    assert res.headers.get("content-disposition", "").endswith('.srt"')


def test_batch_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/batch",
        data={"operation": "convert", "target_format": "vtt"},
        files=[
            ("files", ("a.srt", sample_srt_text.encode("utf-8"), "text/plain")),
            ("files", ("b.srt", sample_srt_text.encode("utf-8"), "text/plain")),
        ],
    )
    assert res.status_code == 200
    assert res.headers.get("content-type") == "application/zip"
    assert res.content[:2] == b"PK"


def test_split_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/split",
        data={"split_points_ms": "2500"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    assert res.headers.get("content-type") == "application/zip"


def test_cleanup_preview_api(sample_srt_text: str) -> None:
    res = client.post(
        "/api/clean",
        data={"dry_run": "true", "fix_numbering": "true", "normalize_whitespace": "true"},
        files={"file": ("test.srt", sample_srt_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200
    data = res.json()
    assert "changes" in data
    assert "stats" in data

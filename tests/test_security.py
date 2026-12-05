from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from subtitleforge.api.app import create_app
from subtitleforge.errors import SecurityError
from subtitleforge.utils import ensure_safe_output_path, sanitize_filename

client = TestClient(create_app())


def test_sanitize_filename_removes_path_parts() -> None:
    name = sanitize_filename("../../../etc/passwd.srt")
    assert ".." not in name
    assert "/" not in name
    assert "\\" not in name
    assert name.endswith(".srt")


def test_ensure_safe_output_path_blocks_traversal(tmp_path: Path) -> None:
    with pytest.raises(SecurityError):
        ensure_safe_output_path(tmp_path, "../evil.srt")


def test_api_rejects_binary_upload() -> None:
    res = client.post(
        "/api/validate",
        files={"file": ("bad.srt", b"\x00\x01\x02\x03", "application/octet-stream")},
    )
    assert res.status_code == 400
    assert "binary" in res.json()["detail"].lower()


def test_api_rejects_oversized_upload() -> None:
    big = b"1\n00:00:01,000 --> 00:00:02,000\nHello\n\n" * 200000
    res = client.post(
        "/api/validate",
        files={"file": ("big.srt", big, "text/plain")},
    )
    assert res.status_code == 400
    assert "maximum size" in res.json()["detail"].lower()


def test_batch_rejects_too_many_files(sample_srt_text: str = None) -> None:
    # generate 101 tiny files
    files = [
        ("files", (f"f{i}.srt", b"1\n00:00:01,000 --> 00:00:02,000\nHi\n\n", "text/plain"))
        for i in range(101)
    ]
    res = client.post(
        "/api/batch",
        data={"operation": "validate"},
        files=files,
    )
    assert res.status_code == 400
    assert "too many" in res.json()["detail"].lower()

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from subtitleforge.cli.app import app

runner = CliRunner()


def test_cli_convert(tmp_path: Path, sample_srt_text: str) -> None:
    src = tmp_path / "in.srt"
    src.write_text(sample_srt_text, encoding="utf-8")
    out = tmp_path / "out.vtt"
    result = runner.invoke(app, ["convert", str(src), "--to", "vtt", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert out.exists()
    assert out.read_text(encoding="utf-8").startswith("WEBVTT")


def test_cli_validate_json(tmp_path: Path, malformed_srt_text: str) -> None:
    src = tmp_path / "bad.srt"
    src.write_text(malformed_srt_text, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(src), "--json"])
    assert result.exit_code == 2
    data = json.loads(result.output)
    assert data["error_count"] >= 1
    assert data["ok"] is False


def test_cli_offset_dry_run(tmp_path: Path, sample_srt_text: str) -> None:
    src = tmp_path / "in.srt"
    src.write_text(sample_srt_text, encoding="utf-8")
    result = runner.invoke(app, ["offset", str(src), "--ms", "500", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "Offset preview" in result.output


def test_cli_batch_convert(tmp_path: Path, sample_srt_text: str) -> None:
    input_dir = tmp_path / "in"
    output_dir = tmp_path / "out"
    input_dir.mkdir()
    (input_dir / "a.srt").write_text(sample_srt_text, encoding="utf-8")
    (input_dir / "b.srt").write_text(sample_srt_text, encoding="utf-8")
    result = runner.invoke(
        app,
        ["batch", str(input_dir), "--op", "convert", "--to", "vtt", "-o", str(output_dir)],
    )
    assert result.exit_code == 0, result.output
    assert (output_dir / "a.vtt").exists()
    assert (output_dir / "b.vtt").exists()
    assert (output_dir / "batch-report.json").exists()

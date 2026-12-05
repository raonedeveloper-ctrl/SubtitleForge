from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from subtitleforge.cli.app import app

runner = CliRunner()


def test_cli_merge_and_split(tmp_path: Path, sample_srt_text: str) -> None:
    a = tmp_path / "a.srt"
    b = tmp_path / "b.srt"
    a.write_text(sample_srt_text, encoding="utf-8")
    b.write_text(sample_srt_text, encoding="utf-8")
    merged = tmp_path / "merged.srt"
    result = runner.invoke(app, ["merge", str(a), str(b), "-o", str(merged)])
    assert result.exit_code == 0, result.output
    assert merged.exists()
    assert merged.read_text(encoding="utf-8").count("-->") == 4

    parts_dir = tmp_path / "parts"
    result = runner.invoke(app, ["split", str(merged), "--at", "3000", "-o", str(parts_dir)])
    assert result.exit_code == 0, result.output
    assert len(list(parts_dir.glob("*.srt"))) == 2


def test_cli_clean_writes_new_file(tmp_path: Path) -> None:
    src = tmp_path / "dirty.srt"
    src.write_text(
        "5\n00:00:01,000 --> 00:00:02,000\n  Hello  \n\n5\n00:00:01,000 --> 00:00:02,000\n  Hello  \n",
        encoding="utf-8",
    )
    out = tmp_path / "clean.srt"
    result = runner.invoke(
        app,
        ["clean", str(src), "-o", str(out), "--remove-duplicates", "--trim-text"],
    )
    assert result.exit_code == 0, result.output
    text = out.read_text(encoding="utf-8")
    assert text.count("Hello") == 1
    assert text.startswith("1\n")


def test_cli_validate_exit_code_for_malformed(tmp_path: Path, malformed_srt_text: str) -> None:
    src = tmp_path / "bad.srt"
    src.write_text(malformed_srt_text, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(src), "--quiet"])
    assert result.exit_code == 2


def test_cli_unknown_format_error_is_helpful(tmp_path: Path, sample_srt_text: str) -> None:
    src = tmp_path / "a.srt"
    src.write_text(sample_srt_text, encoding="utf-8")
    result = runner.invoke(app, ["convert", str(src), "--to", "xyz"])
    assert result.exit_code != 0
    assert "Unsupported subtitle format" in result.output or "Invalid value" in result.output


def test_cli_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "subtitleforge" in result.output

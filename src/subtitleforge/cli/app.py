from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .. import __version__
from ..errors import SubtitleForgeError
from ..models import SubtitleFormat
from ..parsers import read_subtitle_file
from ..services.batch import BatchItem, BatchProcessor
from ..services.cleanup import CleanupOptions, SubtitleCleanup
from ..services.converter import SubtitleConverter
from ..services.merge_split import SubtitleMergeSplit
from ..services.timing import SubtitleTiming
from ..services.validator import SubtitleValidator
from ..utils import sanitize_filename

app = typer.Typer(
    name="subtitleforge",
    help="SubtitleForge - privacy-first local subtitle processing toolkit.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"subtitleforge {__version__}")
        raise typer.Exit()


@app.callback()
def main_callback(
    version: bool = typer.Option(
        None,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """SubtitleForge CLI."""


def _echo(msg: str, *, quiet: bool = False, err: bool = False) -> None:
    if quiet:
        return
    (err_console if err else console).print(msg)


def _fail(message: str, *, code: int = 1) -> None:
    err_console.print(f"[red]Error:[/red] {message}")
    raise typer.Exit(code=code)


def _read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _parse_format(value: str | None) -> SubtitleFormat | None:
    if value is None:
        return None
    try:
        return SubtitleFormat.from_string(value)
    except Exception as exc:
        raise typer.BadParameter(str(exc)) from exc


def _resolve_input_files(input_path: Path, recursive: bool = False) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    if input_path.is_dir():
        pattern = "**/*" if recursive else "*"
        files = [p for p in input_path.glob(pattern) if p.is_file()]
        exts = {".srt", ".vtt", ".ass", ".ssa"}
        files = [p for p in files if p.suffix.lower() in exts]
        return sorted(files)
    raise typer.BadParameter(f"Input path not found: {input_path}")


@app.command("convert")
def convert_cmd(
    input_path: Path = typer.Argument(..., help="Input subtitle file."),
    to: str = typer.Option(..., "--to", "-t", help="Target format: srt, vtt, ass."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path."),
    source_format: str | None = typer.Option(
        None, "--from", help="Source format (auto-detected by default)."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
    verbose: bool = typer.Option(False, "--verbose", help="Show extra details."),
) -> None:
    """Convert a subtitle file to another format."""
    try:
        fmt = _parse_format(source_format)
        converter = SubtitleConverter()
        result = converter.convert_file(input_path, to, source_format=fmt)
        out_path = output or (input_path.parent / result.output_name)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result.output_text, encoding="utf-8", newline="\n")
        if verbose:
            _echo(f"Source: {input_path}", quiet=quiet)
            _echo(f"Detected/used format: {fmt.value if fmt else 'auto'}", quiet=quiet)
        for w in result.warnings:
            _echo(f"[yellow]Warning:[/yellow] {w}", quiet=quiet)
        _echo(f"[green]Converted:[/green] {out_path}", quiet=quiet)
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("validate")
def validate_cmd(
    input_path: Path = typer.Argument(..., help="Input subtitle file."),
    source_format: str | None = typer.Option(
        None, "--from", help="Source format (auto-detected by default)."
    ),
    json_output: bool = typer.Option(False, "--json", help="Output JSON report."),
    quiet: bool = typer.Option(False, "--quiet", help="Only show errors."),
) -> None:
    """Validate a subtitle file and report issues."""
    try:
        fmt = _parse_format(source_format)
        doc = read_subtitle_file(input_path, fmt=fmt)
        report = SubtitleValidator().validate_document(doc, source_name=input_path.name)
        if json_output:
            console.print_json(data=report.to_dict())
        else:
            if not quiet:
                console.print(
                    f"[bold]Validation[/bold] {report.source_name}  "
                    f"errors={report.error_count} warnings={report.warning_count} info={report.info_count}"
                )
            table = Table(show_header=True, header_style="bold")
            table.add_column("Severity")
            table.add_column("Code")
            table.add_column("Cue")
            table.add_column("Message")
            for issue in report.issues:
                if quiet and issue.severity.value != "error":
                    continue
                table.add_row(
                    issue.severity.value.upper(),
                    issue.code,
                    str(issue.cue_index or "-"),
                    issue.message,
                )
            if report.issues and (not quiet or report.error_count > 0):
                console.print(table)
            elif not quiet:
                console.print("[green]No issues found.[/green]")
        raise typer.Exit(code=0 if report.ok else 2)
    except typer.Exit:
        raise
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("offset")
def offset_cmd(
    input_path: Path = typer.Argument(..., help="Input subtitle file."),
    milliseconds: int = typer.Option(
        ..., "--ms", help="Timing offset in milliseconds (can be negative)."
    ),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path."),
    source_format: str | None = typer.Option(
        None, "--from", help="Source format (auto-detected by default)."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Preview changes without writing output."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
) -> None:
    """Shift subtitle timestamps by a millisecond offset."""
    try:
        fmt = _parse_format(source_format)
        doc = read_subtitle_file(input_path, fmt=fmt)
        timing = SubtitleTiming()
        if dry_run:
            preview = timing.preview_offset(doc, milliseconds)
            console.print("[bold]Offset preview (first 10 cues)[/bold]")
            for row in preview:
                console.print(
                    f"#{row['index']}: {row['before_start_ms']}->{row['after_start_ms']} ms | "
                    f"{row['before_end_ms']}->{row['after_end_ms']} ms | {row['text']}"
                )
            return
        result = timing.apply_offset(doc, milliseconds)
        target_fmt = doc.format or SubtitleFormat.SRT
        out_text = (
            SubtitleConverter()
            .convert_document(result.document, target_fmt, source_name=input_path.name)
            .output_text
        )
        out_path = output or input_path
        if output is None:
            # default to non-destructive name
            out_path = input_path.with_name(
                f"{input_path.stem}.offset{milliseconds:+d}{input_path.suffix}"
            )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_text, encoding="utf-8", newline="\n")
        for w in result.warnings:
            _echo(f"[yellow]Warning:[/yellow] {w}", quiet=quiet)
        _echo(f"[green]Offset applied:[/green] {out_path}", quiet=quiet)
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("clean")
def clean_cmd(
    input_path: Path = typer.Argument(..., help="Input subtitle file."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Output file path."),
    source_format: str | None = typer.Option(
        None, "--from", help="Source format (auto-detected by default)."
    ),
    remove_duplicates: bool = typer.Option(
        False, "--remove-duplicates", help="Remove duplicate cues."
    ),
    normalize_whitespace: bool = typer.Option(
        False, "--normalize-whitespace", help="Normalize whitespace and blank lines."
    ),
    remove_empty_cues: bool = typer.Option(
        False, "--remove-empty-cues", help="Remove cues with empty text."
    ),
    trim_text: bool = typer.Option(
        False, "--trim-text", help="Trim surrounding whitespace from cue text."
    ),
    fix_numbering: bool = typer.Option(
        True, "--fix-numbering/--no-fix-numbering", help="Renumber cues sequentially."
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Preview cleanup summary without writing."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
) -> None:
    """Clean and normalize subtitle files."""
    try:
        fmt = _parse_format(source_format)
        doc = read_subtitle_file(input_path, fmt=fmt)
        options = CleanupOptions(
            remove_duplicates=remove_duplicates,
            normalize_whitespace=normalize_whitespace,
            remove_empty_cues=remove_empty_cues,
            normalize_line_endings=True,
            fix_numbering=fix_numbering,
            trim_text=trim_text,
            detect_repeated_text=True,
        )
        cleaner = SubtitleCleanup()
        if dry_run:
            preview = cleaner.preview(doc, options)
            console.print_json(data=preview)
            return
        result = cleaner.cleanup(doc, options)
        target_fmt = doc.format or SubtitleFormat.SRT
        out_text = (
            SubtitleConverter()
            .convert_document(result.document, target_fmt, source_name=input_path.name)
            .output_text
        )
        out_path = output or input_path.with_name(f"{input_path.stem}.cleaned{input_path.suffix}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_text, encoding="utf-8", newline="\n")
        for c in result.changes:
            _echo(f"- {c}", quiet=quiet)
        for w in result.warnings:
            _echo(f"[yellow]Warning:[/yellow] {w}", quiet=quiet)
        _echo(f"[green]Cleaned:[/green] {out_path}", quiet=quiet)
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("merge")
def merge_cmd(
    inputs: list[Path] = typer.Argument(..., help="Input subtitle files to merge."),
    output: Path = typer.Option(..., "--output", "-o", help="Output merged subtitle file."),
    source_format: str | None = typer.Option(
        None, "--from", help="Force source format for all inputs."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
) -> None:
    """Merge multiple subtitle files into one, sorted by time."""
    try:
        fmt = _parse_format(source_format)
        docs = [read_subtitle_file(p, fmt=fmt) for p in inputs]
        merged = SubtitleMergeSplit().merge(docs, source_name=output.name)
        # pick output format from extension or first input
        out_fmt = (
            SubtitleFormat.from_string(output.suffix.lstrip("."))
            if output.suffix
            else (docs[0].format or SubtitleFormat.SRT)
        )
        out_text = (
            SubtitleConverter()
            .convert_document(merged.document, out_fmt, source_name=output.name)
            .output_text
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(out_text, encoding="utf-8", newline="\n")
        for w in merged.warnings:
            _echo(f"[yellow]Warning:[/yellow] {w}", quiet=quiet)
        _echo(
            f"[green]Merged:[/green] {output} ({merged.stats['total_cues']} cues from {merged.stats['input_documents']} files)",
            quiet=quiet,
        )
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("split")
def split_cmd(
    input_path: Path = typer.Argument(..., help="Input subtitle file."),
    at: str = typer.Option(
        ..., "--at", help="Comma-separated split timestamps in milliseconds (e.g. 60000,120000)."
    ),
    output_dir: Path = typer.Option(
        Path("."), "--output-dir", "-o", help="Directory for split output files."
    ),
    source_format: str | None = typer.Option(
        None, "--from", help="Source format (auto-detected by default)."
    ),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
) -> None:
    """Split a subtitle file at timestamp points (milliseconds)."""
    try:
        fmt = _parse_format(source_format)
        points = []
        for part in at.split(","):
            part = part.strip()
            if not part:
                continue
            points.append(int(part))
        doc = read_subtitle_file(input_path, fmt=fmt)
        result = SubtitleMergeSplit().split(doc, points, source_name=input_path.name)
        output_dir.mkdir(parents=True, exist_ok=True)
        out_fmt = doc.format or SubtitleFormat.SRT
        converter = SubtitleConverter()
        for i, part in enumerate(result.documents, start=1):
            name = f"{input_path.stem}.part{i}.{out_fmt.value}"
            out_text = converter.convert_document(part, out_fmt, source_name=name).output_text
            out_path = output_dir / sanitize_filename(name)
            out_path.write_text(out_text, encoding="utf-8", newline="\n")
            _echo(f"[green]Wrote:[/green] {out_path}", quiet=quiet)
        for w in result.warnings:
            _echo(f"[yellow]Warning:[/yellow] {w}", quiet=quiet)
        if not result.documents:
            _echo("[yellow]No output parts were created.[/yellow]", quiet=quiet)
    except ValueError:
        _fail("Invalid --at value. Use comma-separated integers in milliseconds, e.g. 60000,120000")
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind."),
    port: int = typer.Option(8000, "--port", help="Port to bind."),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload for development."),
) -> None:
    """Start the local SubtitleForge web interface."""
    try:
        import uvicorn

        console.print(f"[green]SubtitleForge web UI:[/green] http://{host}:{port}")
        uvicorn.run("subtitleforge.api.app:app", host=host, port=port, reload=reload)
    except Exception as exc:
        _fail(f"Could not start server: {exc}")


@app.command("batch")
def batch_cmd(
    input_path: Path = typer.Argument(..., help="Input file or directory."),
    operation: str = typer.Option(..., "--op", help="Operation: convert, validate, offset, clean."),
    output_dir: Path = typer.Option(
        Path("subtitleforge-output"), "--output-dir", "-o", help="Output directory."
    ),
    to: str | None = typer.Option(None, "--to", "-t", help="Target format for convert operation."),
    offset_ms: int | None = typer.Option(None, "--ms", help="Offset in ms for offset operation."),
    source_format: str | None = typer.Option(None, "--from", help="Force source format."),
    recursive: bool = typer.Option(
        False, "--recursive", "-r", help="Scan directories recursively."
    ),
    remove_duplicates: bool = typer.Option(False, "--remove-duplicates", help="Cleanup option."),
    normalize_whitespace: bool = typer.Option(
        False, "--normalize-whitespace", help="Cleanup option."
    ),
    remove_empty_cues: bool = typer.Option(False, "--remove-empty-cues", help="Cleanup option."),
    trim_text: bool = typer.Option(False, "--trim-text", help="Cleanup option."),
    zip_output: bool = typer.Option(False, "--zip", help="Also create a ZIP archive of outputs."),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress non-error output."),
    verbose: bool = typer.Option(False, "--verbose", help="Show per-file details."),
) -> None:
    """Process multiple subtitle files in one operation."""
    try:
        fmt = _parse_format(source_format)
        files = _resolve_input_files(input_path, recursive=recursive)
        if not files:
            _fail("No subtitle files found.")

        items: list[BatchItem] = []
        for p in files:
            items.append(BatchItem(name=p.name, data=p.read_bytes()))

        processor = BatchProcessor()
        op = operation.lower().strip()
        if op == "convert":
            if not to:
                _fail("--to is required for batch convert")
            summary = processor.convert_batch(items, target_format=to, source_format=fmt)
        elif op == "validate":
            summary = processor.validate_batch(items, source_format=fmt)
        elif op == "offset":
            if offset_ms is None:
                _fail("--ms is required for batch offset")
            summary = processor.offset_batch(items, offset_ms=offset_ms, source_format=fmt)
        elif op == "clean":
            options = CleanupOptions(
                remove_duplicates=remove_duplicates,
                normalize_whitespace=normalize_whitespace,
                remove_empty_cues=remove_empty_cues,
                normalize_line_endings=True,
                fix_numbering=True,
                trim_text=trim_text,
                detect_repeated_text=True,
            )
            summary = processor.clean_batch(items, options=options, source_format=fmt)
        else:
            _fail("Unsupported operation. Use: convert, validate, offset, clean")

        output_dir.mkdir(parents=True, exist_ok=True)
        written = processor.write_outputs(summary.outputs, output_dir)

        if zip_output:
            zip_path = output_dir / "subtitleforge-batch-output.zip"
            zip_path.write_bytes(processor.build_zip(summary.outputs))
            _echo(f"[green]ZIP:[/green] {zip_path}", quiet=quiet)

        # Summary
        if verbose or not quiet:
            for r in summary.results:
                status = "[green]OK[/green]" if r.success else "[red]FAIL[/red]"
                _echo(f"{status} {r.source_name}: {r.message}", quiet=quiet)
                for w in r.warnings:
                    _echo(f"  [yellow]Warning:[/yellow] {w}", quiet=quiet)

        _echo(
            f"[bold]Batch complete[/bold]: total={summary.total} succeeded={summary.succeeded} failed={summary.failed} outputs={len(written)}",
            quiet=quiet,
        )

        # write report
        report_path = output_dir / "batch-report.json"
        report_path.write_text(
            json.dumps(summary.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        _echo(f"Report: {report_path}", quiet=quiet)

        if summary.failed > 0:
            raise typer.Exit(code=2)
    except typer.Exit:
        raise
    except SubtitleForgeError as exc:
        _fail(str(exc))
    except Exception as exc:
        _fail(f"Unexpected error: {exc}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()

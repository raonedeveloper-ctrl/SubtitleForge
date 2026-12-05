from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import ValidationError
from ..models import ProcessingResult, SubtitleFormat
from ..parsers import parse_subtitle_text
from ..utils import (
    MAX_BATCH_FILES,
    MAX_TOTAL_BATCH_BYTES,
    MAX_UPLOAD_BYTES,
    ensure_safe_output_path,
    is_binary_data,
    read_text_bytes,
    sanitize_filename,
)
from .cleanup import CleanupOptions, SubtitleCleanup
from .converter import SubtitleConverter
from .timing import SubtitleTiming
from .validator import SubtitleValidator


@dataclass(slots=True)
class BatchItem:
    name: str
    data: bytes


@dataclass(slots=True)
class BatchOutput:
    name: str
    content: str


@dataclass(slots=True)
class BatchSummary:
    total: int
    succeeded: int
    failed: int
    results: list[ProcessingResult] = field(default_factory=list)
    outputs: list[BatchOutput] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "total": self.total,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "results": [r.to_dict() for r in self.results],
            "outputs": [o.name for o in self.outputs],
        }


class BatchProcessor:
    def __init__(self) -> None:
        self.converter = SubtitleConverter()
        self.validator = SubtitleValidator()
        self.timing = SubtitleTiming()
        self.cleanup = SubtitleCleanup()

    def _validate_batch_inputs(self, items: list[BatchItem]) -> None:
        if not items:
            raise ValidationError("No files were provided")
        if len(items) > MAX_BATCH_FILES:
            raise ValidationError(f"Too many files ({len(items)}). Maximum is {MAX_BATCH_FILES}.")
        total = sum(len(i.data) for i in items)
        if total > MAX_TOTAL_BATCH_BYTES:
            raise ValidationError(
                f"Total upload size ({total} bytes) exceeds limit ({MAX_TOTAL_BATCH_BYTES} bytes)."
            )

    def _decode_item(self, item: BatchItem) -> str:
        if len(item.data) > MAX_UPLOAD_BYTES:
            raise ValidationError(
                f"File '{item.name}' exceeds maximum size ({MAX_UPLOAD_BYTES} bytes)."
            )
        if is_binary_data(item.data):
            raise ValidationError(f"File '{item.name}' appears to be binary.")
        text, _info = read_text_bytes(item.data)
        return text

    def convert_batch(
        self,
        items: list[BatchItem],
        *,
        target_format: SubtitleFormat | str,
        source_format: SubtitleFormat | str | None = None,
    ) -> BatchSummary:
        self._validate_batch_inputs(items)
        results: list[ProcessingResult] = []
        outputs: list[BatchOutput] = []

        for item in items:
            safe_name = sanitize_filename(item.name, default="subtitle")
            try:
                text = self._decode_item(item)
                conv = self.converter.convert_text(
                    text,
                    target_format,
                    source_name=safe_name,
                    source_format=source_format,
                )
                outputs.append(BatchOutput(name=conv.output_name, content=conv.output_text))
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=conv.output_name,
                        success=True,
                        message="Converted successfully.",
                        warnings=conv.warnings,
                    )
                )
            except Exception as exc:
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=None,
                        success=False,
                        message=str(exc),
                    )
                )

        succeeded = sum(1 for r in results if r.success)
        return BatchSummary(
            total=len(items),
            succeeded=succeeded,
            failed=len(items) - succeeded,
            results=results,
            outputs=outputs,
        )

    def validate_batch(
        self,
        items: list[BatchItem],
        *,
        source_format: SubtitleFormat | str | None = None,
    ) -> BatchSummary:
        self._validate_batch_inputs(items)
        results: list[ProcessingResult] = []
        outputs: list[BatchOutput] = []

        for item in items:
            safe_name = sanitize_filename(item.name, default="subtitle")
            try:
                text = self._decode_item(item)
                report = self.validator.validate_text(
                    text, source_name=safe_name, fmt=source_format
                )
                outputs.append(
                    BatchOutput(
                        name=f"{Path(safe_name).stem}.validation.json",
                        content=_json_dumps(report.to_dict()),
                    )
                )
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=f"{Path(safe_name).stem}.validation.json",
                        success=True,
                        message=(
                            f"Validation completed: {report.error_count} error(s), "
                            f"{report.warning_count} warning(s), {report.info_count} info."
                        ),
                        details=report.to_dict(),
                    )
                )
            except Exception as exc:
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=None,
                        success=False,
                        message=str(exc),
                    )
                )

        succeeded = sum(1 for r in results if r.success)
        return BatchSummary(
            total=len(items),
            succeeded=succeeded,
            failed=len(items) - succeeded,
            results=results,
            outputs=outputs,
        )

    def offset_batch(
        self,
        items: list[BatchItem],
        *,
        offset_ms: int,
        source_format: SubtitleFormat | str | None = None,
    ) -> BatchSummary:
        self._validate_batch_inputs(items)
        results: list[ProcessingResult] = []
        outputs: list[BatchOutput] = []

        for item in items:
            safe_name = sanitize_filename(item.name, default="subtitle")
            try:
                text = self._decode_item(item)
                doc = parse_subtitle_text(text, source_name=safe_name, fmt=source_format)
                adjusted = self.timing.apply_offset(doc, offset_ms)
                target_fmt = doc.format or SubtitleFormat.SRT
                out_text = self.converter.convert_document(
                    adjusted.document, target_fmt, source_name=safe_name
                ).output_text
                out_name = safe_name
                outputs.append(BatchOutput(name=out_name, content=out_text))
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=out_name,
                        success=True,
                        message=f"Applied offset {offset_ms} ms.",
                        warnings=adjusted.warnings,
                    )
                )
            except Exception as exc:
                results.append(
                    ProcessingResult(
                        source_name=safe_name, output_name=None, success=False, message=str(exc)
                    )
                )

        succeeded = sum(1 for r in results if r.success)
        return BatchSummary(
            total=len(items),
            succeeded=succeeded,
            failed=len(items) - succeeded,
            results=results,
            outputs=outputs,
        )

    def clean_batch(
        self,
        items: list[BatchItem],
        *,
        options: CleanupOptions,
        source_format: SubtitleFormat | str | None = None,
    ) -> BatchSummary:
        self._validate_batch_inputs(items)
        results: list[ProcessingResult] = []
        outputs: list[BatchOutput] = []

        for item in items:
            safe_name = sanitize_filename(item.name, default="subtitle")
            try:
                text = self._decode_item(item)
                doc = parse_subtitle_text(text, source_name=safe_name, fmt=source_format)
                cleaned = self.cleanup.cleanup(doc, options)
                target_fmt = doc.format or SubtitleFormat.SRT
                out_text = self.converter.convert_document(
                    cleaned.document, target_fmt, source_name=safe_name
                ).output_text
                outputs.append(BatchOutput(name=safe_name, content=out_text))
                results.append(
                    ProcessingResult(
                        source_name=safe_name,
                        output_name=safe_name,
                        success=True,
                        message="Cleanup completed.",
                        warnings=cleaned.warnings,
                        details={"changes": cleaned.changes, "stats": cleaned.stats},
                    )
                )
            except Exception as exc:
                results.append(
                    ProcessingResult(
                        source_name=safe_name, output_name=None, success=False, message=str(exc)
                    )
                )

        succeeded = sum(1 for r in results if r.success)
        return BatchSummary(
            total=len(items),
            succeeded=succeeded,
            failed=len(items) - succeeded,
            results=results,
            outputs=outputs,
        )

    def build_zip(self, outputs: list[BatchOutput]) -> bytes:
        buf = io.BytesIO()
        used: set[str] = set()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for out in outputs:
                name = sanitize_filename(out.name, default="subtitle")
                name = _dedupe_name(name, used)
                used.add(name.lower())
                zf.writestr(name, out.content)
        return buf.getvalue()

    def write_outputs(self, outputs: list[BatchOutput], output_dir: Path) -> list[Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        used: set[str] = set()
        for out in outputs:
            name = _dedupe_name(sanitize_filename(out.name, default="subtitle"), used)
            used.add(name.lower())
            dest = ensure_safe_output_path(output_dir, name)
            dest.write_text(out.content, encoding="utf-8", newline="\n")
            written.append(dest)
        return written


def _dedupe_name(name: str, used: set[str]) -> str:
    base = Path(name).stem
    ext = Path(name).suffix
    candidate = name
    n = 2
    while candidate.lower() in used:
        candidate = f"{base}_{n}{ext}"
        n += 1
    return candidate


def _json_dumps(data: object) -> str:
    import json

    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"

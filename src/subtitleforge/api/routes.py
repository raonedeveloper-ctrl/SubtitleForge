from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates

from ..errors import (
    ParseError,
    SecurityError,
    SubtitleForgeError,
    UnsupportedFormatError,
    ValidationError,
)
from ..models import SubtitleFormat
from ..parsers import parse_subtitle_text
from ..services.batch import BatchItem, BatchProcessor
from ..services.cleanup import CleanupOptions, SubtitleCleanup
from ..services.converter import SubtitleConverter
from ..services.merge_split import SubtitleMergeSplit
from ..services.timing import SubtitleTiming
from ..services.validator import SubtitleValidator
from ..utils import (
    MAX_BATCH_FILES,
    MAX_TOTAL_BATCH_BYTES,
    MAX_UPLOAD_BYTES,
    guess_format_from_name,
    is_binary_data,
    read_text_bytes,
    sanitize_filename,
)

router = APIRouter()
templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parent.parent / "web" / "templates")
)

converter = SubtitleConverter()
validator = SubtitleValidator()
timing = SubtitleTiming()
cleanup_service = SubtitleCleanup()
merge_split = SubtitleMergeSplit()
batch_processor = BatchProcessor()


def _error_status(exc: Exception) -> int:
    if isinstance(exc, (ValidationError, ParseError, UnsupportedFormatError)):
        return 400
    if isinstance(exc, SecurityError):
        return 400
    return 500


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, SubtitleForgeError):
        return HTTPException(status_code=_error_status(exc), detail=str(exc))
    return HTTPException(status_code=500, detail="Internal server error")


async def _read_upload(upload: UploadFile) -> tuple[str, str, bytes, dict[str, Any]]:
    name = sanitize_filename(upload.filename or "subtitle", default="subtitle")
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValidationError(f"File '{name}' exceeds maximum size of {MAX_UPLOAD_BYTES} bytes.")
    if not data:
        raise ValidationError(f"File '{name}' is empty.")
    if is_binary_data(data):
        raise ValidationError(f"File '{name}' appears to be binary, not a subtitle text file.")
    text, info = read_text_bytes(data)
    # Basic extension/content guard
    ext = guess_format_from_name(name)
    if ext is None:
        # allow but require parseable content
        pass
    return name, text, data, info


def _parse_format(value: str | None) -> SubtitleFormat | None:
    if not value:
        return None
    try:
        return SubtitleFormat.from_string(value)
    except ValueError as exc:
        raise UnsupportedFormatError(str(exc)) from exc


def _parse_doc(text: str, name: str, source_format: str | None):
    return parse_subtitle_text(text, source_name=name, fmt=_parse_format(source_format))


def _doc_to_response_text(doc, name: str) -> tuple[str, str]:
    fmt = doc.format or SubtitleFormat.SRT
    out = converter.convert_document(doc, fmt, source_name=name)
    return out.output_text, out.output_name


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {"request": request})


@router.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/api/validate")
async def api_validate(
    file: UploadFile = File(...),
    source_format: str | None = Form(None),
) -> JSONResponse:
    try:
        name, text, _data, info = await _read_upload(file)
        doc = _parse_doc(text, name, source_format)
        # attach encoding info
        doc.metadata.setdefault("encoding", info.get("encoding"))
        doc.metadata.setdefault("bom", info.get("bom"))
        doc.metadata.setdefault("fallback_used", info.get("fallback_used"))
        report = validator.validate_document(doc, source_name=name)
        return JSONResponse(report.to_dict())
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/convert")
async def api_convert(
    file: UploadFile = File(...),
    target_format: str = Form(...),
    source_format: str | None = Form(None),
) -> Response:
    try:
        name, text, _data, _info = await _read_upload(file)
        result = converter.convert_text(
            text, target_format, source_name=name, source_format=source_format
        )
        payload = result.output_text.encode("utf-8")
        headers = {
            "Content-Disposition": f'attachment; filename="{result.output_name}"',
            "X-SubtitleForge-Warnings": json.dumps(result.warnings, ensure_ascii=False),
        }
        media = "text/plain; charset=utf-8"
        if result.output_name.lower().endswith(".vtt"):
            media = "text/vtt; charset=utf-8"
        elif result.output_name.lower().endswith(".srt"):
            media = "application/x-subrip; charset=utf-8"
        return Response(content=payload, media_type=media, headers=headers)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/convert/preview")
async def api_convert_preview(
    file: UploadFile = File(...),
    target_format: str = Form(...),
    source_format: str | None = Form(None),
) -> JSONResponse:
    try:
        name, text, _data, _info = await _read_upload(file)
        result = converter.convert_text(
            text, target_format, source_name=name, source_format=source_format
        )
        preview = result.output_text[:20000]
        return JSONResponse(
            {
                "output_name": result.output_name,
                "warnings": result.warnings,
                "preview": preview,
                "truncated": len(result.output_text) > len(preview),
            }
        )
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/offset")
async def api_offset(
    file: UploadFile = File(...),
    offset_ms: int = Form(...),
    source_format: str | None = Form(None),
    dry_run: bool = Form(False),
) -> Response:
    try:
        name, text, _data, _info = await _read_upload(file)
        doc = _parse_doc(text, name, source_format)
        if dry_run:
            preview = timing.preview_offset(doc, offset_ms)
            return JSONResponse(
                {"preview": preview, "offset_ms": offset_ms, "cue_count": len(doc.cues)}
            )
        result = timing.apply_offset(doc, offset_ms)
        out_text, out_name = _doc_to_response_text(result.document, name)
        headers = {
            "Content-Disposition": f'attachment; filename="{out_name}"',
            "X-SubtitleForge-Warnings": json.dumps(result.warnings, ensure_ascii=False),
        }
        return Response(
            content=out_text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/clean")
async def api_clean(
    file: UploadFile = File(...),
    source_format: str | None = Form(None),
    remove_duplicates: bool = Form(False),
    normalize_whitespace: bool = Form(False),
    remove_empty_cues: bool = Form(False),
    trim_text: bool = Form(False),
    fix_numbering: bool = Form(True),
    dry_run: bool = Form(False),
) -> Response:
    try:
        name, text, _data, _info = await _read_upload(file)
        doc = _parse_doc(text, name, source_format)
        options = CleanupOptions(
            remove_duplicates=remove_duplicates,
            normalize_whitespace=normalize_whitespace,
            remove_empty_cues=remove_empty_cues,
            normalize_line_endings=True,
            fix_numbering=fix_numbering,
            trim_text=trim_text,
            detect_repeated_text=True,
        )
        if dry_run:
            return JSONResponse(cleanup_service.preview(doc, options))
        result = cleanup_service.cleanup(doc, options)
        out_text, out_name = _doc_to_response_text(result.document, name)
        headers = {
            "Content-Disposition": f'attachment; filename="{out_name}"',
            "X-SubtitleForge-Warnings": json.dumps(result.warnings, ensure_ascii=False),
            "X-SubtitleForge-Changes": json.dumps(result.changes, ensure_ascii=False),
        }
        return Response(
            content=out_text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/merge")
async def api_merge(
    files: list[UploadFile] = File(...),
    output_format: str = Form("srt"),
    source_format: str | None = Form(None),
) -> Response:
    try:
        if len(files) < 2:
            raise ValidationError("Select at least two subtitle files to merge.")
        if len(files) > MAX_BATCH_FILES:
            raise ValidationError(f"Too many files. Maximum is {MAX_BATCH_FILES}.")
        docs = []
        total = 0
        for f in files:
            name, text, data, _info = await _read_upload(f)
            total += len(data)
            if total > MAX_TOTAL_BATCH_BYTES:
                raise ValidationError("Total upload size exceeds limit.")
            docs.append(_parse_doc(text, name, source_format))
        result = merge_split.merge(docs, source_name="merged")
        out_fmt = _parse_format(output_format) or SubtitleFormat.SRT
        conv = converter.convert_document(
            result.document, out_fmt, source_name=f"merged.{out_fmt.value}"
        )
        headers = {
            "Content-Disposition": f'attachment; filename="{conv.output_name}"',
            "X-SubtitleForge-Warnings": json.dumps(
                result.warnings + conv.warnings, ensure_ascii=False
            ),
        }
        return Response(
            content=conv.output_text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/split")
async def api_split(
    file: UploadFile = File(...),
    split_points_ms: str = Form(...),
    source_format: str | None = Form(None),
    output_format: str | None = Form(None),
) -> Response:
    try:
        name, text, _data, _info = await _read_upload(file)
        doc = _parse_doc(text, name, source_format)
        points = []
        for part in split_points_ms.split(","):
            part = part.strip()
            if part:
                points.append(int(part))
        result = merge_split.split(doc, points, source_name=name)
        out_fmt = _parse_format(output_format) or (doc.format or SubtitleFormat.SRT)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for i, part in enumerate(result.documents, start=1):
                part_name = f"{Path(name).stem}.part{i}.{out_fmt.value}"
                conv = converter.convert_document(part, out_fmt, source_name=part_name)
                zf.writestr(conv.output_name, conv.output_text)
            zf.writestr(
                "split-report.json",
                json.dumps(
                    {
                        "warnings": result.warnings,
                        "parts": len(result.documents),
                        "split_points_ms": points,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            )
        headers = {
            "Content-Disposition": f'attachment; filename="{Path(name).stem}.split.zip"',
            "X-SubtitleForge-Warnings": json.dumps(result.warnings, ensure_ascii=False),
        }
        return Response(content=buf.getvalue(), media_type="application/zip", headers=headers)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Invalid split points. Use comma-separated milliseconds."
        ) from exc
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/api/batch")
async def api_batch(
    files: list[UploadFile] = File(...),
    operation: str = Form(...),
    target_format: str | None = Form(None),
    offset_ms: int | None = Form(None),
    source_format: str | None = Form(None),
    remove_duplicates: bool = Form(False),
    normalize_whitespace: bool = Form(False),
    remove_empty_cues: bool = Form(False),
    trim_text: bool = Form(False),
    fix_numbering: bool = Form(True),
) -> Response:
    try:
        if not files:
            raise ValidationError("No files provided.")
        if len(files) > MAX_BATCH_FILES:
            raise ValidationError(f"Too many files. Maximum is {MAX_BATCH_FILES}.")

        items: list[BatchItem] = []
        total = 0
        for f in files:
            name = sanitize_filename(f.filename or "subtitle", default="subtitle")
            data = await f.read(MAX_UPLOAD_BYTES + 1)
            if len(data) > MAX_UPLOAD_BYTES:
                raise ValidationError(f"File '{name}' exceeds max size {MAX_UPLOAD_BYTES} bytes.")
            total += len(data)
            if total > MAX_TOTAL_BATCH_BYTES:
                raise ValidationError("Total upload size exceeds limit.")
            items.append(BatchItem(name=name, data=data))

        op = operation.lower().strip()
        if op == "convert":
            if not target_format:
                raise ValidationError("target_format is required for batch convert.")
            summary = batch_processor.convert_batch(
                items, target_format=target_format, source_format=source_format
            )
        elif op == "validate":
            summary = batch_processor.validate_batch(items, source_format=source_format)
        elif op == "offset":
            if offset_ms is None:
                raise ValidationError("offset_ms is required for batch offset.")
            summary = batch_processor.offset_batch(
                items, offset_ms=offset_ms, source_format=source_format
            )
        elif op == "clean":
            options = CleanupOptions(
                remove_duplicates=remove_duplicates,
                normalize_whitespace=normalize_whitespace,
                remove_empty_cues=remove_empty_cues,
                normalize_line_endings=True,
                fix_numbering=fix_numbering,
                trim_text=trim_text,
                detect_repeated_text=True,
            )
            summary = batch_processor.clean_batch(
                items, options=options, source_format=source_format
            )
        else:
            raise ValidationError(
                "Unsupported batch operation. Use convert, validate, offset, or clean."
            )

        buf = io.BytesIO()
        used: set[str] = set()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for out in summary.outputs:
                nm = sanitize_filename(out.name, default="subtitle")
                base = Path(nm).stem
                ext = Path(nm).suffix
                candidate = nm
                n = 2
                while candidate.lower() in used:
                    candidate = f"{base}_{n}{ext}"
                    n += 1
                used.add(candidate.lower())
                zf.writestr(candidate, out.content)
            zf.writestr(
                "batch-report.json", json.dumps(summary.to_dict(), ensure_ascii=False, indent=2)
            )
        zip_bytes = buf.getvalue()

        headers = {
            "Content-Disposition": 'attachment; filename="subtitleforge-batch.zip"',
            "X-SubtitleForge-Summary": json.dumps(
                {"total": summary.total, "succeeded": summary.succeeded, "failed": summary.failed},
                ensure_ascii=False,
            ),
        }
        return Response(content=zip_bytes, media_type="application/zip", headers=headers)
    except Exception as exc:
        raise _http_error(exc) from exc

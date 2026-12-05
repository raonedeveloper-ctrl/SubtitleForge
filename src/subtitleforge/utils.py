from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .errors import ParseError, SecurityError, ValidationError

TIMESTAMP_SRT_RE = re.compile(r"^(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2}),(?P<ms>\d{1,3})$")
TIMESTAMP_VTT_RE = re.compile(r"^(?:(?P<h>\d{1,2,}):)?(?P<m>\d{2}):(?P<s>\d{2})\.(?P<ms>\d{1,3})$")
# Accepts HH:MM:SS,mmm or HH:MM:SS.mmm with 1-3 digit ms and 1+ hour digits (we'll validate ranges).
TIMESTAMP_FLEX_RE = re.compile(r"^(?P<h>\d+):(?P<m>\d{2}):(?P<s>\d{2})[\.,](?P<ms>\d{1,3})$")

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB per file
MAX_BATCH_FILES = 100
MAX_TOTAL_BATCH_BYTES = 50 * 1024 * 1024
MAX_CUES = 20000


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_utf8_bom(text: str) -> str:
    return text.lstrip("\ufeff")


def read_text_bytes(
    data: bytes, *, encoding_hint: str | None = None
) -> tuple[str, dict[str, object]]:
    """Decode bytes to text with UTF-8 preference and safe fallback.

    Returns (text, info). info contains encoding and bom flags.
    """
    info: dict[str, object] = {"bom": False, "encoding": "utf-8", "fallback_used": False}
    if data.startswith(b"\xef\xbb\xbf"):
        info["bom"] = True
        text = data.decode("utf-8", errors="replace")
        info["encoding"] = "utf-8-sig"
        return strip_utf8_bom(text), info

    # Try UTF-8 first
    try:
        return data.decode("utf-8"), info
    except UnicodeDecodeError:
        pass

    # Optional chardet
    detected = None
    if encoding_hint:
        detected = encoding_hint
    else:
        try:
            import chardet  # type: ignore

            result = chardet.detect(data) or {}
            enc = result.get("encoding")
            conf = float(result.get("confidence") or 0)
            if enc and conf >= 0.6:
                detected = enc
        except Exception:
            detected = None

    for enc in [detected, "cp1252", "latin-1"]:
        if not enc:
            continue
        try:
            text = data.decode(enc)
            info["encoding"] = enc
            info["fallback_used"] = True
            return text, info
        except Exception:
            continue

    # Last resort
    info["encoding"] = "utf-8"
    info["fallback_used"] = True
    return data.decode("utf-8", errors="replace"), info


def parse_timestamp(value: str, *, source_format: str = "srt") -> int:
    """Parse timestamp to milliseconds.

    Accepts SRT (HH:MM:SS,mmm) and VTT (HH:MM:SS.mmm or MM:SS.mmm).
    """
    raw = value.strip().replace("\ufeff", "")
    # Handle VTT optional hour
    if source_format == "vtt":
        m = TIMESTAMP_VTT_RE.match(raw)
        if not m:
            # allow comma too
            m = TIMESTAMP_FLEX_RE.match(raw)
        if not m:
            raise ParseError(f"Invalid VTT timestamp: {value!r}")
        h = int(m.group("h") or 0)
        minute = int(m.group("m"))
        sec = int(m.group("s"))
        ms = _pad_ms(m.group("ms"))
    else:
        m = TIMESTAMP_FLEX_RE.match(raw)
        if not m:
            raise ParseError(f"Invalid timestamp: {value!r}")
        h = int(m.group("h"))
        minute = int(m.group("m"))
        sec = int(m.group("s"))
        ms = _pad_ms(m.group("ms"))

    if minute > 59 or sec > 59:
        raise ParseError(f"Invalid timestamp components: {value!r}")
    if h < 0 or minute < 0 or sec < 0 or ms < 0:
        raise ParseError(f"Negative timestamp: {value!r}")
    return ((h * 3600) + (minute * 60) + sec) * 1000 + ms


def _pad_ms(ms: str) -> int:
    # "1" -> 100, "12" -> 120, "123" -> 123
    if len(ms) == 1:
        return int(ms) * 100
    if len(ms) == 2:
        return int(ms) * 10
    return int(ms[:3])


def format_timestamp(ms: int, *, target_format: str = "srt") -> str:
    if ms < 0:
        raise ValidationError("Timestamp cannot be negative")
    total_seconds, millis = divmod(int(ms), 1000)
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    sep = "," if target_format == "srt" else "."
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{millis:03d}"


def format_ass_timestamp(ms: int) -> str:
    if ms < 0:
        raise ValidationError("Timestamp cannot be negative")
    total_seconds, millis = divmod(int(ms), 1000)
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    centis = millis // 10
    return f"{hours}:{minutes:02d}:{seconds:02d}.{centis:02d}"


def parse_ass_timestamp(value: str) -> int:
    raw = value.strip()
    m = re.match(r"^(?P<h>\d+):(?P<m>\d{2}):(?P<s>\d{2})\.(?P<cs>\d{2})$", raw)
    if not m:
        raise ParseError(f"Invalid ASS timestamp: {value!r}")
    h = int(m.group("h"))
    minute = int(m.group("m"))
    sec = int(m.group("s"))
    cs = int(m.group("cs"))
    if minute > 59 or sec > 59:
        raise ParseError(f"Invalid ASS timestamp components: {value!r}")
    return ((h * 3600) + (minute * 60) + sec) * 1000 + cs * 10


def sanitize_filename(name: str, *, default: str = "subtitle") -> str:
    # Strip path components and dangerous chars
    base = Path(name).name
    base = base.replace("\x00", "")
    base = unicodedata.normalize("NFKC", base).strip()
    base = base.replace(" ", "_")
    base = SAFE_FILENAME_RE.sub("", base)
    base = base.strip("._")
    if not base:
        base = default
    # Avoid reserved windows names
    reserved = {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "COM1",
        "COM2",
        "COM3",
        "COM4",
        "COM5",
        "COM6",
        "COM7",
        "COM8",
        "COM9",
        "LPT1",
        "LPT2",
        "LPT3",
        "LPT4",
        "LPT5",
        "LPT6",
        "LPT7",
        "LPT8",
        "LPT9",
    }
    stem = base.split(".")[0].upper()
    if stem in reserved:
        base = f"_{base}"
    return base[:200]


def ensure_safe_output_path(base_dir: Path, filename: str) -> Path:
    """Resolve an output path and ensure it stays within base_dir."""
    # Reject traversal attempts outright instead of silently rewriting them.
    if ".." in filename or "/" in filename or "\\" in filename:
        raise SecurityError("Output path escapes the allowed directory")
    safe_name = sanitize_filename(filename)
    base = base_dir.resolve()
    candidate = (base / safe_name).resolve()
    if base not in candidate.parents and candidate != base:
        raise SecurityError("Output path escapes the allowed directory")
    return candidate


def ensure_within_dir(base_dir: Path, target: Path) -> Path:
    base = base_dir.resolve()
    resolved = target.resolve()
    if base != resolved and base not in resolved.parents:
        raise SecurityError("Path traversal detected")
    return resolved


def guess_format_from_name(name: str) -> str | None:
    suffix = Path(name).suffix.lower().lstrip(".")
    if suffix in {"srt", "vtt", "ass", "ssa"}:
        return suffix
    return None


def clamp_non_negative(value: int) -> int:
    return value if value >= 0 else 0


def format_display_time(ms: int) -> str:
    return format_timestamp(ms, target_format="srt")


def is_binary_data(data: bytes) -> bool:
    if not data:
        return False
    # NUL bytes are a strong indicator of binary
    if b"\x00" in data:
        return True
    sample = data[:4096]
    nontext = 0
    for b in sample:
        if b < 7 or (13 < b < 32) or b == 127:
            nontext += 1
    return (nontext / len(sample)) > 0.30


def clean_text_basic(text: str) -> str:
    # Normalize unicode, strip trailing spaces per line, keep internal newlines
    text = unicodedata.normalize("NFC", text)
    lines = [ln.rstrip(" \t") for ln in normalize_newlines(text).split("\n")]
    # Collapse 3+ blank lines to a single blank line inside cue
    out: list[str] = []
    blank_run = 0
    for ln in lines:
        if ln == "":
            blank_run += 1
            if blank_run <= 1:
                out.append(ln)
        else:
            blank_run = 0
            out.append(ln)
    return "\n".join(out).strip()


def safe_int(value: object, *, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{name} must be an integer")
    return value

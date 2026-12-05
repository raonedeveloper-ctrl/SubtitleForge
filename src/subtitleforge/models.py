from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SubtitleFormat(str, Enum):
    SRT = "srt"
    VTT = "vtt"
    ASS = "ass"
    SSA = "ssa"

    @classmethod
    def from_string(cls, value: str) -> SubtitleFormat:
        normalized = value.lower().strip().lstrip(".")
        if normalized == "ssa":
            return cls.SSA
        if normalized == "ass":
            return cls.ASS
        if normalized == "srt":
            return cls.SRT
        if normalized in {"vtt", "webvtt"}:
            return cls.VTT
        raise ValueError(f"Unsupported subtitle format: {value}")

    @property
    def extension(self) -> str:
        # SSA is represented as .ass on output by default for compatibility, but we keep enum.
        if self == SubtitleFormat.SSA:
            return "ssa"
        return self.value


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(slots=True)
class SubtitleCue:
    index: int
    start_ms: int
    end_ms: int
    text: str
    style: str | None = None
    settings: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms

    def clone(self, **overrides: Any) -> SubtitleCue:
        data = {
            "index": self.index,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "text": self.text,
            "style": self.style,
            "settings": dict(self.settings),
        }
        data.update(overrides)
        return SubtitleCue(**data)


@dataclass(slots=True)
class SubtitleDocument:
    cues: list[SubtitleCue] = field(default_factory=list)
    format: SubtitleFormat | None = None
    header: str | None = None
    styles: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    source_name: str | None = None

    def clone(self, *, cues: list[SubtitleCue] | None = None) -> SubtitleDocument:
        return SubtitleDocument(
            cues=[c.clone() for c in (self.cues if cues is None else cues)],
            format=self.format,
            header=self.header,
            styles=list(self.styles),
            metadata=dict(self.metadata),
            source_name=self.source_name,
        )

    def sort_cues(self) -> None:
        self.cues.sort(key=lambda c: (c.start_ms, c.end_ms, c.index))
        self.reindex()

    def reindex(self) -> None:
        for i, cue in enumerate(self.cues, start=1):
            cue.index = i


@dataclass(slots=True)
class ValidationIssue:
    severity: Severity
    code: str
    message: str
    cue_index: int | None = None
    line: int | None = None
    suggestion: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
            "cue_index": self.cue_index,
            "line": self.line,
            "suggestion": self.suggestion,
        }


@dataclass(slots=True)
class ValidationReport:
    source_name: str
    format: str | None
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.INFO)

    @property
    def ok(self) -> bool:
        return self.error_count == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "format": self.format,
            "ok": self.ok,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "issues": [i.to_dict() for i in self.issues],
        }


@dataclass(slots=True)
class ProcessingResult:
    source_name: str
    output_name: str | None
    success: bool
    message: str
    warnings: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "output_name": self.output_name,
            "success": self.success,
            "message": self.message,
            "warnings": self.warnings,
            "details": self.details,
        }

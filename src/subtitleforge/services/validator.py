from __future__ import annotations

from collections import Counter

from ..models import Severity, SubtitleDocument, SubtitleFormat, ValidationIssue, ValidationReport
from ..parsers import parse_subtitle_text


class SubtitleValidator:
    def __init__(
        self,
        *,
        max_line_length: int = 42,
        max_lines_per_cue: int = 2,
        max_duration_ms: int = 15_000,
        min_duration_ms: int = 200,
    ) -> None:
        self.max_line_length = max_line_length
        self.max_lines_per_cue = max_lines_per_cue
        self.max_duration_ms = max_duration_ms
        self.min_duration_ms = min_duration_ms

    def validate_document(
        self, document: SubtitleDocument, *, source_name: str | None = None
    ) -> ValidationReport:
        name = source_name or document.source_name or "subtitle"
        fmt = document.format.value if document.format else None
        report = ValidationReport(source_name=name, format=fmt)

        # Parse issues from parser
        parse_issues = document.metadata.get("parse_issues") or []
        if isinstance(parse_issues, list):
            for msg in parse_issues:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="PARSE_WARNING",
                        message=str(msg),
                        suggestion="Review the source file structure; SubtitleForge attempted to parse it leniently.",
                    )
                )

        if document.metadata.get("fallback_used"):
            report.issues.append(
                ValidationIssue(
                    severity=Severity.WARNING,
                    code="ENCODING_FALLBACK",
                    message=(
                        f"File was decoded using fallback encoding '{document.metadata.get('encoding')}'. "
                        "Characters may not be original."
                    ),
                    suggestion="Convert the file to UTF-8 for best compatibility.",
                )
            )
        if document.metadata.get("bom"):
            report.issues.append(
                ValidationIssue(
                    severity=Severity.INFO,
                    code="UTF8_BOM",
                    message="UTF-8 BOM detected.",
                    suggestion="BOM is supported, but removing it can improve compatibility with some tools.",
                )
            )

        if not document.cues:
            report.issues.append(
                ValidationIssue(
                    severity=Severity.WARNING,
                    code="EMPTY_FILE",
                    message="No subtitle cues were found.",
                    suggestion="Confirm the file contains subtitle entries.",
                )
            )
            return report

        seen_keys: Counter[tuple[int, int, str]] = Counter()
        last_start = -1
        expected_index = 1

        for i, cue in enumerate(document.cues):
            cue_label = cue.index or (i + 1)

            # Timestamps
            if cue.start_ms < 0 or cue.end_ms < 0:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.ERROR,
                        code="NEGATIVE_TIMESTAMP",
                        message=f"Cue {cue_label} has a negative timestamp.",
                        cue_index=cue_label,
                        suggestion="Adjust timing so all timestamps are zero or greater.",
                    )
                )
            if cue.end_ms < cue.start_ms:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.ERROR,
                        code="END_BEFORE_START",
                        message=(
                            f"Cue {cue_label} ends before it starts ({cue.start_ms}ms > {cue.end_ms}ms)."
                        ),
                        cue_index=cue_label,
                        suggestion="Ensure end time is greater than or equal to start time.",
                    )
                )
            if cue.end_ms == cue.start_ms:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="ZERO_DURATION",
                        message=f"Cue {cue_label} has zero duration.",
                        cue_index=cue_label,
                        suggestion="Give the cue a visible duration.",
                    )
                )
            duration = cue.end_ms - cue.start_ms
            if duration > self.max_duration_ms:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.INFO,
                        code="LONG_DURATION",
                        message=f"Cue {cue_label} is unusually long ({duration} ms).",
                        cue_index=cue_label,
                        suggestion="Consider splitting long cues for readability.",
                    )
                )
            if 0 < duration < self.min_duration_ms:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.INFO,
                        code="SHORT_DURATION",
                        message=f"Cue {cue_label} is very short ({duration} ms).",
                        cue_index=cue_label,
                        suggestion="Ensure viewers have enough time to read the cue.",
                    )
                )

            # Empty text
            if not (cue.text or "").strip():
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.ERROR,
                        code="EMPTY_CUE_TEXT",
                        message=f"Cue {cue_label} has empty text.",
                        cue_index=cue_label,
                        suggestion="Remove the cue or add subtitle text.",
                    )
                )

            # Long lines / too many lines
            text = (cue.text or "").replace("\r\n", "\n")
            lines = text.split("\n") if text else []
            if len(lines) > self.max_lines_per_cue:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="TOO_MANY_LINES",
                        message=(
                            f"Cue {cue_label} has {len(lines)} lines (recommended max {self.max_lines_per_cue})."
                        ),
                        cue_index=cue_label,
                        suggestion="Split the cue into shorter blocks for readability.",
                    )
                )
            for li, line in enumerate(lines, start=1):
                if len(line) > self.max_line_length:
                    report.issues.append(
                        ValidationIssue(
                            severity=Severity.INFO,
                            code="LONG_LINE",
                            message=(
                                f"Cue {cue_label} line {li} is {len(line)} chars (recommended max {self.max_line_length})."
                            ),
                            cue_index=cue_label,
                            suggestion="Wrap or shorten the line for readability.",
                        )
                    )
                    break  # one per cue is enough

            # Duplicate detection
            key = (cue.start_ms, cue.end_ms, (cue.text or "").strip())
            seen_keys[key] += 1

            # Ordering
            if cue.start_ms < last_start:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="OUT_OF_ORDER",
                        message=f"Cue {cue_label} starts before the previous cue.",
                        cue_index=cue_label,
                        suggestion="Sort cues chronologically.",
                    )
                )
            last_start = max(last_start, cue.start_ms)

            # Sequence numbers (SRT-like expectation)
            if document.format == SubtitleFormat.SRT and cue.index != expected_index:
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="SEQUENCE_MISMATCH",
                        message=f"Cue sequence is {cue.index} but expected {expected_index}.",
                        cue_index=cue_label,
                        suggestion="Renumber cues sequentially.",
                    )
                )
            expected_index += 1

            # Overlaps
            if i > 0:
                prev = document.cues[i - 1]
                if cue.start_ms < prev.end_ms:
                    report.issues.append(
                        ValidationIssue(
                            severity=Severity.WARNING,
                            code="OVERLAP",
                            message=(
                                f"Cue {cue_label} overlaps previous cue {prev.index} "
                                f"({cue.start_ms}ms < {prev.end_ms}ms)."
                            ),
                            cue_index=cue_label,
                            suggestion="Adjust timings or merge the cues if the overlap is intentional.",
                        )
                    )

        for (start, end, text), count in seen_keys.items():
            if count > 1 and text.strip():
                report.issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        code="DUPLICATE_CUE",
                        message=f"Duplicate cue appears {count} times (start={start}ms, end={end}ms).",
                        suggestion="Remove duplicate entries if unintended.",
                    )
                )

        # Limit issue volume
        if len(report.issues) > 2000:
            report.issues = report.issues[:2000] + [
                ValidationIssue(
                    severity=Severity.INFO,
                    code="ISSUES_TRUNCATED",
                    message="Validation issue list was truncated to 2000 items.",
                    suggestion="Fix high-severity issues first and re-run validation.",
                )
            ]

        return report

    def validate_text(
        self,
        text: str,
        *,
        source_name: str | None = None,
        fmt: SubtitleFormat | str | None = None,
    ) -> ValidationReport:
        try:
            doc = parse_subtitle_text(text, source_name=source_name, fmt=fmt)
        except Exception as exc:
            report = ValidationReport(
                source_name=source_name or "subtitle",
                format=str(fmt) if fmt else None,
            )
            report.issues.append(
                ValidationIssue(
                    severity=Severity.ERROR,
                    code="PARSE_ERROR",
                    message=str(exc),
                    suggestion="Check the file format and timestamp structure.",
                )
            )
            return report
        return self.validate_document(doc, source_name=source_name)

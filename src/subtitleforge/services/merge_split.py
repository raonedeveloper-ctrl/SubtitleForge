from __future__ import annotations

from dataclasses import dataclass

from ..errors import ValidationError
from ..models import SubtitleDocument


@dataclass(slots=True)
class MergeResult:
    document: SubtitleDocument
    warnings: list[str]
    stats: dict[str, int]


@dataclass(slots=True)
class SplitResult:
    documents: list[SubtitleDocument]
    warnings: list[str]


class SubtitleMergeSplit:
    def merge(
        self, documents: list[SubtitleDocument], *, source_name: str = "merged"
    ) -> MergeResult:
        if not documents:
            raise ValidationError("At least one subtitle document is required for merge")

        merged = SubtitleDocument(
            cues=[],
            format=documents[0].format,
            source_name=source_name,
            metadata={
                "merged_from": [d.source_name or f"doc_{i + 1}" for i, d in enumerate(documents)]
            },
        )
        warnings: list[str] = []
        total = 0

        # keep stable order by adding source order offset
        for doc in documents:
            for cue in doc.cues:
                new_cue = cue.clone()
                # preserve origin in settings for traceability
                new_cue.settings = dict(new_cue.settings)
                new_cue.settings["_source_name"] = doc.source_name
                new_cue.settings["_source_order"] = len(merged.cues)
                merged.cues.append(new_cue)
                total += 1

        merged.cues.sort(
            key=lambda c: (c.start_ms, c.end_ms, int(c.settings.get("_source_order", 0)))
        )

        # Detect overlaps and simultaneous cues
        overlaps = 0
        simultaneous = 0
        for i in range(1, len(merged.cues)):
            prev = merged.cues[i - 1]
            cur = merged.cues[i]
            if cur.start_ms < prev.end_ms:
                overlaps += 1
            if cur.start_ms == prev.start_ms and cur.end_ms == prev.end_ms:
                simultaneous += 1

        if overlaps:
            warnings.append(
                f"Detected {overlaps} overlapping cue boundary(ies) after merge. Overlaps were kept; review timing if needed."
            )
        if simultaneous:
            warnings.append(
                f"Detected {simultaneous} cue(s) with identical timing (possible simultaneous dialogue). Both were preserved."
            )

        # clean internal settings
        for cue in merged.cues:
            cue.settings.pop("_source_order", None)

        merged.reindex()
        return MergeResult(
            document=merged,
            warnings=warnings,
            stats={
                "input_documents": len(documents),
                "total_cues": total,
                "overlaps": overlaps,
                "simultaneous": simultaneous,
            },
        )

    def split(
        self,
        document: SubtitleDocument,
        split_points_ms: list[int],
        *,
        source_name: str | None = None,
    ) -> SplitResult:
        if not split_points_ms:
            raise ValidationError("At least one split timestamp is required")
        points = sorted({int(p) for p in split_points_ms})
        if any(p < 0 for p in points):
            raise ValidationError("Split timestamps must be non-negative")
        if len(points) > 500:
            raise ValidationError("Too many split points")

        name = source_name or document.source_name or "subtitle"
        warnings: list[str] = []
        # Create buckets: [0, p1), [p1, p2), ..., [pn, inf)
        boundaries = [0] + points + [10**12]
        parts: list[SubtitleDocument] = []
        for i in range(len(boundaries) - 1):
            start = boundaries[i]
            end = boundaries[i + 1]
            part = document.clone(cues=[])
            part.source_name = f"{name}.part{i + 1}"
            part.metadata = dict(document.metadata)
            part.metadata["split_range_ms"] = [start, end if end < 10**12 else None]
            parts.append(part)

        # Assign cues by start time. Cues spanning boundaries go to the bucket of their start.
        for cue in document.cues:
            placed = False
            for i in range(len(boundaries) - 1):
                start = boundaries[i]
                end = boundaries[i + 1]
                if start <= cue.start_ms < end:
                    parts[i].cues.append(cue.clone())
                    placed = True
                    # warn if cue crosses boundary
                    if cue.end_ms > end and end < 10**12:
                        warnings.append(
                            f"Cue {cue.index} crosses split boundary {end}ms and was placed in part {i + 1} based on start time."
                        )
                    break
            if not placed:
                parts[-1].cues.append(cue.clone())

        # Remove empty trailing/inner parts? Keep them but warn - better to return non-empty only.
        non_empty: list[SubtitleDocument] = []
        for idx, part in enumerate(parts, start=1):
            if part.cues:
                part.reindex()
                part.metadata["part_index"] = idx
                non_empty.append(part)
        if not non_empty:
            warnings.append("Split produced no non-empty parts.")
        return SplitResult(documents=non_empty, warnings=warnings)

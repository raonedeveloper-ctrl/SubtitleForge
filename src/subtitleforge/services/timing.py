from __future__ import annotations

from dataclasses import dataclass

from ..errors import ValidationError
from ..models import SubtitleDocument


@dataclass(slots=True)
class TimingAdjustmentResult:
    document: SubtitleDocument
    applied_offset_ms: int
    clamped_cues: int
    dropped_cues: int
    warnings: list[str]


class SubtitleTiming:
    def apply_offset(
        self,
        document: SubtitleDocument,
        offset_ms: int,
        *,
        prevent_negative: bool = True,
        drop_invalid: bool = False,
    ) -> TimingAdjustmentResult:
        if not isinstance(offset_ms, int):
            raise ValidationError("Offset must be an integer number of milliseconds")

        new_doc = document.clone()
        warnings: list[str] = []
        clamped = 0
        dropped = 0
        kept = []

        for cue in new_doc.cues:
            new_start = cue.start_ms + offset_ms
            new_end = cue.end_ms + offset_ms

            if prevent_negative and (new_start < 0 or new_end < 0):
                if drop_invalid:
                    dropped += 1
                    continue
                # Clamp: shift cue forward preserving duration if possible
                duration = max(0, cue.end_ms - cue.start_ms)
                original_start, original_end = new_start, new_end
                new_start = max(0, new_start)
                new_end = max(new_start, new_start + duration)
                if original_start != new_start or original_end != new_end:
                    clamped += 1

            if new_end < new_start:
                if drop_invalid:
                    dropped += 1
                    continue
                new_end = new_start
                clamped += 1

            cue.start_ms = new_start
            cue.end_ms = new_end
            kept.append(cue)

        new_doc.cues = kept
        new_doc.reindex()

        if clamped:
            warnings.append(
                f"{clamped} cue(s) were clamped to avoid negative timestamps or invalid durations."
            )
        if dropped:
            warnings.append(
                f"{dropped} cue(s) were dropped because they became invalid after the offset."
            )
        if not new_doc.cues:
            warnings.append("All cues were removed or the document is empty.")

        return TimingAdjustmentResult(
            document=new_doc,
            applied_offset_ms=offset_ms,
            clamped_cues=clamped,
            dropped_cues=dropped,
            warnings=warnings,
        )

    def convert_fps(
        self,
        document: SubtitleDocument,
        source_fps: float,
        target_fps: float,
        *,
        prevent_negative: bool = True,
    ) -> TimingAdjustmentResult:
        if source_fps <= 0 or target_fps <= 0:
            raise ValidationError("FPS values must be greater than zero")
        if source_fps > 1000 or target_fps > 1000:
            raise ValidationError("FPS values are unreasonably large")

        ratio = source_fps / target_fps
        new_doc = document.clone()
        warnings: list[str] = [
            (
                f"FPS conversion applied using ratio {source_fps:g}/{target_fps:g} = {ratio:.8f}. "
                "Millisecond rounding may occur; review output for frame-accurate workflows."
            )
        ]
        clamped = 0
        dropped = 0

        for cue in new_doc.cues:
            new_start = int(round(cue.start_ms * ratio))
            new_end = int(round(cue.end_ms * ratio))
            if prevent_negative:
                if new_start < 0:
                    new_start = 0
                    clamped += 1
                if new_end < 0:
                    new_end = 0
                    clamped += 1
            if new_end < new_start:
                new_end = new_start
                clamped += 1
            # ensure non-zero? no, keep as-is except invalid
            cue.start_ms = new_start
            cue.end_ms = new_end

        new_doc.reindex()
        if clamped:
            warnings.append(f"{clamped} cue(s) were clamped during FPS conversion.")
        return TimingAdjustmentResult(
            document=new_doc,
            applied_offset_ms=0,
            clamped_cues=clamped,
            dropped_cues=dropped,
            warnings=warnings,
        )

    def preview_offset(
        self, document: SubtitleDocument, offset_ms: int, *, limit: int = 10
    ) -> list[dict[str, int | str]]:
        preview = []
        for cue in document.cues[:limit]:
            new_start = cue.start_ms + offset_ms
            new_end = cue.end_ms + offset_ms
            preview.append(
                {
                    "index": cue.index,
                    "before_start_ms": cue.start_ms,
                    "before_end_ms": cue.end_ms,
                    "after_start_ms": new_start,
                    "after_end_ms": new_end,
                    "text": (cue.text or "")[:80],
                }
            )
        return preview

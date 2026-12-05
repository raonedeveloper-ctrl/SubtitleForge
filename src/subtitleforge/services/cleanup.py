from __future__ import annotations

from dataclasses import dataclass

from ..models import SubtitleDocument
from ..utils import clean_text_basic, normalize_newlines


@dataclass(slots=True)
class CleanupOptions:
    remove_duplicates: bool = False
    normalize_whitespace: bool = False
    remove_empty_cues: bool = False
    normalize_line_endings: bool = True
    fix_numbering: bool = True
    trim_text: bool = False
    detect_repeated_text: bool = True


@dataclass(slots=True)
class CleanupResult:
    document: SubtitleDocument
    changes: list[str]
    warnings: list[str]
    stats: dict[str, int]


class SubtitleCleanup:
    def cleanup(self, document: SubtitleDocument, options: CleanupOptions) -> CleanupResult:
        new_doc = document.clone()
        changes: list[str] = []
        warnings: list[str] = []
        stats = {
            "removed_duplicates": 0,
            "removed_empty_cues": 0,
            "trimmed_cues": 0,
            "normalized_whitespace_cues": 0,
            "renumbered": 0,
            "repeated_text_detected": 0,
        }

        # Normalize line endings in text always when producing output; but as an operation we track.
        if options.normalize_line_endings:
            for cue in new_doc.cues:
                normalized = normalize_newlines(cue.text or "")
                if normalized != (cue.text or ""):
                    cue.text = normalized
            changes.append("Normalized line endings to LF internally.")

        # Trim / whitespace
        for cue in new_doc.cues:
            original = cue.text or ""
            updated = original
            if options.normalize_whitespace:
                updated = clean_text_basic(updated)
                if updated != original:
                    stats["normalized_whitespace_cues"] += 1
            if options.trim_text:
                stripped = updated.strip()
                if stripped != updated:
                    stats["trimmed_cues"] += 1
                    updated = stripped
            cue.text = updated

        if options.normalize_whitespace:
            changes.append(
                f"Normalized whitespace in {stats['normalized_whitespace_cues']} cue(s)."
            )
        if options.trim_text:
            changes.append(f"Trimmed surrounding whitespace in {stats['trimmed_cues']} cue(s).")

        # Remove empty
        if options.remove_empty_cues:
            kept = []
            for cue in new_doc.cues:
                if (cue.text or "").strip() == "":
                    stats["removed_empty_cues"] += 1
                else:
                    kept.append(cue)
            new_doc.cues = kept
            changes.append(f"Removed {stats['removed_empty_cues']} empty cue(s).")

        # Remove duplicates
        if options.remove_duplicates:
            seen: set[tuple[int, int, str]] = set()
            kept = []
            for cue in new_doc.cues:
                key = (cue.start_ms, cue.end_ms, (cue.text or "").strip())
                if key in seen:
                    stats["removed_duplicates"] += 1
                    continue
                seen.add(key)
                kept.append(cue)
            new_doc.cues = kept
            changes.append(f"Removed {stats['removed_duplicates']} duplicate cue(s).")

        # Detect repeated text (report only)
        if options.detect_repeated_text:
            seen_texts: dict[str, int] = {}
            for cue in new_doc.cues:
                t = (cue.text or "").strip().lower()
                if not t:
                    continue
                seen_texts[t] = seen_texts.get(t, 0) + 1
            repeated = {t: c for t, c in seen_texts.items() if c > 1}
            stats["repeated_text_detected"] = len(repeated)
            if repeated:
                # report but don't modify
                examples = list(repeated.items())[:5]
                ex_str = "; ".join(f"{count}x '{text[:40]}'" for text, count in examples)
                warnings.append(
                    f"Detected {len(repeated)} repeated text block(s). Examples: {ex_str}"
                )
                changes.append(f"Detected {len(repeated)} repeated text block(s) (reported only).")

        # Fix numbering
        if options.fix_numbering:
            before = [c.index for c in new_doc.cues]
            new_doc.reindex()
            after = [c.index for c in new_doc.cues]
            if before != after:
                stats["renumbered"] = len(new_doc.cues)
                changes.append("Renumbered cues sequentially.")
            else:
                changes.append("Cue numbering was already sequential.")

        if not changes:
            changes.append("No cleanup changes were applied.")

        return CleanupResult(document=new_doc, changes=changes, warnings=warnings, stats=stats)

    def preview(self, document: SubtitleDocument, options: CleanupOptions) -> dict[str, object]:
        # Dry-run: run on clone and return summary
        result = self.cleanup(document.clone(), options)
        return {
            "changes": result.changes,
            "warnings": result.warnings,
            "stats": result.stats,
            "original_cue_count": len(document.cues),
            "result_cue_count": len(result.document.cues),
        }

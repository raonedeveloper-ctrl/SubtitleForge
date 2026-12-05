from __future__ import annotations

from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat
from subtitleforge.services.cleanup import CleanupOptions, SubtitleCleanup


def test_cleanup_removes_duplicates_and_empty() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=1000, end_ms=2000, text="Hello"),
            SubtitleCue(index=2, start_ms=1000, end_ms=2000, text="Hello"),
            SubtitleCue(index=3, start_ms=3000, end_ms=4000, text="   "),
        ],
        format=SubtitleFormat.SRT,
    )
    options = CleanupOptions(remove_duplicates=True, remove_empty_cues=True, fix_numbering=True)
    result = SubtitleCleanup().cleanup(doc, options)
    assert len(result.document.cues) == 1
    assert result.document.cues[0].text == "Hello"
    assert result.stats["removed_duplicates"] == 1
    assert result.stats["removed_empty_cues"] == 1


def test_cleanup_normalizes_whitespace() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=1, start_ms=1000, end_ms=2000, text="  Hello   world  \n\n\nSecond  ")
        ],
        format=SubtitleFormat.SRT,
    )
    options = CleanupOptions(normalize_whitespace=True, trim_text=True)
    result = SubtitleCleanup().cleanup(doc, options)
    # clean_text_basic strips trailing spaces per line and collapses blank lines, trim strips outer
    assert "Hello   world" in result.document.cues[0].text
    assert not result.document.cues[0].text.endswith(" ")


def test_cleanup_fix_numbering() -> None:
    doc = SubtitleDocument(
        cues=[
            SubtitleCue(index=5, start_ms=1000, end_ms=2000, text="A"),
            SubtitleCue(index=9, start_ms=3000, end_ms=4000, text="B"),
        ],
        format=SubtitleFormat.SRT,
    )
    result = SubtitleCleanup().cleanup(doc, CleanupOptions(fix_numbering=True))
    assert [c.index for c in result.document.cues] == [1, 2]


def test_cleanup_preview_does_not_mutate_original() -> None:
    doc = SubtitleDocument(
        cues=[SubtitleCue(index=7, start_ms=1000, end_ms=2000, text="  Hi  ")],
        format=SubtitleFormat.SRT,
    )
    original_text = doc.cues[0].text
    original_index = doc.cues[0].index
    SubtitleCleanup().preview(doc, CleanupOptions(trim_text=True, fix_numbering=True))
    assert doc.cues[0].text == original_text
    assert doc.cues[0].index == original_index

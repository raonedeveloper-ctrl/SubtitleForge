from __future__ import annotations

from subtitleforge.models import SubtitleCue, SubtitleDocument, SubtitleFormat
from subtitleforge.services.merge_split import SubtitleMergeSplit


def _doc(name: str, cues: list[tuple[int, int, str]]) -> SubtitleDocument:
    return SubtitleDocument(
        cues=[
            SubtitleCue(index=i + 1, start_ms=s, end_ms=e, text=t)
            for i, (s, e, t) in enumerate(cues)
        ],
        format=SubtitleFormat.SRT,
        source_name=name,
    )


def test_merge_sorts_chronologically() -> None:
    d1 = _doc("a.srt", [(5000, 6000, "B")])
    d2 = _doc("b.srt", [(1000, 2000, "A")])
    result = SubtitleMergeSplit().merge([d1, d2])
    assert [c.text for c in result.document.cues] == ["A", "B"]
    assert [c.index for c in result.document.cues] == [1, 2]


def test_merge_warns_on_overlap() -> None:
    d1 = _doc("a.srt", [(1000, 3000, "A")])
    d2 = _doc("b.srt", [(2000, 4000, "B")])
    result = SubtitleMergeSplit().merge([d1, d2])
    assert result.stats["overlaps"] == 1
    assert any("overlap" in w.lower() for w in result.warnings)


def test_merge_preserves_simultaneous_dialogue() -> None:
    d1 = _doc("a.srt", [(1000, 2000, "Hello")])
    d2 = _doc("b.srt", [(1000, 2000, "World")])
    result = SubtitleMergeSplit().merge([d1, d2])
    assert len(result.document.cues) == 2
    assert result.stats["simultaneous"] == 1


def test_split_by_timestamps() -> None:
    doc = _doc("a.srt", [(1000, 2000, "A"), (5000, 6000, "B"), (9000, 10000, "C")])
    result = SubtitleMergeSplit().split(doc, [4000, 8000])
    assert len(result.documents) == 3
    assert result.documents[0].cues[0].text == "A"
    assert result.documents[1].cues[0].text == "B"
    assert result.documents[2].cues[0].text == "C"

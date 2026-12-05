from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..errors import UnsupportedFormatError
from ..models import SubtitleDocument, SubtitleFormat
from ..parsers import get_parser, parse_subtitle_text, read_subtitle_file
from ..utils import sanitize_filename

SUPPORTED_CONVERSIONS: set[tuple[SubtitleFormat, SubtitleFormat]] = {
    (SubtitleFormat.SRT, SubtitleFormat.VTT),
    (SubtitleFormat.VTT, SubtitleFormat.SRT),
    (SubtitleFormat.ASS, SubtitleFormat.SRT),
    (SubtitleFormat.SSA, SubtitleFormat.SRT),
    (SubtitleFormat.SRT, SubtitleFormat.ASS),
    (SubtitleFormat.VTT, SubtitleFormat.ASS),
    (SubtitleFormat.ASS, SubtitleFormat.VTT),
    (SubtitleFormat.SSA, SubtitleFormat.VTT),
    (SubtitleFormat.ASS, SubtitleFormat.ASS),
    (SubtitleFormat.SSA, SubtitleFormat.ASS),
    (SubtitleFormat.SRT, SubtitleFormat.SRT),
    (SubtitleFormat.VTT, SubtitleFormat.VTT),
}


def _parse_target_format(value: str) -> SubtitleFormat:
    try:
        return SubtitleFormat.from_string(value)
    except ValueError as exc:
        raise UnsupportedFormatError(str(exc)) from exc


@dataclass(slots=True)
class ConversionResult:
    document: SubtitleDocument
    output_text: str
    output_name: str
    warnings: list[str]


class SubtitleConverter:
    def convert_document(
        self,
        document: SubtitleDocument,
        target_format: SubtitleFormat | str,
        *,
        source_name: str | None = None,
    ) -> ConversionResult:
        target = (
            target_format
            if isinstance(target_format, SubtitleFormat)
            else _parse_target_format(target_format)
        )
        source_fmt = document.format or SubtitleFormat.SRT

        if (source_fmt, target) not in SUPPORTED_CONVERSIONS:
            raise UnsupportedFormatError(
                f"Conversion from {source_fmt.value} to {target.value} is not supported"
            )

        warnings: list[str] = []
        self._collect_conversion_warnings(document, source_fmt, target, warnings)

        out_doc = document.clone()
        out_doc.format = target
        # When converting to ASS, ensure raw text is regenerated from plain text.
        if target in {SubtitleFormat.ASS, SubtitleFormat.SSA}:
            for cue in out_doc.cues:
                # drop raw ASS override text so renderer escapes plain text cleanly
                cue.settings.pop("ass_text_raw", None)
                if not cue.style:
                    cue.style = "Default"
        else:
            # Leaving ASS/VTT specific settings is harmless but not needed
            pass

        parser = get_parser(target)
        output_text = parser.render(out_doc)
        output_name = self.output_name_for(
            source_name or document.source_name or "subtitle", target
        )

        return ConversionResult(
            document=out_doc,
            output_text=output_text,
            output_name=output_name,
            warnings=warnings,
        )

    def convert_text(
        self,
        text: str,
        target_format: SubtitleFormat | str,
        *,
        source_name: str | None = None,
        source_format: SubtitleFormat | str | None = None,
    ) -> ConversionResult:
        doc = parse_subtitle_text(text, source_name=source_name, fmt=source_format)
        return self.convert_document(doc, target_format, source_name=source_name)

    def convert_file(
        self,
        input_path: Path,
        target_format: SubtitleFormat | str,
        *,
        source_format: SubtitleFormat | str | None = None,
    ) -> ConversionResult:
        doc = read_subtitle_file(input_path, fmt=source_format)
        return self.convert_document(doc, target_format, source_name=input_path.name)

    def output_name_for(self, source_name: str, target_format: SubtitleFormat) -> str:
        safe = sanitize_filename(source_name, default="subtitle")
        p = Path(safe)
        stem = p.stem or "subtitle"
        # Preserve stem but use target extension
        ext = (
            "ass"
            if target_format in {SubtitleFormat.ASS, SubtitleFormat.SSA}
            else target_format.value
        )
        # If original was .ssa and target is ssa keep .ssa, but we default to ass for ASS.
        if target_format == SubtitleFormat.SSA:
            ext = "ssa"
        return f"{stem}.{ext}"

    def _collect_conversion_warnings(
        self,
        document: SubtitleDocument,
        source: SubtitleFormat,
        target: SubtitleFormat,
        warnings: list[str],
    ) -> None:
        if source in {SubtitleFormat.ASS, SubtitleFormat.SSA} and target in {
            SubtitleFormat.SRT,
            SubtitleFormat.VTT,
        }:
            # detect styling/overrides
            has_overrides = any(
                "{" in (cue.settings.get("ass_text_raw") or "") for cue in document.cues
            )
            has_non_default_style = any(
                (cue.style and cue.style.lower() != "default") for cue in document.cues
            )
            if has_overrides or has_non_default_style or document.styles:
                warnings.append(
                    "ASS/SSA styling, positioning, and override tags are not preserved in plain-text subtitle formats; only text content and timing were converted."
                )
        if source == SubtitleFormat.VTT and target == SubtitleFormat.SRT:
            has_settings = any(cue.settings.get("vtt_settings") for cue in document.cues)
            has_ids = any(cue.settings.get("vtt_cue_id") for cue in document.cues)
            if has_settings or has_ids or document.styles:
                warnings.append(
                    "WebVTT cue settings, cue identifiers, and style blocks are not preserved in SRT output."
                )
        if source == SubtitleFormat.SRT and target == SubtitleFormat.VTT:
            # no major loss, but note header normalization
            pass
        if target in {SubtitleFormat.ASS, SubtitleFormat.SSA} and source in {
            SubtitleFormat.SRT,
            SubtitleFormat.VTT,
        }:
            warnings.append(
                "Converted to ASS with default styling. Original SRT/VTT files do not contain ASS font/position styling."
            )
        # empty
        if not document.cues:
            warnings.append("The input contains no subtitle cues.")

        # check for unsupported requested format by extension sanity
        if target not in {
            SubtitleFormat.SRT,
            SubtitleFormat.VTT,
            SubtitleFormat.ASS,
            SubtitleFormat.SSA,
        }:
            raise UnsupportedFormatError(f"Unsupported target format: {target}")

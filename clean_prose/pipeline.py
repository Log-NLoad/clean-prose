"""Pipeline orchestration connecting the region scanner and rule-stage submodules."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from clean_prose.rules import (
    lint_prose,
    normalize_math_span,
    normalize_persian_prose,
    normalize_structural_region,
    normalize_structural_regions,
)
from clean_prose.scanner import resolve_format, scan_document
from clean_prose.types import (
    DEFAULT_LINT_CONFIG,
    CleanProseReport,
    Diagnostic,
    Format,
    FormatArg,
    GlossSummary,
    LangMode,
    LintConfig,
    Region,
    SurfaceDiff,
    ZoneKind,
)

RegionNormalizer = Callable[..., str]
ProseLinter = Callable[..., tuple[list[Diagnostic], GlossSummary | None]]


@dataclass(frozen=True)
class PipelineStages:
    """Rule-stage callables executed by the pipeline inside zone boundaries."""

    persian_normalizer: RegionNormalizer = normalize_persian_prose
    math_normalizer: RegionNormalizer = normalize_math_span
    structural_normalizer: RegionNormalizer = normalize_structural_region
    prose_linter: ProseLinter = lint_prose


DEFAULT_STAGES = PipelineStages()


def process_text(
    text: str,
    *,
    doc_format: FormatArg = "auto",
    lang_mode: LangMode = "auto",
    filename: str | Path | None = None,
    stages: PipelineStages = DEFAULT_STAGES,
    lint_config: LintConfig = DEFAULT_LINT_CONFIG,
) -> tuple[str, CleanProseReport]:
    """Run zone-protected Surface Normalization and advisory Prose Lint on text.

    Pure, side-effect-free API returning `(normalized_text, report)`.
    """
    resolved_format: Format = resolve_format(doc_format, filename)
    scan = scan_document(text, doc_format=resolved_format, lang_mode=lang_mode)

    pieces: list[str] = []
    diffs: list[SurfaceDiff] = []

    use_default_structural = (
        stages.structural_normalizer is normalize_structural_region
    )
    structural_outputs = (
        normalize_structural_regions(scan.regions, doc_format=resolved_format)
        if use_default_structural
        else None
    )

    for idx, region in enumerate(scan.regions):
        updated = _apply_surface_stages(
            region,
            resolved_format,
            stages,
            structural_override=(
                structural_outputs[idx] if structural_outputs is not None else None
            ),
        )
        pieces.append(updated)
        if updated != region.text:
            diffs.append(
                SurfaceDiff(
                    line=region.line,
                    start=region.start,
                    end=region.end,
                    zone=region.kind.value,
                    reason=region.reason,
                    before=region.text,
                    after=updated,
                )
            )

    normalized = "".join(pieces)
    post_scan = (
        scan_document(normalized, doc_format=resolved_format, lang_mode=lang_mode)
        if normalized != text
        else scan
    )
    prose_regions: tuple[Region, ...] = tuple(
        r
        for r in post_scan.regions
        if r.kind is ZoneKind.PROSE and r.reason not in ("html_comment", "md_callout_hr")
    )
    if stages.prose_linter is lint_prose:
        warnings_list, gloss_summary = lint_prose(
            prose_regions,
            doc_format=resolved_format,
            lang_mode=lang_mode,
            hints=post_scan.prose_hints,
            config=lint_config,
        )
    else:
        warnings_list, gloss_summary = stages.prose_linter(
            prose_regions,
            doc_format=resolved_format,
            lang_mode=lang_mode,
        )

    report = CleanProseReport(
        format=resolved_format,
        lang=lang_mode,
        detected_languages=post_scan.detected_languages,
        scoped_to_main=post_scan.scoped_to_main,
        changed=normalized != text,
        surface_diffs=tuple(diffs),
        warnings=tuple(warnings_list),
        gloss_summary=gloss_summary,
        regions=post_scan.regions,
        file=str(filename) if filename is not None else None,
    )
    return normalized, report


def _apply_surface_stages(
    region: Region,
    doc_format: Format,
    stages: PipelineStages,
    *,
    structural_override: str | None = None,
) -> str:
    """Enforce strict zone isolation before invoking any Surface Normalization stage."""
    if region.kind is ZoneKind.PROTECTED:
        return region.text

    if region.kind is ZoneKind.MATH:
        return stages.math_normalizer(
            region.text, region=region, doc_format=doc_format
        )

    out = (
        structural_override
        if structural_override is not None
        else stages.structural_normalizer(
            region.text, region=region, doc_format=doc_format
        )
    )
    if region.lang == "fa":
        out = stages.persian_normalizer(out, region=region, doc_format=doc_format)
    return out

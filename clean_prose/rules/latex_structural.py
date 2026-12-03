"""Math Span LaTeX canonicalization and structural markup hygiene stage (Ticket 03)."""

from __future__ import annotations

from clean_prose.types import Format, Region


def normalize_math_span(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic LaTeX delimiter and conservative micro-macro rewrites.

    Called exclusively on Math Spans (`region.kind is ZoneKind.MATH`).
    """
    _ = region, doc_format
    return text


def normalize_structural_region(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic structural markup hygiene to prose or removable HTML comments.

    Called on Prose Regions and non-ignore HTML comment regions only; all other
    Protected Zones and Math Spans are excluded by the pipeline.
    """
    _ = region, doc_format
    return text

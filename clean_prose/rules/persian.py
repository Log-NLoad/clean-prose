"""Persian Surface Normalization stage submodule (Ticket 02)."""

from __future__ import annotations

from clean_prose.types import Format, Region


def normalize_persian_prose(text: str, *, region: Region, doc_format: Format) -> str:
    """Apply deterministic Persian Surface Normalization to a Persian Prose Region.

    Called exclusively on Prose Regions classified as Persian (`region.lang == "fa"`).
    Protected Zones, Math Spans, and English blocks never enter this stage.
    """
    _ = region, doc_format
    return text

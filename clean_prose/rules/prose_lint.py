"""Advisory Prose Lint and Persian First-Mention Gloss coverage stage (Ticket 04)."""

from __future__ import annotations

from collections.abc import Sequence

from clean_prose.types import Diagnostic, Format, GlossSummary, LangMode, Region


def lint_prose(
    prose_regions: Sequence[Region],
    *,
    doc_format: Format,
    lang_mode: LangMode,
) -> tuple[list[Diagnostic], GlossSummary | None]:
    """Emit non-destructive advisory Prose Lint diagnostics and gloss coverage.

    Receives exclusively Prose Regions (`region.kind is ZoneKind.PROSE`).
    Protected Zones and Math Spans are structurally excluded before invocation.
    """
    _ = prose_regions, doc_format, lang_mode
    return [], None

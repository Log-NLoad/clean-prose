"""Conflict-free rule-stage submodules for Surface Normalization and Prose Lint."""

from __future__ import annotations

from clean_prose.rules.latex_structural import (
    normalize_math_span,
    normalize_structural_region,
    normalize_structural_regions,
)
from clean_prose.rules.persian import normalize_persian_prose
from clean_prose.rules.prose_lint import lint_prose

__all__ = [
    "lint_prose",
    "normalize_math_span",
    "normalize_persian_prose",
    "normalize_structural_region",
    "normalize_structural_regions",
]

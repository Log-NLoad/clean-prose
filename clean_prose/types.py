"""Domain types for clean-prose scanning, Surface Normalization, and Prose Lint."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal

Format = Literal["md", "html", "tex", "txt"]
FormatArg = Literal["auto", "md", "html", "tex", "txt"]
LangMode = Literal["auto", "fa", "en"]
BlockLang = Literal["fa", "en", "neutral"]
GapKind = Literal["none", "space", "zone"]


class ZoneKind(str, Enum):
    """Disjoint document zone classification."""

    PROTECTED = "protected"
    MATH = "math"
    PROSE = "prose"


@dataclass(frozen=True)
class Region:
    """Single contiguous, disjoint slice of the input document."""

    kind: ZoneKind
    start: int
    end: int
    text: str
    reason: str
    lang: BlockLang | None = None
    line: int = 1
    block: int = 1
    in_callout: bool = False
    callout_prefix: str = ""
    gap_before: GapKind = "none"


@dataclass(frozen=True)
class BulletHint:
    """Structural bullet-item metadata extracted by the scanner for HTML/LaTeX lists."""

    line: int
    block: int
    is_bold_leadin: bool
    excerpt: str


@dataclass(frozen=True)
class ItalicHint:
    """Structural italic-span metadata extracted by the scanner for HTML/LaTeX markup."""

    line: int
    block: int
    excerpt: str
    word_count: int


@dataclass(frozen=True)
class ProseHints:
    """Markup-level prose hints computed once by the scanner without leaking Protected Zones."""

    has_math: bool = False
    bullets: tuple[BulletHint, ...] = ()
    italic_spans: tuple[ItalicHint, ...] = ()


DEFAULT_PROSE_HINTS = ProseHints()


@dataclass(frozen=True)
class LintConfig:
    """Configurable thresholds for advisory Prose Lint and gloss coverage."""

    meta_signpost_block_min: int = 2
    meta_signpost_doc_min: int = 3
    meta_signpost_doc_per_1k: float = 15.0
    rather_than_min_count: int = 2
    rather_than_max_per_1k: float = 2.5
    em_dash_min_count: int = 3
    em_dash_max_per_1k: float = 4.0
    bold_leadin_min_count: int = 3
    bold_leadin_max_ratio: float = 0.6
    italic_min_spans: int = 4
    italic_max_per_1k: float = 20.0
    italic_max_word_ratio: float = 0.12
    gloss_low_min_words_technical: int = 60
    gloss_low_min_per_1k: float = 3.0
    gloss_low_min_words_sparse: int = 250
    gloss_clutter_min_count: int = 5
    gloss_clutter_max_per_1k: float = 45.0


DEFAULT_LINT_CONFIG = LintConfig()


@dataclass(frozen=True)
class ScanResult:
    """Output of the two-stage region scanner."""

    regions: tuple[Region, ...]
    scoped_to_main: bool
    detected_languages: tuple[str, ...]
    prose_hints: ProseHints = DEFAULT_PROSE_HINTS


@dataclass(frozen=True)
class SurfaceDiff:
    """Single deterministic Surface Normalization edit."""

    line: int
    start: int
    end: int
    zone: str
    reason: str
    before: str
    after: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "start": self.start,
            "end": self.end,
            "zone": self.zone,
            "reason": self.reason,
            "before": self.before,
            "after": self.after,
        }


@dataclass(frozen=True)
class Diagnostic:
    """Non-blocking advisory Prose Lint finding."""

    code: str
    line: int
    block: int
    lang: str
    message: str
    excerpt: str
    guidance: str
    severity: str = "advisory"

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "line": self.line,
            "block": self.block,
            "lang": self.lang,
            "message": self.message,
            "excerpt": self.excerpt,
            "guidance": self.guidance,
        }


@dataclass(frozen=True)
class GlossSummary:
    """Persian English-Term Coverage Summary for First-Mention Gloss review."""

    word_count: int
    unique_gloss_count: int
    density_per_1k_words: float
    unique_terms: tuple[str, ...]
    duplicate_terms: tuple[str, ...]
    flags: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "word_count": self.word_count,
            "unique_gloss_count": self.unique_gloss_count,
            "density_per_1k_words": self.density_per_1k_words,
            "unique_terms": list(self.unique_terms),
            "duplicate_terms": list(self.duplicate_terms),
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class CleanProseReport:
    """Structured result emitted by clean-prose processing."""

    format: Format
    lang: LangMode
    detected_languages: tuple[str, ...]
    scoped_to_main: bool
    changed: bool
    surface_diffs: tuple[SurfaceDiff, ...]
    warnings: tuple[Diagnostic, ...]
    gloss_summary: GlossSummary | None
    regions: tuple[Region, ...]
    file: str | None = None

    def zone_summary(self) -> dict[str, Any]:
        protected = 0
        math = 0
        prose = 0
        prose_by_lang: dict[str, int] = {}
        for region in self.regions:
            if region.kind is ZoneKind.PROTECTED:
                protected += 1
            elif region.kind is ZoneKind.MATH:
                math += 1
            else:
                prose += 1
                if region.lang in ("fa", "en"):
                    prose_by_lang[region.lang] = prose_by_lang.get(region.lang, 0) + 1
        return {
            "protected": protected,
            "math": math,
            "prose": prose,
            "prose_by_lang": dict(sorted(prose_by_lang.items())),
        }

    def to_dict(self, *, exit_code: int) -> dict[str, Any]:
        return {
            "file": self.file,
            "format": self.format,
            "lang": self.lang,
            "detected_languages": list(self.detected_languages),
            "scoped_to_main": self.scoped_to_main,
            "changed": self.changed,
            "surface_diff_count": len(self.surface_diffs),
            "surface_diffs": [diff.to_dict() for diff in self.surface_diffs],
            "warning_count": len(self.warnings),
            "warnings": [warning.to_dict() for warning in self.warnings],
            "gloss_summary": (
                self.gloss_summary.to_dict() if self.gloss_summary is not None else None
            ),
            "zone_summary": self.zone_summary(),
            "exit_code": exit_code,
        }

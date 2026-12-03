"""Public pure Python API for clean-prose."""

from __future__ import annotations

from clean_prose.cli import compute_exit_code, main
from clean_prose.pipeline import DEFAULT_STAGES, PipelineStages, process_text
from clean_prose.scanner import resolve_format, scan_document
from clean_prose.types import (
    BlockLang,
    CleanProseReport,
    Diagnostic,
    Format,
    FormatArg,
    GlossSummary,
    LangMode,
    Region,
    ScanResult,
    SurfaceDiff,
    ZoneKind,
)

__all__ = [
    "BlockLang",
    "CleanProseReport",
    "DEFAULT_STAGES",
    "Diagnostic",
    "Format",
    "FormatArg",
    "GlossSummary",
    "LangMode",
    "PipelineStages",
    "Region",
    "ScanResult",
    "SurfaceDiff",
    "ZoneKind",
    "compute_exit_code",
    "main",
    "process_text",
    "resolve_format",
    "scan_document",
]

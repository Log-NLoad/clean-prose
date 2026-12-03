"""CLI entrypoint enforcing --fix, --check, --strict, --json, --format, and --lang."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys
from typing import TextIO

from clean_prose.pipeline import DEFAULT_STAGES, PipelineStages, process_text
from clean_prose.types import (
    DEFAULT_LINT_CONFIG,
    CleanProseReport,
    FormatArg,
    LangMode,
    LintConfig,
)


def compute_exit_code(
    report: CleanProseReport,
    *,
    fix: bool,
    strict: bool,
) -> int:
    """Compute CLI exit code per contract.

    - `--fix` writes surface updates and exits `0` (`1` only if `--strict` and advisory warnings remain).
    - `--check` exits `1` on unfixed surface diffs, `0` when only advisory warnings remain (`1` under `--strict`).
    """
    if not fix and report.changed:
        return 1
    if strict and report.warnings:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clean-prose",
        description=(
            "Zone-protected deterministic Surface Normalization and advisory "
            "Prose Lint for English and Persian technical documents."
        ),
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--fix",
        action="store_true",
        help="Write deterministic Surface Normalization updates and print advisory warnings.",
    )
    mode_group.add_argument(
        "--check",
        action="store_true",
        help="Dry-run verification: exit 1 if unfixed surface diffs remain (default mode).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Promote advisory Prose Lint warnings to exit code 1.",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit machine-readable JSON diagnostics to stdout.",
    )
    parser.add_argument(
        "--format",
        dest="doc_format",
        choices=("auto", "md", "html", "tex", "txt"),
        default="auto",
        help="Input document format (default: auto by extension).",
    )
    parser.add_argument(
        "--lang",
        dest="lang_mode",
        choices=("auto", "fa", "en"),
        default="auto",
        help="Language classification mode (default: auto per-block detection).",
    )
    parser.add_argument(
        "--em-dash-max-per-1k",
        dest="em_dash_max_per_1k",
        type=float,
        default=DEFAULT_LINT_CONFIG.em_dash_max_per_1k,
        help=(
            "Advisory em-dash density ceiling per 1,000 prose words "
            f"(default: {DEFAULT_LINT_CONFIG.em_dash_max_per_1k:g})."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional output path for --fix on a single input.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Input file paths (omit or pass '-' to read stdin).",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stages: PipelineStages = DEFAULT_STAGES,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the clean-prose CLI and return its process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    fix_mode: bool = bool(args.fix)
    strict_mode: bool = bool(args.strict)
    json_mode: bool = bool(args.json_output)
    doc_format: FormatArg = args.doc_format
    lang_mode: LangMode = args.lang_mode
    output_path: Path | None = args.output
    file_args: list[str] = list(args.files) if args.files else ["-"]

    if args.em_dash_max_per_1k < 0:
        err_stream.write("error: --em-dash-max-per-1k must be non-negative.\n")
        return 2
    lint_config = LintConfig(em_dash_max_per_1k=args.em_dash_max_per_1k)

    if output_path is not None and len(file_args) > 1:
        err_stream.write("error: --output cannot be used with multiple input files.\n")
        return 2

    reports_with_codes: list[tuple[CleanProseReport, int]] = []
    overall_exit = 0

    for target in file_args:
        if target == "-":
            raw_text = in_stream.read()
            source_path: Path | None = None
        else:
            source_path = Path(target)
            if not source_path.is_file():
                err_stream.write(f"error: file not found: {source_path}\n")
                return 2
            raw_text = source_path.read_text(encoding="utf-8")

        normalized, report = process_text(
            raw_text,
            doc_format=doc_format,
            lang_mode=lang_mode,
            filename=source_path,
            stages=stages,
            lint_config=lint_config,
        )
        code = compute_exit_code(report, fix=fix_mode, strict=strict_mode)
        if code != 0:
            overall_exit = code

        if fix_mode:
            if output_path is not None:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(normalized, encoding="utf-8")
            elif source_path is not None:
                if normalized != raw_text:
                    source_path.write_text(normalized, encoding="utf-8")
            elif not json_mode:
                out_stream.write(normalized)

        reports_with_codes.append((report, code))

    if json_mode:
        if len(reports_with_codes) == 1:
            report, code = reports_with_codes[0]
            payload = report.to_dict(exit_code=code)
        else:
            payload = {
                "files": [r.to_dict(exit_code=c) for r, c in reports_with_codes],
                "surface_diff_count": sum(len(r.surface_diffs) for r, _ in reports_with_codes),
                "warning_count": sum(len(r.warnings) for r, _ in reports_with_codes),
                "exit_code": overall_exit,
            }
        out_stream.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    else:
        diag_stream = (
            err_stream
            if fix_mode and file_args == ["-"] and output_path is None
            else out_stream
        )
        for report, _ in reports_with_codes:
            _write_human_report(report, fix=fix_mode, stream=diag_stream)

    return overall_exit


def _write_human_report(
    report: CleanProseReport,
    *,
    fix: bool,
    stream: TextIO,
) -> None:
    label = report.file or "<stdin>"
    if report.changed:
        verb = "fixed" if fix else "needs-fix"
        stream.write(
            f"{label}: {verb} ({len(report.surface_diffs)} surface diff(s))\n"
        )
    for warning in report.warnings:
        stream.write(
            f"{label}:{warning.line}: [{warning.code}] {warning.message}"
            f" ({warning.guidance})\n"
        )
    if report.gloss_summary is not None:
        gs = report.gloss_summary
        stream.write(
            f"{label}: English-Term Coverage Summary: "
            f"{gs.unique_gloss_count} unique gloss(es), "
            f"{gs.density_per_1k_words:.2f}/1k words"
            f" ({gs.word_count} words)\n"
        )
        if gs.duplicate_terms:
            stream.write(
                f"{label}:   duplicate glosses: {', '.join(gs.duplicate_terms)}\n"
            )
        for flag in gs.flags:
            stream.write(f"{label}:   flag: {flag}\n")

"""Interface-anchored Seam 1 tests for clean-prose CLI and pure Python API."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CLI_SCRIPT = REPO_ROOT / "scripts" / "clean_prose.py"


class CleanProseSeamTests(unittest.TestCase):
    """Seam 1: CLI and pure Python API boundary tests."""

    def _run_cli(
        self,
        *args: str,
        stdin_text: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI_SCRIPT), *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_format_auto_detection_and_override_via_cli_and_api(self) -> None:
        from clean_prose import process_text

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cases = [
                ("note.md", "md", "# Title\n\nSimple prose.\n"),
                ("page.html", "html", "<p>Simple prose.</p>\n"),
                ("paper.tex", "tex", "\\section{Intro}\nSimple prose.\n"),
                ("plain.txt", "txt", "Simple prose.\n"),
            ]
            for filename, expected_fmt, content in cases:
                path = base / filename
                path.write_text(content, encoding="utf-8")

                proc = self._run_cli("--check", "--json", str(path))
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                payload = json.loads(proc.stdout)
                self.assertEqual(payload["format"], expected_fmt)
                self.assertEqual(payload["lang"], "auto")
                self.assertFalse(payload["changed"])
                self.assertEqual(payload["surface_diff_count"], 0)
                self.assertEqual(payload["warning_count"], 0)
                self.assertEqual(payload["exit_code"], 0)

            # Explicit --format override wins over extension
            md_as_txt = base / "override.md"
            md_as_txt.write_text("Plain text only.\n", encoding="utf-8")
            proc = self._run_cli("--check", "--json", "--format", "txt", "--lang", "en", str(md_as_txt))
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["format"], "txt")
            self.assertEqual(payload["lang"], "en")

        # Pure API matches contract
        normalized, report = process_text("Simple prose.\n", doc_format="auto", filename="sample.md")
        self.assertEqual(normalized, "Simple prose.\n")
        self.assertEqual(report.format, "md")
        self.assertFalse(report.changed)
        self.assertEqual("".join(r.text for r in report.regions), "Simple prose.\n")

    def test_markdown_and_obsidian_protected_zones_math_spans_and_callouts(self) -> None:
        from clean_prose import PipelineStages, ZoneKind, process_text

        doc = (
            "---\n"
            "title: Raw Frontmatter\n"
            "tags: [signals]\n"
            "---\n"
            "\n"
            "Intro prose with `inline_code` and ``nested `tick` code`` and $x^2 + 1$ and \\(a + b\\).\n"
            "Currency stays prose: $5 and $10.\n"
            "See [Guide](https://example.com/path?a=1) and <https://example.org/raw> and "
            "[[Linear Algebra]] and [[Fourier Transform|Alias Text]] and ![[fig-01.svg|400]].\n"
            "\n"
            "```python\n"
            "def f(x): return x + 1\n"
            "```\n"
            "\n"
            "> Plain blockquote line must stay verbatim.\n"
            "> Second quoted line stays verbatim.\n"
            "\n"
            "> [!example]- Callout Title\n"
            "> Callout body prose with $y = 2$.\n"
            "> \\[\n"
            "> z = x + y\n"
            "> \\]\n"
            "> ```bash\n"
            "> echo keep_me\n"
            "> ```\n"
            "\n"
            "$$\n"
            "E = mc^2\n"
            "$$\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "Ignored block prose stays verbatim.\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "<!-- style:ignore-next-line -->\n"
            "Single ignored line stays verbatim.\n"
            "\n"
            "<div data-style-ignore>Ignored HTML block in md.</div>\n"
            "<blockquote>Verbatim HTML quote in md.</blockquote>\n"
            "<!-- boilerplate comment -->\n"
            "Final prose line.\n"
        )

        linted_texts: list[str] = []
        math_seen: list[tuple[str, bool, str]] = []

        def mark_prose(text: str, *, region, doc_format):
            if region.reason == "html_comment":
                return text  # leave comment untouched in this test
            return text.replace("prose", "PROSE").replace("Title", "TITLE").replace("Alias", "ALIAS")

        def mark_math(text: str, *, region, doc_format):
            math_seen.append((text, region.in_callout, region.callout_prefix))
            return text

        def capture_lint(prose_regions, *, doc_format, lang_mode):
            linted_texts.extend(r.text for r in prose_regions)
            return [], None

        stages = PipelineStages(
            structural_normalizer=mark_prose,
            math_normalizer=mark_math,
            prose_linter=capture_lint,
        )

        normalized, report = process_text(doc, doc_format="md", lang_mode="en", stages=stages)

        # Exact partition invariant
        self.assertEqual("".join(r.text for r in report.regions), normalized)

        # Prose regions were transformed
        self.assertIn("Intro PROSE with `inline_code`", normalized)
        self.assertIn("Currency stays PROSE: $5 and $10.", normalized)
        self.assertIn("[[Fourier Transform|ALIAS Text]]", normalized)
        self.assertIn("> [!example]- Callout TITLE\n", normalized)
        self.assertIn("> Callout body PROSE with $y = 2$.\n", normalized)
        self.assertIn("Final PROSE line.\n", normalized)

        # Protected Zones are 100% immune (untouched by normalizer & invisible to Prose Lint)
        linted_blob = "".join(linted_texts)
        protected_snippets = [
            "title: Raw Frontmatter",
            "`inline_code`",
            "``nested `tick` code``",
            "https://example.com/path?a=1",
            "https://example.org/raw",
            "[[Linear Algebra]]",
            "![[fig-01.svg|400]]",
            "def f(x): return x + 1",
            "> Plain blockquote line must stay verbatim.",
            "echo keep_me",
            "Ignored block prose stays verbatim.",
            "Single ignored line stays verbatim.",
            "Ignored HTML block in md.",
            "Verbatim HTML quote in md.",
            "<!-- boilerplate comment -->",
        ]
        for snippet in protected_snippets:
            self.assertIn(snippet, normalized)
            self.assertNotIn(snippet, linted_blob)

        # Math Spans are isolated from prose & lint, and callout display math preserves callout metadata
        math_texts = [m[0] for m in math_seen]
        self.assertIn("$x^2 + 1$", math_texts)
        self.assertIn("\\(a + b\\)", math_texts)
        self.assertIn("$y = 2$", math_texts)
        self.assertIn("$$\nE = mc^2\n$$", math_texts)
        callout_display = [m for m in math_seen if "z = x + y" in m[0]]
        self.assertEqual(len(callout_display), 1)
        self.assertTrue(callout_display[0][1])
        self.assertEqual(callout_display[0][2], "> ")
        self.assertNotIn("x^2 + 1", linted_blob)
        self.assertNotIn("E = mc^2", linted_blob)
        self.assertNotIn("z = x + y", linted_blob)

        # Verify ZoneKind counts are non-zero for all three disjoint zones
        summary = report.zone_summary()
        self.assertGreater(summary["protected"], 0)
        self.assertGreater(summary["math"], 0)
        self.assertGreater(summary["prose"], 0)

    def test_html_main_scoping_and_fragment_zone_protection(self) -> None:
        from clean_prose import PipelineStages, process_text

        full_html = (
            "<!DOCTYPE html>\n"
            "<html lang=\"en\">\n"
            "<head>\n"
            "  <title>Shell prose title</title>\n"
            "  <style>.prose { font-family: Vazirmatn; }</style>\n"
            "</head>\n"
            "<body>\n"
            "  <header>Shell header prose must stay untouched</header>\n"
            "  <main id=\"study-main\">\n"
            "    <p data-note=\"attr prose\" class=\"lead\">Main <strong>prose</strong> with "
            "<span class=\"tex\">\\alpha + \\beta</span> and https://example.com/prose.</p>\n"
            "    <div class=\"math tex-block\">\\int_0^1 x\\,dx</div>\n"
            "    <blockquote>Quoted prose stays verbatim.</blockquote>\n"
            "    <pre><code>code prose()</code></pre>\n"
            "    <svg viewBox=\"0 0 10 10\"><text>svg prose</text></svg>\n"
            "    <style>.scoped { content: 'prose'; }</style>\n"
            "    <script>const msg = 'script prose';</script>\n"
            "    <section data-style-ignore><p>Ignored section prose.</p></section>\n"
            "    <!-- style:ignore-start -->\n"
            "    <p>Comment-ignored prose.</p>\n"
            "    <!-- style:ignore-end -->\n"
            "    <!-- stray boilerplate -->\n"
            "  </main>\n"
            "  <footer>Shell footer prose untouched</footer>\n"
            "  <script>console.log('study engine prose');</script>\n"
            "</body>\n"
            "</html>\n"
        )

        linted: list[str] = []
        math_seen: list[str] = []

        def upper_prose(text: str, *, region, doc_format):
            if region.reason == "html_comment":
                return text
            return text.replace("prose", "PROSE")

        def collect_math(text: str, *, region, doc_format):
            math_seen.append(text)
            return text

        def collect_lint(prose_regions, *, doc_format, lang_mode):
            linted.extend(r.text for r in prose_regions)
            return [], None

        stages = PipelineStages(
            structural_normalizer=upper_prose,
            math_normalizer=collect_math,
            prose_linter=collect_lint,
        )

        normalized, report = process_text(full_html, doc_format="html", lang_mode="en", stages=stages)
        self.assertTrue(report.scoped_to_main)
        self.assertEqual("".join(r.text for r in report.regions), normalized)

        # Inside <main> prose was processed
        self.assertIn("Main <strong>PROSE</strong>", normalized)
        self.assertEqual(math_seen, ["\\alpha + \\beta", "\\int_0^1 x\\,dx"])

        # Shell chrome outside <main> and all Protected Zones inside <main> stayed untouched
        linted_blob = "".join(linted)
        protected_snippets = [
            "Shell prose title",
            ".prose { font-family: Vazirmatn; }",
            "Shell header prose must stay untouched",
            "data-note=\"attr prose\"",
            "https://example.com/prose",
            "Quoted prose stays verbatim.",
            "code prose()",
            "<text>svg prose</text>",
            ".scoped { content: 'prose'; }",
            "const msg = 'script prose';",
            "Ignored section prose.",
            "Comment-ignored prose.",
            "<!-- stray boilerplate -->",
            "Shell footer prose untouched",
            "console.log('study engine prose');",
        ]
        for snippet in protected_snippets:
            self.assertIn(snippet, normalized)
            self.assertNotIn(snippet, linted_blob)

        # Fragment without <main> is not scoped_to_main and still protects HTML zones
        fragment = (
            "<article><p>Fragment prose with <span class=\"tex\">x^2</span>.</p>"
            "<blockquote>Fragment quote prose.</blockquote></article>"
        )
        math_seen.clear()
        frag_norm, frag_report = process_text(fragment, doc_format="html", lang_mode="en", stages=stages)
        self.assertFalse(frag_report.scoped_to_main)
        self.assertIn("<p>Fragment PROSE with <span class=\"tex\">x^2</span>.</p>", frag_norm)
        self.assertIn("<blockquote>Fragment quote prose.</blockquote>", frag_norm)
        self.assertEqual(math_seen, ["x^2"])

    def test_latex_scanner_isolates_preamble_math_envs_verbatim_and_quotes(self) -> None:
        from clean_prose import PipelineStages, process_text

        tex_doc = (
            "\\documentclass{article}\n"
            "\\usepackage{amsmath}\n"
            "\\title{Preamble prose}\n"
            "\\begin{document}\n"
            "\\section{Intro prose}\n"
            "Body prose with $a + b$, \\(c + d\\), and \\verb|verb prose| plus \\url{https://example.com/prose}.\n"
            "See \\ref{eq:prose} and \\cite{prose2025}.\n"
            "% comment prose should stay untouched\n"
            "\\begin{equation}\n"
            "E = mc^2 \\label{eq:prose}\n"
            "\\end{equation}\n"
            "\\begin{align*}\n"
            "x &= 1 \\\\\n"
            "y &= 2\n"
            "\\end{align*}\n"
            "\\begin{verbatim}\n"
            "verbatim prose block\n"
            "\\end{verbatim}\n"
            "\\begin{quote}\n"
            "Quoted prose stays verbatim.\n"
            "\\end{quote}\n"
            "% style:ignore-start\n"
            "Ignored tex prose line.\n"
            "% style:ignore-end\n"
            "\\end{document}\n"
        )

        linted: list[str] = []
        math_seen: list[str] = []

        def upper_prose(text: str, *, region, doc_format):
            return text.replace("prose", "PROSE")

        def collect_math(text: str, *, region, doc_format):
            math_seen.append(text)
            return text

        def collect_lint(prose_regions, *, doc_format, lang_mode):
            linted.extend(r.text for r in prose_regions)
            return [], None

        stages = PipelineStages(
            structural_normalizer=upper_prose,
            math_normalizer=collect_math,
            prose_linter=collect_lint,
        )

        normalized, report = process_text(tex_doc, doc_format="tex", lang_mode="en", stages=stages)
        self.assertEqual("".join(r.text for r in report.regions), normalized)
        self.assertIn("\\section{Intro PROSE}", normalized)
        self.assertIn("Body PROSE with $a + b$", normalized)

        linted_blob = "".join(linted)
        for protected in [
            "\\title{Preamble prose}",
            "\\verb|verb prose|",
            "https://example.com/prose",
            "\\ref{eq:prose}",
            "\\cite{prose2025}",
            "% comment prose should stay untouched",
            "verbatim prose block",
            "Quoted prose stays verbatim.",
            "Ignored tex prose line.",
        ]:
            self.assertIn(protected, normalized)
            self.assertNotIn(protected, linted_blob)

        self.assertIn("$a + b$", math_seen)
        self.assertIn("\\(c + d\\)", math_seen)
        self.assertTrue(any("\\begin{equation}" in m and "E = mc^2" in m for m in math_seen))
        self.assertTrue(any("\\begin{align*}" in m and "x &= 1" in m for m in math_seen))
        self.assertNotIn("E = mc^2", linted_blob)

    def test_per_block_bilingual_script_detection_and_plain_text_protection(self) -> None:
        from clean_prose import PipelineStages, process_text

        bilingual_txt = (
            "English paragraph mentioning کتاب briefly stays English.\n"
            "\n"
            "تحلیل مولفه اصلی (Principal Component Analysis) برای کاهش بعد است.\n"
            "\n"
            "https://example.com/کد and $x = 1$\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "متن نادیده گرفته شده.\n"
            "<!-- style:ignore-end -->\n"
        )

        persian_received: list[str] = []

        def tag_persian(text: str, *, region, doc_format):
            persian_received.append(text)
            return text.replace("است", "AST")

        stages = PipelineStages(persian_normalizer=tag_persian)

        normalized, report = process_text(bilingual_txt, doc_format="txt", lang_mode="auto", stages=stages)
        self.assertEqual("".join(r.text for r in report.regions), normalized)
        self.assertEqual(report.detected_languages, ("en", "fa"))
        self.assertIn("کاهش بعد AST.", normalized)

        # English paragraph, URL, math, and ignored Persian block never entered persian_normalizer
        persian_blob = "".join(persian_received)
        self.assertIn("تحلیل مولفه اصلی", persian_blob)
        self.assertNotIn("English paragraph", persian_blob)
        self.assertNotIn("https://example.com", persian_blob)
        self.assertNotIn("$x = 1$", persian_blob)
        self.assertNotIn("متن نادیده گرفته شده", persian_blob)

        # Explicit --lang en skips persian_normalizer even on Persian blocks
        persian_received.clear()
        _, en_report = process_text(bilingual_txt, doc_format="txt", lang_mode="en", stages=stages)
        self.assertEqual(en_report.detected_languages, ("en",))
        self.assertEqual(persian_received, [])

        # Explicit --lang fa forces all blocks with letters through persian_normalizer
        persian_received.clear()
        _, fa_report = process_text(bilingual_txt, doc_format="txt", lang_mode="fa", stages=stages)
        self.assertEqual(fa_report.detected_languages, ("fa",))
        self.assertTrue(any("English paragraph" in chunk for chunk in persian_received))

    def test_cli_exit_codes_json_contract_and_fix_idempotency(self) -> None:
        import io
        from clean_prose import Diagnostic, GlossSummary, PipelineStages, main as cli_main

        def fix_surface(text: str, *, region, doc_format):
            return text.replace("foo", "bar")

        def warn_only(prose_regions, *, doc_format, lang_mode):
            diagnostics = [
                Diagnostic(
                    code="PROSE_TEST_ADVISORY",
                    line=1,
                    block=1,
                    lang="en",
                    message="Advisory prose warning.",
                    excerpt="bar",
                    guidance="Rewrite directly.",
                )
            ]
            gloss = GlossSummary(
                word_count=12,
                unique_gloss_count=1,
                density_per_1k_words=83.33,
                unique_terms=("Fourier Transform",),
                duplicate_terms=(),
                flags=(),
            )
            return diagnostics, gloss

        stages = PipelineStages(
            structural_normalizer=fix_surface,
            prose_linter=warn_only,
        )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.md"
            original = "Intro foo with `foo` and $foo$.\n"
            path.write_text(original, encoding="utf-8")

            # 1. --check on unfixed surface diffs exits 1 without mutating disk
            buf = io.StringIO()
            rc = cli_main(["--check", "--json", str(path)], stages=stages, stdout=buf)
            self.assertEqual(rc, 1)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            check_payload = json.loads(buf.getvalue())
            self.assertTrue(check_payload["changed"])
            self.assertEqual(check_payload["surface_diff_count"], 1)
            self.assertEqual(check_payload["warning_count"], 1)
            self.assertEqual(check_payload["warnings"][0]["code"], "PROSE_TEST_ADVISORY")
            self.assertEqual(check_payload["warnings"][0]["severity"], "advisory")
            self.assertEqual(check_payload["gloss_summary"]["unique_gloss_count"], 1)
            self.assertEqual(check_payload["exit_code"], 1)

            # 2. --fix writes surface updates, leaves Protected Zones & Math Spans intact, exits 0
            buf = io.StringIO()
            rc = cli_main(["--fix", "--json", str(path)], stages=stages, stdout=buf)
            self.assertEqual(rc, 0)
            fixed_disk = path.read_text(encoding="utf-8")
            self.assertEqual(fixed_disk, "Intro bar with `foo` and $foo$.\n")
            fix_payload = json.loads(buf.getvalue())
            self.assertTrue(fix_payload["changed"])
            self.assertEqual(fix_payload["exit_code"], 0)

            # 3. Second --fix is strictly idempotent (zero diff, unchanged bytes, exit 0)
            buf = io.StringIO()
            rc = cli_main(["--fix", "--json", str(path)], stages=stages, stdout=buf)
            self.assertEqual(rc, 0)
            self.assertEqual(path.read_text(encoding="utf-8"), fixed_disk)
            second_payload = json.loads(buf.getvalue())
            self.assertFalse(second_payload["changed"])
            self.assertEqual(second_payload["surface_diff_count"], 0)

            # 4. --check with only advisory warnings remaining exits 0
            buf = io.StringIO()
            rc = cli_main(["--check", "--json", str(path)], stages=stages, stdout=buf)
            self.assertEqual(rc, 0)
            advisory_payload = json.loads(buf.getvalue())
            self.assertFalse(advisory_payload["changed"])
            self.assertEqual(advisory_payload["warning_count"], 1)
            self.assertEqual(advisory_payload["exit_code"], 0)

            # 5. --check --strict promotes advisory warnings to exit 1
            buf = io.StringIO()
            rc = cli_main(["--check", "--strict", "--json", str(path)], stages=stages, stdout=buf)
            self.assertEqual(rc, 1)
            strict_payload = json.loads(buf.getvalue())
            self.assertEqual(strict_payload["exit_code"], 1)

            # 6. --fix --output writes to output path without modifying source
            src = Path(tmp) / "source.md"
            out = Path(tmp) / "out.md"
            src.write_text(original, encoding="utf-8")
            buf = io.StringIO()
            rc = cli_main(["--fix", "--output", str(out), str(src)], stages=stages, stdout=buf)
            self.assertEqual(rc, 0)
            self.assertEqual(src.read_text(encoding="utf-8"), original)
            self.assertEqual(out.read_text(encoding="utf-8"), "Intro bar with `foo` and $foo$.\n")

    def test_cli_subprocess_isolated_stdlib_stdin_html_main_and_error_handling(self) -> None:
        # Runs in Python isolated mode (-I) to prove zero third-party runtime dependencies
        html_doc = (
            "<!DOCTYPE html><html><head><style>body{}</style></head>"
            "<body><header>Chrome</header><main><p>سلام دنیا</p><p>Hello world</p></main></body></html>"
        )
        proc = subprocess.run(
            [sys.executable, "-I", str(CLI_SCRIPT), "--check", "--json", "--format", "html"],
            input=html_doc,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["format"], "html")
        self.assertTrue(payload["scoped_to_main"])
        self.assertEqual(payload["detected_languages"], ["en", "fa"])
        self.assertEqual(payload["exit_code"], 0)

        # Missing file exits 2
        missing = self._run_cli("--check", "/nonexistent/does-not-exist.md")
        self.assertEqual(missing.returncode, 2)

        # Mutually exclusive --fix and --check exits 2
        conflict = self._run_cli("--fix", "--check", stdin_text="hi")
        self.assertEqual(conflict.returncode, 2)

    def test_review_regressions_math_env_in_md_persian_slices_comments_and_human_gloss(self) -> None:
        import io
        from clean_prose import (
            Diagnostic,
            GlossSummary,
            PipelineStages,
            ZoneKind,
            main as cli_main,
            process_text,
        )

        # 1. Bare LaTeX math env in Markdown, multi-line comment, callout ignore, mid-line ignore, heading split
        md_doc = (
            "# English Heading\n"
            "پاراگراف فارسی با مقادیر $x$, $y$ هستند?\n"
            "\n"
            "\\begin{align*}\n"
            "a &= b + c\n"
            "\\end{align*}\n"
            "\n"
            "Keep mid-line ignored prose <!-- style:ignore -->\n"
            "\n"
            "> [!note] Callout\n"
            "> <!-- style:ignore-start -->\n"
            "> Ignored inside callout prose.\n"
            "> <!-- style:ignore-end -->\n"
            "> Active callout prose.\n"
            "\n"
            "<!--\n"
            "multi-line boilerplate prose\n"
            "-->\n"
        )

        persian_chunks: list[str] = []
        math_chunks: list[str] = []
        linted_chunks: list[str] = []

        def fix_persian(text: str, *, region, doc_format):
            persian_chunks.append(text)
            return text.replace(",", "،").replace("?", "؟")

        def collect_math(text: str, *, region, doc_format):
            math_chunks.append(text)
            return text

        def strip_boilerplate_comment(text: str, *, region, doc_format):
            if region.reason == "html_comment":
                return ""
            return text.replace("prose", "PROSE")

        def collect_lint(prose_regions, *, doc_format, lang_mode):
            linted_chunks.extend(r.text for r in prose_regions)
            return [], None

        stages = PipelineStages(
            persian_normalizer=fix_persian,
            math_normalizer=collect_math,
            structural_normalizer=strip_boilerplate_comment,
            prose_linter=collect_lint,
        )

        normalized, report = process_text(md_doc, doc_format="md", lang_mode="auto", stages=stages)
        self.assertEqual("".join(r.text for r in report.regions), normalized)

        # Heading stays English while next line is Persian; `, ` and `?` between/after math normalized!
        self.assertEqual(report.detected_languages, ("en", "fa"))
        self.assertIn("پاراگراف فارسی با مقادیر $x$، $y$ هستند؟\n", normalized)
        self.assertNotIn("English Heading", "".join(persian_chunks))

        # Bare \begin{align*}...\end{align*} in Markdown is a Math Span
        self.assertTrue(any("\\begin{align*}" in m for m in math_chunks))
        self.assertNotIn("a &= b + c", "".join(linted_chunks))

        # Mid-line ignore & callout multi-line ignore remain Protected Zones
        self.assertIn("Keep mid-line ignored prose <!-- style:ignore -->", normalized)
        self.assertIn("> Ignored inside callout prose.", normalized)
        self.assertIn("> Active callout PROSE.", normalized)
        self.assertNotIn("Ignored inside callout", "".join(linted_chunks))
        self.assertNotIn("Keep mid-line ignored", "".join(linted_chunks))

        # Multi-line non-ignore HTML comment stripped by structural stage & hidden from Prose Lint
        self.assertNotIn("multi-line boilerplate", normalized)
        self.assertNotIn("multi-line boilerplate", "".join(linted_chunks))
        self.assertTrue(all(r.kind is ZoneKind.PROTECTED for r in report.regions if r.reason == "ignore_block"))

        # 2. Digit-only Persian HTML cell classifies as `fa` in auto and explicit --lang fa modes
        html_digits = "<table><tr><td>۱۲۳۴٫۵٪</td></tr></table>"
        persian_chunks.clear()
        _, html_auto = process_text(html_digits, doc_format="html", lang_mode="auto", stages=stages)
        self.assertEqual(html_auto.detected_languages, ("fa",))
        self.assertIn("۱۲۳۴٫۵٪", "".join(persian_chunks))

        persian_chunks.clear()
        _, html_fa = process_text(html_digits, doc_format="html", lang_mode="fa", stages=stages)
        self.assertEqual(html_fa.detected_languages, ("fa",))
        self.assertIn("۱۲۳۴٫۵٪", "".join(persian_chunks))

        # 3. Human-readable CLI prints English-Term Coverage Summary when present
        def gloss_linter(prose_regions, *, doc_format, lang_mode):
            return (
                [Diagnostic("PROSE_WARN", 1, 1, "fa", "Sample warning", "x", "Fix manually")],
                GlossSummary(100, 2, 20.0, ("Entropy", "Kernel"), ("Kernel",), ("duplicate_gloss",)),
            )

        out = io.StringIO()
        rc = cli_main(
            ["--check", "--format", "txt"],
            stages=PipelineStages(prose_linter=gloss_linter),
            stdin=io.StringIO("متن نمونه\n"),
            stdout=out,
        )
        self.assertEqual(rc, 0)
        human_out = out.getvalue()
        self.assertIn("English-Term Coverage Summary: 2 unique gloss(es), 20.00/1k words", human_out)
        self.assertIn("duplicate glosses: Kernel", human_out)
        self.assertIn("flag: duplicate_gloss", human_out)


if __name__ == "__main__":
    unittest.main()

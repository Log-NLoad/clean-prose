"""Interface-anchored Seam 1 tests for Math Span LaTeX & structural hygiene (Ticket 03)."""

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


class LatexAndStructuralHygieneSeamTests(unittest.TestCase):
    """Seam 1 tests exercising Math Span LaTeX canonicalization and structural hygiene."""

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

    def test_markdown_math_delimiters_normalize_and_preserve_callout_prefixes(self) -> None:
        from clean_prose import process_text

        raw_md = (
            "Inline \\(a + b\\) and padded \\( c + d \\) with inline display \\[x = 1\\].\n"
            "\n"
            "\\[\n"
            "E = mc^2\n"
            "\\]\n"
            "\n"
            "> [!example]- Derivation\n"
            "> Inline inside callout \\( y = 2x \\).\n"
            "> \\[\n"
            "> z = x + y \\\\\n"
            "> w = 2z\n"
            "> \\]\n"
            "\n"
            "```latex\n"
            "\\(keep_in_code\\)\n"
            "\\[keep_block\\]\n"
            "```\n"
        )
        expected_md = (
            "Inline $a + b$ and padded $c + d$ with inline display $$x = 1$$.\n"
            "\n"
            "$$\n"
            "E = mc^2\n"
            "$$\n"
            "\n"
            "> [!example]- Derivation\n"
            "> Inline inside callout $y = 2x$.\n"
            "> $$\n"
            "> z = x + y \\\\\n"
            "> w = 2z\n"
            "> $$\n"
            "\n"
            "```latex\n"
            "\\(keep_in_code\\)\n"
            "\\[keep_block\\]\n"
            "```\n"
        )

        normalized, report = process_text(raw_md, doc_format="md", lang_mode="en")
        self.assertEqual(normalized, expected_md)
        self.assertTrue(report.changed)

        # Idempotent on second pass
        second, second_report = process_text(normalized, doc_format="md", lang_mode="en")
        self.assertEqual(second, expected_md)
        self.assertFalse(second_report.changed)

        # LaTeX (.tex) inputs keep \(...\) and \[...\] delimiters intact
        raw_tex = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "Inline \\(a + b\\) and display:\n"
            "\\[\n"
            "E = mc^2\n"
            "\\]\n"
            "\\end{document}\n"
        )
        tex_norm, tex_report = process_text(raw_tex, doc_format="tex", lang_mode="en")
        self.assertEqual(tex_norm, raw_tex)
        self.assertFalse(tex_report.changed)

    def test_conservative_math_span_micro_macros_and_immunity(self) -> None:
        from clean_prose import process_text

        raw_md = (
            "Inline ops: \\( f \\simeq 50\\text{ Hz} \\), "
            "$v = 9.8\\,\\text{m}/\\text{s}^2$, $m = 5\\text{ kg}$, $P = 12\\,\\textrm{kPa}$, "
            "$\\theta = \\tan^{-1}(y/x) + \\sin^{-1}x + \\cos^{-1}\\phi$, "
            "and keep $\\tan^2(x)$, $(\\tan x)^{-1}$, $P(\\text{A})$, $V_{\\mathrm{in}}$, "
            "$x_{\\mathrm{max}}$, $\\frac{1}{2}$, $\\dfrac{a}{b}$, $\\myfrac{1}{2}$, $\\SI{5}{Hz}$.\n"
            "\n"
            "Differentials and prose: "
            "$\\dfrac{\\text{d}y}{\\text{d}x} = \\int_0^1 x\\,dx + \\iint_D g\\,dx\\,d\\theta$, "
            "$\\textrm{d}t + \\mbox{d}u + {\\rm d}w$, "
            "and keep $a + dx$ and $\\frac{dy}{dx}$.\n"
            "\n"
            "Prose words in math: "
            "$x > 0 \\quad \\mathrm{for all}\\; x, \\quad \\mathrm{otherwise}, \\quad \\textrm{where } x \\in \\mathbb{R}, \\quad \\mbox{if } y = 0$.\n"
            "\n"
            "\\[\n"
            "\\begin{align*}\n"
            "a &\\simeq \\tan^{-1}(1) \\\\\n"
            "b &= 10\\text{ m/s}\n"
            "\\end{align*}\n"
            "\\]\n"
            "\n"
            "\\begin{align*}\n"
            "p &\\simeq q\n"
            "\\end{align*}\n"
            "\n"
            "> [!example] Aligned in callout\n"
            "> \\begin{align*}\n"
            "> u &\\simeq \\sin^{-1}(t) \\\\\n"
            "> v &= 3\\text{ V}\n"
            "> \\end{align*}\n"
            "\n"
            "در متن فارسی معادله $x \\simeq \\mathrm{اگر}\\; \\text{كتاب ها و جلسه ی اول?}$ بدون تغییر فارسی می ماند.\n"
        )
        expected_md = (
            "Inline ops: $f \\approx 50\\,\\mathrm{Hz}$, "
            "$v = 9.8\\,\\mathrm{m}/\\mathrm{s}^2$, $m = 5\\,\\mathrm{kg}$, $P = 12\\,\\mathrm{kPa}$, "
            "$\\theta = \\arctan(y/x) + \\arcsin x + \\arccos\\phi$, "
            "and keep $\\tan^2(x)$, $(\\tan x)^{-1}$, $P(\\text{A})$, $V_{\\mathrm{in}}$, "
            "$x_{\\mathrm{max}}$, $\\frac{1}{2}$, $\\dfrac{a}{b}$, $\\myfrac{1}{2}$, $\\SI{5}{Hz}$.\n"
            "\n"
            "Differentials and prose: "
            "$\\dfrac{\\mathrm{d}y}{\\mathrm{d}x} = \\int_0^1 x\\,\\mathrm{d}x + \\iint_D g\\,\\mathrm{d}x\\,\\mathrm{d}\\theta$, "
            "$\\mathrm{d}t + \\mathrm{d}u + \\mathrm{d}w$, "
            "and keep $a + dx$ and $\\frac{dy}{dx}$.\n"
            "\n"
            "Prose words in math: "
            "$x > 0 \\quad \\text{for all}\\; x, \\quad \\text{otherwise}, \\quad \\text{where } x \\in \\mathbb{R}, \\quad \\text{if } y = 0$.\n"
            "\n"
            "$$\n"
            "\\begin{aligned}\n"
            "a &\\approx \\arctan(1) \\\\\n"
            "b &= 10\\,\\mathrm{m/s}\n"
            "\\end{aligned}\n"
            "$$\n"
            "\n"
            "$$\n"
            "\\begin{aligned}\n"
            "p &\\approx q\n"
            "\\end{aligned}\n"
            "$$\n"
            "\n"
            "> [!example] Aligned in callout\n"
            "> $$\n"
            "> \\begin{aligned}\n"
            "> u &\\approx \\arcsin(t) \\\\\n"
            "> v &= 3\\,\\mathrm{V}\n"
            "> \\end{aligned}\n"
            "> $$\n"
            "\n"
            "در متن فارسی معادله $x \\approx \\text{اگر}\\; \\text{كتاب ها و جلسه ی اول?}$ بدون تغییر فارسی می\u200cماند.\n"
        )

        normalized, report = process_text(raw_md, doc_format="md", lang_mode="auto")
        self.assertEqual(normalized, expected_md)
        self.assertTrue(report.changed)

        # Idempotent on second pass
        second, second_report = process_text(normalized, doc_format="md", lang_mode="auto")
        self.assertEqual(second, expected_md)
        self.assertFalse(second_report.changed)

        # HTML .tex-block converts align* -> aligned and micro-macros cleanly
        html_raw = (
            "<main><div class=\"tex-block\">\\begin{align*}"
            "f &\\simeq 10\\text{ kHz} \\\\ \\theta &= \\cos^{-1}(0)"
            "\\end{align*}</div></main>"
        )
        html_expected = (
            "<main><div class=\"tex-block\">\\begin{aligned}"
            "f &\\approx 10\\,\\mathrm{kHz} \\\\ \\theta &= \\arccos(0)"
            "\\end{aligned}</div></main>"
        )
        html_norm, _ = process_text(html_raw, doc_format="html", lang_mode="en")
        self.assertEqual(html_norm, html_expected)

        # LaTeX (.tex) keeps bare align* and numbered align intact while normalizing inner micro-macros
        tex_raw = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "\\begin{align*}\n"
            "x &\\simeq \\tan^{-1}(1)\n"
            "\\end{align*}\n"
            "\\begin{align}\n"
            "y &= \\sin^{-1}(0)\n"
            "\\end{align}\n"
            "\\end{document}\n"
        )
        tex_expected = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "\\begin{align*}\n"
            "x &\\approx \\arctan(1)\n"
            "\\end{align*}\n"
            "\\begin{align}\n"
            "y &= \\arcsin(0)\n"
            "\\end{align}\n"
            "\\end{document}\n"
        )
        tex_norm, _ = process_text(tex_raw, doc_format="tex", lang_mode="en")
        self.assertEqual(tex_norm, tex_expected)

    def test_strips_standalone_decorative_horizontal_rules_keeping_frontmatter_tables_and_setext(
        self,
    ) -> None:
        from clean_prose import process_text

        raw_md = (
            "---\n"
            "title: Signal Notes\n"
            "tags: [dsp]\n"
            "---\n"
            "\n"
            "First paragraph.\n"
            "\n"
            "---\n"
            "\n"
            "Second paragraph.\n"
            "\n"
            "- - -\n"
            "\n"
            "| Signal | Unit |\n"
            "| --- | :--- |\n"
            "| Frequency | Hz |\n"
            "\n"
            "Col A | Col B\n"
            "--- | ---\n"
            "1 | 2\n"
            "\n"
            "Setext Subheading\n"
            "---\n"
            "\n"
            "```markdown\n"
            "---\n"
            "```\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "---\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "Final paragraph.\n"
            "\n"
            "---\n"
        )
        expected_md = (
            "---\n"
            "title: Signal Notes\n"
            "tags: [dsp]\n"
            "---\n"
            "\n"
            "First paragraph.\n"
            "\n"
            "Second paragraph.\n"
            "\n"
            "| Signal | Unit |\n"
            "| --- | :--- |\n"
            "| Frequency | Hz |\n"
            "\n"
            "Col A | Col B\n"
            "--- | ---\n"
            "1 | 2\n"
            "\n"
            "Setext Subheading\n"
            "---\n"
            "\n"
            "```markdown\n"
            "---\n"
            "```\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "---\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "Final paragraph.\n"
        )

        normalized, report = process_text(raw_md, doc_format="md", lang_mode="en")
        self.assertEqual(normalized, expected_md)
        self.assertTrue(report.changed)

        second, second_report = process_text(normalized, doc_format="md", lang_mode="en")
        self.assertEqual(second, expected_md)
        self.assertFalse(second_report.changed)

    def test_normalizes_markdown_list_markers_and_heading_spacing_and_hierarchy(self) -> None:
        from clean_prose import process_text

        raw_md = (
            "#   Main Title  #\n"
            "Intro paragraph with #tag-not-heading and *italic* and **bold**.\n"
            "* First bullet\n"
            "  +   Nested bullet\n"
            "    * Deep bullet\n"
            "* $x = 1$ math bullet\n"
            "+ `code_item` code bullet\n"
            "* [x] Checked item\n"
            "-   Over-spaced bullet\n"
            "1. Numbered item\n"
            "   ###   Section A   ###  \n"
            "Body under A.\n"
            "\n"
            "\n"
            "\n"
            "##### Deep Detail of $x^2$  #####\n"
            "```python\n"
            "# not a heading\n"
            "* not a bullet\n"
            "```\n"
            "### Section B: C# Notes\n"
            "> [!note] Callout\n"
            "> * Callout bullet\n"
            ">   + Nested callout bullet\n"
            "\n"
            "> * Plain quote bullet stays verbatim\n"
            "> #### Plain quote heading stays verbatim\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "##### Ignored heading\n"
            "* Ignored bullet\n"
            "<!-- style:ignore-end -->\n"
        )
        expected_md = (
            "# Main Title\n"
            "\n"
            "Intro paragraph with #tag-not-heading and *italic* and **bold**.\n"
            "- First bullet\n"
            "  - Nested bullet\n"
            "    - Deep bullet\n"
            "- $x = 1$ math bullet\n"
            "- `code_item` code bullet\n"
            "- [x] Checked item\n"
            "- Over-spaced bullet\n"
            "1. Numbered item\n"
            "\n"
            "## Section A\n"
            "\n"
            "Body under A.\n"
            "\n"
            "### Deep Detail of $x^2$\n"
            "\n"
            "```python\n"
            "# not a heading\n"
            "* not a bullet\n"
            "```\n"
            "\n"
            "## Section B: C# Notes\n"
            "\n"
            "> [!note] Callout\n"
            "> - Callout bullet\n"
            ">   - Nested callout bullet\n"
            "\n"
            "> * Plain quote bullet stays verbatim\n"
            "> #### Plain quote heading stays verbatim\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "##### Ignored heading\n"
            "* Ignored bullet\n"
            "<!-- style:ignore-end -->\n"
        )

        normalized, report = process_text(raw_md, doc_format="md", lang_mode="en")
        self.assertEqual(normalized, expected_md)
        self.assertTrue(report.changed)

        # Idempotent on second pass
        second, second_report = process_text(normalized, doc_format="md", lang_mode="en")
        self.assertEqual(second, expected_md)
        self.assertFalse(second_report.changed)

        # Document intentionally starting at H2 keeps H2 root and closes skipped jumps
        h2_root_raw = "## Overview\n\n#### Details\n\n#### More Details\n\n## Next\n"
        h2_root_expected = "## Overview\n\n### Details\n\n### More Details\n\n## Next\n"
        h2_norm, h2_report = process_text(h2_root_raw, doc_format="md", lang_mode="en")
        self.assertEqual(h2_norm, h2_root_expected)
        self.assertTrue(h2_report.changed)
        self.assertFalse(process_text(h2_norm, doc_format="md", lang_mode="en")[1].changed)

    def test_strips_boilerplate_html_and_css_comments_outside_protected_zones(self) -> None:
        from clean_prose import process_text

        raw_md = (
            "Intro paragraph.\n"
            "\n"
            "<!-- boilerplate section divider -->\n"
            "\n"
            "Keep inline <!-- draft note --> text and paths src/*/foo and lib/*/bar.\n"
            "\n"
            "/* boilerplate CSS block\n"
            "   generated by model */\n"
            "\n"
            "<!--\n"
            "multi-line boilerplate html comment\n"
            "-->\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "<!-- keep inside ignore -->\n"
            "/* keep css inside ignore */\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "<!-- style:ignore-next-line -->\n"
            "Keep /* next line css */ verbatim.\n"
            "\n"
            "Keep mid-line ignored <!-- style:ignore -->\n"
            "\n"
            "```css\n"
            "/* keep in code fence */\n"
            "<!-- keep html in code fence -->\n"
            "```\n"
            "\n"
            "Inline code `<!-- keep -->` and `/* keep */`.\n"
            "\n"
            "> Quoted <!-- keep in blockquote --> and /* keep */.\n"
        )
        expected_md = (
            "Intro paragraph.\n"
            "\n"
            "Keep inline text and paths src/*/foo and lib/*/bar.\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "<!-- keep inside ignore -->\n"
            "/* keep css inside ignore */\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "<!-- style:ignore-next-line -->\n"
            "Keep /* next line css */ verbatim.\n"
            "\n"
            "Keep mid-line ignored <!-- style:ignore -->\n"
            "\n"
            "```css\n"
            "/* keep in code fence */\n"
            "<!-- keep html in code fence -->\n"
            "```\n"
            "\n"
            "Inline code `<!-- keep -->` and `/* keep */`.\n"
            "\n"
            "> Quoted <!-- keep in blockquote --> and /* keep */.\n"
        )

        md_norm, md_report = process_text(raw_md, doc_format="md", lang_mode="en")
        self.assertEqual(md_norm, expected_md)
        self.assertTrue(md_report.changed)
        self.assertFalse(process_text(md_norm, doc_format="md", lang_mode="en")[1].changed)

        raw_html = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            "  <!-- keep shell head comment -->\n"
            "  <style>/* keep shell css comment */</style>\n"
            "</head>\n"
            "<body>\n"
            "  <main>\n"
            "    <!-- boilerplate card header -->\n"
            "    <p>Clean <!-- stray inline --> paragraph.</p>\n"
            "    /* stray css comment inside main */\n"
            "    <style>/* keep scoped style comment */</style>\n"
            "    <script>/* keep script comment */</script>\n"
            "    <blockquote><!-- keep quoted comment --></blockquote>\n"
            "    <section data-style-ignore><!-- keep data-ignore --></section>\n"
            "    <!-- style:ignore-start -->\n"
            "    <!-- keep inside ignore -->\n"
            "    <!-- style:ignore-end -->\n"
            "  </main>\n"
            "  <footer><!-- keep shell footer comment --></footer>\n"
            "</body>\n"
            "</html>\n"
        )
        expected_html = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            "  <!-- keep shell head comment -->\n"
            "  <style>/* keep shell css comment */</style>\n"
            "</head>\n"
            "<body>\n"
            "  <main>\n"
            "    <p>Clean paragraph.</p>\n"
            "    <style>/* keep scoped style comment */</style>\n"
            "    <script>/* keep script comment */</script>\n"
            "    <blockquote><!-- keep quoted comment --></blockquote>\n"
            "    <section data-style-ignore><!-- keep data-ignore --></section>\n"
            "    <!-- style:ignore-start -->\n"
            "    <!-- keep inside ignore -->\n"
            "    <!-- style:ignore-end -->\n"
            "  </main>\n"
            "  <footer><!-- keep shell footer comment --></footer>\n"
            "</body>\n"
            "</html>\n"
        )

        html_norm, html_report = process_text(raw_html, doc_format="html", lang_mode="en")
        self.assertEqual(html_norm, expected_html)
        self.assertTrue(html_report.changed)
        self.assertTrue(html_report.scoped_to_main)
        self.assertFalse(process_text(html_norm, doc_format="html", lang_mode="en")[1].changed)

    def test_cli_end_to_end_markdown_html_latex_immunity_and_strict_fix_idempotency(self) -> None:
        raw_md = (
            "---\n"
            "title: Course Notes\n"
            "---\n"
            "\n"
            "#   Signal Analysis   #\n"
            "<!-- boilerplate intro comment -->\n"
            "* First item with \\( f \\simeq 60\\text{ Hz} \\)\n"
            "  + Nested item with \\(\\theta = \\tan^{-1}(y/x)\\)\n"
            "\n"
            "---\n"
            "\n"
            "###   Integral Form\n"
            "در این بخش معادله $y \\simeq \\int_0^1 x\\,dx + \\mathrm{اگر}\\; \\text{كتاب ها و جلسه ی اول?}$ بررسی می شود?\n"
            "\n"
            "| Var | Unit |\n"
            "| --- | --- |\n"
            "| Speed | m/s |\n"
            "\n"
            "> [!example]- Callout Derivation\n"
            "> \\[\n"
            "> \\begin{align*}\n"
            "> v &\\simeq 9.8\\text{ m/s}^2 \\\\\n"
            "> \\phi &= \\sin^{-1}(u) \\quad \\mathrm{for all}\\; u\n"
            "> \\end{align*}\n"
            "> \\]\n"
            "\n"
            "/* stray css comment */\n"
            "<!-- style:ignore-start -->\n"
            "##### Keep Ignored Heading\n"
            "---\n"
            "* Keep \\(a \\simeq b\\)\n"
            "<!-- style:ignore-end -->\n"
        )
        expected_md = (
            "---\n"
            "title: Course Notes\n"
            "---\n"
            "\n"
            "# Signal Analysis\n"
            "\n"
            "- First item with $f \\approx 60\\,\\mathrm{Hz}$\n"
            "  - Nested item with $\\theta = \\arctan(y/x)$\n"
            "\n"
            "## Integral Form\n"
            "\n"
            "در این بخش معادله $y \\approx \\int_0^1 x\\,\\mathrm{d}x + \\text{اگر}\\; \\text{كتاب ها و جلسه ی اول?}$ بررسی می\u200cشود؟\n"
            "\n"
            "| Var | Unit |\n"
            "| --- | --- |\n"
            "| Speed | m/s |\n"
            "\n"
            "> [!example]- Callout Derivation\n"
            "> $$\n"
            "> \\begin{aligned}\n"
            "> v &\\approx 9.8\\,\\mathrm{m/s}^2 \\\\\n"
            "> \\phi &= \\arcsin(u) \\quad \\text{for all}\\; u\n"
            "> \\end{aligned}\n"
            "> $$\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "##### Keep Ignored Heading\n"
            "---\n"
            "* Keep \\(a \\simeq b\\)\n"
            "<!-- style:ignore-end -->\n"
        )

        raw_html = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head><style>/* keep head css */</style></head>\n"
            "<body>\n"
            "  <!-- keep shell comment -->\n"
            "  <main>\n"
            "    <!-- boilerplate main comment -->\n"
            "    <p>Value <span class=\"tex\">\\dfrac{\\text{d}y}{\\text{d}x} \\simeq 5\\text{ kPa}</span></p>\n"
            "    <div class=\"tex-block\">\\begin{align*}a &\\simeq \\cos^{-1}(x)\\end{align*}</div>\n"
            "    /* stray css inside main */\n"
            "    <!-- style:ignore-next-line -->\n"
            "    <p><span class=\"tex\">a \\simeq b</span></p>\n"
            "  </main>\n"
            "</body>\n"
            "</html>\n"
        )
        expected_html = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head><style>/* keep head css */</style></head>\n"
            "<body>\n"
            "  <!-- keep shell comment -->\n"
            "  <main>\n"
            "    <p>Value <span class=\"tex\">\\dfrac{\\mathrm{d}y}{\\mathrm{d}x} \\approx 5\\,\\mathrm{kPa}</span></p>\n"
            "    <div class=\"tex-block\">\\begin{aligned}a &\\approx \\arccos(x)\\end{aligned}</div>\n"
            "    <!-- style:ignore-next-line -->\n"
            "    <p><span class=\"tex\">a \\simeq b</span></p>\n"
            "  </main>\n"
            "</body>\n"
            "</html>\n"
        )

        raw_tex = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "Inline \\(x \\simeq \\tan^{-1}(y)\\) with \\(5\\text{ kg}\\) and $\\frac{1}{2}$.\n"
            "\\[\n"
            "\\begin{align*}\n"
            "a &\\simeq \\int_0^1 t\\,dt\n"
            "\\end{align*}\n"
            "\\]\n"
            "% style:ignore-start\n"
            "\\(keep \\simeq untouched\\)\n"
            "% style:ignore-end\n"
            "\\end{document}\n"
        )
        expected_tex = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "Inline \\(x \\approx \\arctan(y)\\) with \\(5\\,\\mathrm{kg}\\) and $\\frac{1}{2}$.\n"
            "\\[\n"
            "\\begin{aligned}\n"
            "a &\\approx \\int_0^1 t\\,\\mathrm{d}t\n"
            "\\end{aligned}\n"
            "\\]\n"
            "% style:ignore-start\n"
            "\\(keep \\simeq untouched\\)\n"
            "% style:ignore-end\n"
            "\\end{document}\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cases = [
                ("notes.md", raw_md, expected_md, "md"),
                ("study.html", raw_html, expected_html, "html"),
                ("paper.tex", raw_tex, expected_tex, "tex"),
            ]
            for name, raw, expected, fmt in cases:
                path = base / name
                path.write_text(raw, encoding="utf-8")

                # 1. --check --json exits 1 on unfixed diffs without modifying disk
                check_1 = self._run_cli("--check", "--json", str(path))
                self.assertEqual(check_1.returncode, 1, msg=f"{name}: {check_1.stderr}")
                p1 = json.loads(check_1.stdout)
                self.assertEqual(p1["format"], fmt)
                self.assertTrue(p1["changed"])
                self.assertGreater(p1["surface_diff_count"], 0)
                self.assertEqual(path.read_text(encoding="utf-8"), raw)

                # 2. --fix --json normalizes deterministically and exits 0
                fix_1 = self._run_cli("--fix", "--json", str(path))
                self.assertEqual(fix_1.returncode, 0, msg=f"{name}: {fix_1.stderr}")
                self.assertEqual(path.read_text(encoding="utf-8"), expected)

                # 3. Second --fix --json is strictly idempotent (zero diffs, exit 0)
                fix_2 = self._run_cli("--fix", "--json", str(path))
                self.assertEqual(fix_2.returncode, 0, msg=f"{name}: {fix_2.stderr}")
                p2 = json.loads(fix_2.stdout)
                self.assertFalse(p2["changed"])
                self.assertEqual(p2["surface_diff_count"], 0)
                self.assertEqual(path.read_text(encoding="utf-8"), expected)

                # 4. Subsequent --check --json exits 0
                check_2 = self._run_cli("--check", "--json", str(path))
                self.assertEqual(check_2.returncode, 0, msg=f"{name}: {check_2.stderr}")
                self.assertFalse(json.loads(check_2.stdout)["changed"])

    def test_review_regressions_unicode_units_eol_comments_setext_operatorname_and_callout_hr(
        self,
    ) -> None:
        from clean_prose import process_text

        # 1. Unicode units stay \mathrm and are strictly idempotent (no oscillation!)
        unicode_units = (
            "Units $10\\,\\mathrm{N·m}$, $25\\,\\mathrm{°C}$, $5\\,\\mathrm{µm}$, and $100\\,\\mathrm{Ω}$.\n"
        )
        u1, r1 = process_text(unicode_units, doc_format="md", lang_mode="en")
        self.assertEqual(u1, unicode_units)
        self.assertFalse(r1.changed)

        # 2. Conservative unit/operator context: never rewrite labels, variables, or \operatorname
        conservative_math = (
            "Keep $\\text{Case } \\text{A}$, $\\quad \\text{B}$, $x \\text{ A}$, "
            "$\\operatorname{deg}(p)$, $\\operatorname{rad}(I)$, and $\\int x \\operatorname{d}x$.\n"
        )
        c1, rc1 = process_text(conservative_math, doc_format="md", lang_mode="en")
        self.assertEqual(c1, conservative_math)
        self.assertFalse(rc1.changed)

        # 3. Inline EOL HTML comments after inline math/code/HTML tags preserve newlines
        eol_md = (
            "Val $x$ <!-- c -->\n"
            "## Next\n"
            "\n"
            "Run `foo` <!-- c -->\n"
            "Following line.\n"
        )
        eol_md_expected = (
            "Val $x$\n"
            "\n"
            "## Next\n"
            "\n"
            "Run `foo`\n"
            "Following line.\n"
        )
        e1, _ = process_text(eol_md, doc_format="md", lang_mode="en")
        self.assertEqual(e1, eol_md_expected)
        self.assertFalse(process_text(e1, doc_format="md", lang_mode="en")[1].changed)

        eol_html = "<p><em>w</em> <!-- c -->\nNext</p>"
        self.assertEqual(
            process_text(eol_html, doc_format="html", lang_mode="en")[0],
            "<p><em>w</em>\nNext</p>",
        )

        # 4. Setext H2 underline after inline math/code stays intact; standalone HR after blank line strips
        setext_md = (
            "Heading with $x^2$\n"
            "---\n"
            "\n"
            "Heading with `code`\n"
            "---\n"
            "\n"
            "Paragraph with $x^2$\n"
            "\n"
            "---\n"
            "\n"
            "After rule.\n"
        )
        setext_expected = (
            "Heading with $x^2$\n"
            "---\n"
            "\n"
            "Heading with `code`\n"
            "---\n"
            "\n"
            "Paragraph with $x^2$\n"
            "\n"
            "After rule.\n"
        )
        s1, _ = process_text(setext_md, doc_format="md", lang_mode="en")
        self.assertEqual(s1, setext_expected)
        self.assertFalse(process_text(s1, doc_format="md", lang_mode="en")[1].changed)

        # 5. Quoted globs are never stripped as CSS comments
        glob_md = 'Match "/*.js" and "*/foo" and "/* not a comment */".\n'
        g1, rg1 = process_text(glob_md, doc_format="md", lang_mode="en")
        self.assertEqual(g1, glob_md)
        self.assertFalse(rg1.changed)

        # 6. Standalone `> ---` inside Obsidian callout is stripped while callout Setext stays intact
        callout_hr_md = (
            "> [!note] Title\n"
            "> First part.\n"
            ">\n"
            "> ---\n"
            "> Second part.\n"
            ">\n"
            "> Callout Setext\n"
            "> ---\n"
        )
        callout_hr_expected = (
            "> [!note] Title\n"
            "> First part.\n"
            ">\n"
            "> Second part.\n"
            ">\n"
            "> Callout Setext\n"
            "> ---\n"
        )
        ch1, rch1 = process_text(callout_hr_md, doc_format="md", lang_mode="en")
        self.assertEqual(ch1, callout_hr_expected)
        self.assertTrue(rch1.changed)
        self.assertFalse(process_text(ch1, doc_format="md", lang_mode="en")[1].changed)


if __name__ == "__main__":
    unittest.main()

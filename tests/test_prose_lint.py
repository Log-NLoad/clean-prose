"""Interface-anchored Seam 1 tests for advisory Prose Lint & Persian gloss coverage (Ticket 04)."""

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


class ProseLintAndGlossCoverageSeamTests(unittest.TestCase):
    """Seam 1 tests exercising advisory Prose Lint and gloss coverage via CLI & process_text."""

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

    def test_flags_english_lexical_cliches_and_meta_signposting_bursts_without_mutating_prose(
        self,
    ) -> None:
        from clean_prose import process_text

        doc = (
            "In this chapter we delve into the intricate tapestry of signal processing.\n"
            "This result underscores a pivotal shift in the realm of adaptive filters.\n"
            "\n"
            "Additionally, it is worth noting that the filter converges quickly. "
            "Notably, this ultimately stabilizes the loop. In summary, the gain remains bounded.\n"
            "\n"
            "Additionally, the boundary condition holds for all positive frequencies.\n"
        )

        normalized, report = process_text(doc, doc_format="txt", lang_mode="en")
        # Strictly non-destructive
        self.assertEqual(normalized, doc)
        self.assertFalse(report.changed)
        self.assertIsNone(report.gloss_summary)

        cliche_diags = [w for w in report.warnings if w.code == "PROSE_EN_CLICHE"]
        cliche_excerpts = " | ".join(w.excerpt.lower() for w in cliche_diags)
        for expected_word in ("delve", "intricate", "tapestry", "underscores", "pivotal", "realm"):
            self.assertIn(expected_word, cliche_excerpts)
        for diag in cliche_diags:
            self.assertEqual(diag.severity, "advisory")
            self.assertEqual(diag.lang, "en")
            self.assertIn(diag.line, (1, 2))
            self.assertEqual(diag.block, 1)
            self.assertTrue(diag.guidance.strip())

        signpost_diags = [w for w in report.warnings if w.code == "PROSE_EN_META_SIGNPOST"]
        self.assertEqual(len(signpost_diags), 1)
        self.assertEqual(signpost_diags[0].line, 4)
        self.assertEqual(signpost_diags[0].block, 2)
        self.assertEqual(signpost_diags[0].lang, "en")
        self.assertIn("additionally", signpost_diags[0].excerpt.lower())
        self.assertTrue(signpost_diags[0].guidance.strip())

        # Single benign transition in block 3 must NOT trigger a burst warning
        self.assertFalse(any(w.line == 6 for w in signpost_diags))

    def test_flags_contrast_framing_crutches_and_em_dash_overuse(self) -> None:
        from clean_prose import process_text

        crutch_doc = (
            "Regularization is not just a penalty, it's a prior on model weights.\n"
            "The transform is not only invertible, but preserves inner products.\n"
            "Use spectral analysis rather than guessing parameters, and pick convex solvers rather than ad-hoc heuristics.\n"
            "The estimator reduces variance, not bias.\n"
            "However, not all filters are minimum-phase.\n"
        )
        normalized, report = process_text(crutch_doc, doc_format="txt", lang_mode="en")
        self.assertEqual(normalized, crutch_doc)
        self.assertFalse(report.changed)

        contrast_diags = [w for w in report.warnings if w.code == "PROSE_EN_CONTRAST_CRUTCH"]
        self.assertEqual([w.line for w in contrast_diags], [1, 2])
        self.assertIn("not just", contrast_diags[0].excerpt.lower())
        self.assertIn("not only", contrast_diags[1].excerpt.lower())

        rather_diags = [w for w in report.warnings if w.code == "PROSE_EN_RATHER_THAN"]
        self.assertEqual(len(rather_diags), 1)
        self.assertEqual(rather_diags[0].line, 3)

        postposed_diags = [w for w in report.warnings if w.code == "PROSE_EN_POSTPOSED_NOT"]
        self.assertEqual([w.line for w in postposed_diags], [4])
        self.assertIn("variance, not bias", postposed_diags[0].excerpt.lower())

        # Single benign "rather than" and 1-2 em-dashes do NOT trigger density warnings
        clean_doc = (
            "Use QR factorization rather than normal equations for ill-conditioned matrices.\n"
            "The condition number — defined as the singular value ratio — bounds sensitivity.\n"
        )
        _, clean_report = process_text(clean_doc, doc_format="txt", lang_mode="en")
        self.assertEqual(clean_report.warnings, ())

        # High-density em-dashes trigger PROSE_EM_DASH_OVERUSE in prose
        emdash_doc = (
            "The signal — sampled at 1 kHz — passes through a low-pass filter — "
            "yielding a smooth response — before quantization.\n"
        )
        _, emdash_report = process_text(emdash_doc, doc_format="txt", lang_mode="en")
        em_diags = [w for w in emdash_report.warnings if w.code == "PROSE_EM_DASH_OVERUSE"]
        self.assertEqual(len(em_diags), 1)
        self.assertEqual(em_diags[0].line, 1)
        self.assertIn("4", em_diags[0].message)
        self.assertTrue(em_diags[0].guidance.strip())

    def test_flags_persian_agentive_passive_calques_and_emphasis_density_across_formats(
        self,
    ) -> None:
        from clean_prose import process_text

        # 1. Persian agentive-passive calques (`توسط ... شدن`) vs. clean active/non-calque Persian
        fa_doc = (
            "این الگوریتم توسط پژوهشگران دانشگاه طراحی شد.\n"
            "داده‌های ورودی توسط شبکه عصبی پردازش می‌شوند و خطا کاهش می‌یابد.\n"
            "سیگنال توسط فیلتر پایین‌گذر هموار شده است.\n"
            "توسط این ابزار می‌توان خطا را اندازه گرفت.\n"
            "این معادله در سال 1965 حل شد و رشد خوبی داشت.\n"
        )
        fa_norm, fa_report = process_text(fa_doc, doc_format="txt", lang_mode="fa")
        self.assertEqual(fa_norm, fa_doc)
        calque_diags = [w for w in fa_report.warnings if w.code == "PROSE_FA_AGENTIVE_PASSIVE"]
        self.assertEqual([w.line for w in calque_diags], [1, 2, 3])
        for diag in calque_diags:
            self.assertEqual(diag.lang, "fa")
            self.assertIn("توسط", diag.excerpt)
            self.assertTrue(diag.guidance.strip())

        # 2. Markdown bold-lead-in bullet ratio & italic density (including snake_case non-italics)
        md_doc = (
            "Normal prose with snake_case_name and *one* italic, *two* italic, "
            "*three* italic, *four* italic, and _five_ italic markers.\n"
            "\n"
            "- **Latency:** Time from request to response.\n"
            "- **Throughput:** Requests handled per second.\n"
            "- **Jitter:** Variance in packet arrival time.\n"
            "- Plain bullet without bold lead-in.\n"
        )
        md_norm, md_report = process_text(md_doc, doc_format="md", lang_mode="en")
        self.assertEqual(md_norm, md_doc)
        bold_diags = [w for w in md_report.warnings if w.code == "PROSE_BOLD_LEADIN_RATIO"]
        self.assertEqual(len(bold_diags), 1)
        self.assertEqual(bold_diags[0].line, 3)
        self.assertIn("3/4", bold_diags[0].message)

        italic_diags = [w for w in md_report.warnings if w.code == "PROSE_ITALIC_DENSITY"]
        self.assertEqual(len(italic_diags), 1)
        self.assertEqual(italic_diags[0].line, 1)

        # Clean Markdown list (only 1/4 bold lead-in) and 1 italic title stays silent
        md_clean = (
            "See *Signal Processing* for definitions of snake_case_var.\n"
            "\n"
            "- **Note:** Only one bold bullet.\n"
            "- Second plain bullet.\n"
            "- Third plain bullet.\n"
            "- Fourth plain bullet.\n"
        )
        _, md_clean_report = process_text(md_clean, doc_format="md", lang_mode="en")
        self.assertEqual(md_clean_report.warnings, ())

        # 3. HTML bold-lead-in <li><strong>...</strong> and <em> italic density
        html_doc = (
            "<main>\n"
            "<p>Use <em>fast</em>, <em>stable</em>, <em>local</em>, and <em>linear</em> steps.</p>\n"
            "<ul>\n"
            "  <li><strong>Gain:</strong> Output amplitude ratio.</li>\n"
            "  <li><strong>Phase:</strong> Angular shift across frequency.</li>\n"
            "  <li><strong>Bandwidth:</strong> Passband width.</li>\n"
            "</ul>\n"
            "</main>\n"
        )
        _, html_report = process_text(html_doc, doc_format="html", lang_mode="en")
        html_codes = {w.code for w in html_report.warnings}
        self.assertIn("PROSE_BOLD_LEADIN_RATIO", html_codes)
        self.assertIn("PROSE_ITALIC_DENSITY", html_codes)

        # 4. LaTeX \item \textbf{...} and \emph{...} / \textit{...} emphasis density
        tex_doc = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "We need \\emph{fast}, \\emph{stable}, \\textit{local}, and \\textit{exact} bounds.\n"
            "\\begin{itemize}\n"
            "  \\item \\textbf{Gain:} Output ratio.\n"
            "  \\item \\textbf{Phase:} Angular delay.\n"
            "  \\item \\textbf{Cutoff:} Half-power frequency.\n"
            "\\end{itemize}\n"
            "\\end{document}\n"
        )
        _, tex_report = process_text(tex_doc, doc_format="tex", lang_mode="en")
        tex_codes = {w.code for w in tex_report.warnings}
        self.assertIn("PROSE_BOLD_LEADIN_RATIO", tex_codes)
        self.assertIn("PROSE_ITALIC_DENSITY", tex_codes)

    def test_computes_persian_gloss_summary_duplicates_low_coverage_and_over_clutter(
        self,
    ) -> None:
        from clean_prose import process_text

        # 1. Healthy Persian note with duplicates, case-insensitive matching, and non-gloss parens
        dup_doc = (
            "در این فصل تبدیل فوریه (Fourier Transform) و آنتروپی (Entropy) را بررسی می‌کنیم.\n"
            "موارد (1) و (a) و (ii) و (به عنوان مثال) و ($x$) و (`code`) نباید اصطلاح انگلیسی محسوب شوند.\n"
            "در ادامه دوباره تبدیل فوریه (fourier transform) را در تحلیل طیف به کار می‌بریم.\n"
        )
        _, dup_report = process_text(dup_doc, doc_format="md", lang_mode="auto")
        self.assertIsNotNone(dup_report.gloss_summary)
        assert dup_report.gloss_summary is not None
        gs = dup_report.gloss_summary
        self.assertEqual(gs.unique_gloss_count, 2)
        self.assertEqual(gs.unique_terms, ("Fourier Transform", "Entropy"))
        self.assertEqual(gs.duplicate_terms, ("Fourier Transform",))
        self.assertIn("duplicate_gloss", gs.flags)
        self.assertNotIn("low_gloss_coverage", gs.flags)
        self.assertNotIn("over_cluttered_glosses", gs.flags)
        expected_density = round((2 / gs.word_count) * 1000.0, 2)
        self.assertEqual(gs.density_per_1k_words, expected_density)

        dup_diags = [w for w in dup_report.warnings if w.code == "PROSE_FA_GLOSS_DUPLICATE"]
        self.assertEqual(len(dup_diags), 1)
        self.assertEqual(dup_diags[0].line, 3)
        self.assertIn("fourier transform", dup_diags[0].excerpt.lower())

        # 2. Technical Persian note with zero glosses -> low_gloss_coverage warning
        low_doc = (
            "در تحلیل سیگنال و سیستم، تبدیل فوریه زمان پیوسته سیگنال را از حوزه زمان به حوزه فرکانس می‌برد. "
            "برای بررسی پاسخ فرکانسی فیلتر پایین‌گذر و پایداری سیستم خطی تغییرناپذیر با زمان، تابع تبدیل را در صفحه مختلط بررسی می‌کنیم. "
            "مکان قطب‌ها و صفرها رفتار همگرایی و واریانس خطای تخمین را مشخص می‌کند. "
            "در الگوریتم بهینه‌سازی گرادیان کاهشی، نرخ یادگیری روی همگرایی ماتریس وزن‌ها و توزیع احتمال خروجی مدل شبکه عصبی اثر مستقیم دارد. "
            "رابطه اصلی سیستم برابر $H(\\omega) = Y(\\omega) / X(\\omega)$ است و طیف دامنه نشان‌دهنده بهره سیستم در هر فرکانس است.\n"
        )
        _, low_report = process_text(low_doc, doc_format="md", lang_mode="fa")
        assert low_report.gloss_summary is not None
        self.assertEqual(low_report.gloss_summary.unique_gloss_count, 0)
        self.assertEqual(low_report.gloss_summary.density_per_1k_words, 0.0)
        self.assertIn("low_gloss_coverage", low_report.gloss_summary.flags)
        low_diags = [w for w in low_report.warnings if w.code == "PROSE_FA_GLOSS_LOW_COVERAGE"]
        self.assertEqual(len(low_diags), 1)

        # Short non-technical Persian snippet -> GlossSummary emitted with zero warnings/flags
        short_fa = "سلام دنیا، امروز هوا آفتابی و آرام است.\n"
        _, short_report = process_text(short_fa, doc_format="txt", lang_mode="fa")
        assert short_report.gloss_summary is not None
        self.assertEqual(short_report.gloss_summary.flags, ())
        self.assertEqual(short_report.warnings, ())

        # 3. Over-cluttered Persian prose -> over_cluttered_glosses warning
        clutter_doc = (
            "در این سیستم (System) داده (Data) از مدل (Model) عبور می‌کند تا روش (Method) "
            "مقدار (Value) و زمان (Time) و خطا (Error) را برای شبکه (Network) محاسبه کند.\n"
        )
        _, clutter_report = process_text(clutter_doc, doc_format="txt", lang_mode="fa")
        assert clutter_report.gloss_summary is not None
        self.assertEqual(clutter_report.gloss_summary.unique_gloss_count, 8)
        self.assertGreater(clutter_report.gloss_summary.density_per_1k_words, 45.0)
        self.assertIn("over_cluttered_glosses", clutter_report.gloss_summary.flags)
        clutter_diags = [
            w for w in clutter_report.warnings if w.code == "PROSE_FA_GLOSS_OVER_CLUTTER"
        ]
        self.assertEqual(len(clutter_diags), 1)

        # 4. HTML Persian with <span dir="ltr"> inside parens still extracts gloss cleanly
        html_fa = (
            "<main><p>روش تحلیل مولفه اصلی "
            "(<span dir=\"ltr\">Principal Component Analysis</span>) کاهش بعد می‌دهد.</p></main>"
        )
        _, html_fa_report = process_text(html_fa, doc_format="html", lang_mode="auto")
        assert html_fa_report.gloss_summary is not None
        self.assertEqual(
            html_fa_report.gloss_summary.unique_terms, ("Principal Component Analysis",)
        )
        self.assertEqual(html_fa_report.gloss_summary.flags, ())

        # 5. Sparse technical Persian note (>=250 words, only 1 gloss -> density < 3/1k)
        repeated_tech = (
            "در تحلیل سیگنال و سیستم، تبدیل فوریه زمان پیوسته پاسخ فرکانسی فیلتر پایین‌گذر را در صفحه مختلط بررسی می‌کند و "
            "مکان قطب‌ها و صفرها پایداری سیستم خطی و همگرایی واریانس تخمین را در الگوریتم بهینه‌سازی گرادیان کاهشی نشان می‌دهد. "
        )
        sparse_doc = (
            "مفهوم آنتروپی (Entropy) در نظریه اطلاعات معرفی می‌شود.\n\n"
            + (repeated_tech * 10)
            + "\n"
        )
        _, sparse_report = process_text(sparse_doc, doc_format="txt", lang_mode="fa")
        assert sparse_report.gloss_summary is not None
        self.assertEqual(sparse_report.gloss_summary.unique_gloss_count, 1)
        self.assertGreaterEqual(sparse_report.gloss_summary.word_count, 250)
        self.assertLess(sparse_report.gloss_summary.density_per_1k_words, 3.0)
        self.assertIn("low_gloss_coverage", sparse_report.gloss_summary.flags)
        self.assertTrue(
            any(w.code == "PROSE_FA_GLOSS_LOW_COVERAGE" for w in sparse_report.warnings)
        )

    def test_excludes_protected_zones_and_math_spans_while_linting_obsidian_callouts(
        self,
    ) -> None:
        from clean_prose import process_text

        # 1. Markdown/Obsidian: all traps inside Protected Zones & Math Spans stay silent,
        #    while Obsidian > [!note] callout bodies ARE linted.
        md_doc = (
            "---\n"
            "title: Delve into intricate tapestry — — — توسط تیم طراحی شد (Entropy) (Entropy)\n"
            "---\n"
            "\n"
            "Clean intro paragraph with `delve intricate tapestry — — —` and "
            "$\\text{delve underscores — — — (Entropy) (Entropy)}$ and "
            "https://example.com/delve-tapestry.\n"
            "\n"
            "```markdown\n"
            "We delve into the intricate tapestry — — — not just X, it's Y.\n"
            "- **A:** one\n"
            "- **B:** two\n"
            "- **C:** three\n"
            "این الگوریتم توسط تیم ساخته شد (Kernel) (Kernel).\n"
            "```\n"
            "\n"
            "> Plain quote: we delve into the intricate tapestry — — — not just speed, it's precision.\n"
            "> این مدل توسط نویسنده بررسی شد (Kernel) (Kernel).\n"
            "> - **One:** a\n"
            "> - **Two:** b\n"
            "> - **Three:** c\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "Ignored block: delve underscores tapestry — — — not just X, it's Y.\n"
            "این روش توسط تیم اجرا شد (Wavelet) (Wavelet).\n"
            "<!-- style:ignore-end -->\n"
            "\n"
            "<!-- style:ignore-next-line -->\n"
            "Ignored line: delve underscores tapestry.\n"
            "\n"
            "<blockquote>HTML quote in md: delve underscores tapestry (Matrix) (Matrix).</blockquote>\n"
            "\n"
            "$$\n"
            "\\text{delve underscores — — — (Matrix) (Matrix) توسط تیم حل شد}\n"
            "$$\n"
            "\n"
            "> [!note] Callout Check\n"
            "> Inside callout we delve into adaptive control.\n"
            ">\n"
            "> این روش توسط پژوهشگران ارائه شد و آنتروپی (Entropy) و دوباره (Entropy) ذکر شد.\n"
        )
        normalized, report = process_text(md_doc, doc_format="md", lang_mode="auto")
        self.assertEqual(normalized, md_doc)
        self.assertFalse(report.changed)

        # Only the Obsidian callout prose lines should be flagged!
        codes = {w.code for w in report.warnings}
        self.assertEqual(
            codes,
            {"PROSE_EN_CLICHE", "PROSE_FA_AGENTIVE_PASSIVE", "PROSE_FA_GLOSS_DUPLICATE"},
        )
        self.assertEqual(sorted(w.line for w in report.warnings), [36, 38, 38])
        assert report.gloss_summary is not None
        self.assertEqual(report.gloss_summary.unique_terms, ("Entropy",))
        self.assertEqual(report.gloss_summary.duplicate_terms, ("Entropy",))

        # 2. Full HTML Study Shell: shell chrome, attributes, blockquote, script, style,
        #    svg, code, pre, data-style-ignore, and .tex/.tex-block are completely excluded.
        html_doc = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            "  <title>Delve into intricate tapestry</title>\n"
            "  <style>/* delve — — — */</style>\n"
            "</head>\n"
            "<body>\n"
            "  <header>We delve into tapestry (Entropy) (Entropy)</header>\n"
            "  <main>\n"
            "    <p data-note=\"delve tapestry — — — توسط تیم شد (Bias) (Bias)\">Clean English note.</p>\n"
            "    <p>سلام دنیا و یادداشت کوتاه.</p>\n"
            "    <span class=\"tex\">\\text{delve tapestry (Kernel) (Kernel) توسط تیم حل شد}</span>\n"
            "    <div class=\"tex-block\">\\text{not just a, it's b — — —}</div>\n"
            "    <blockquote>We delve into tapestry — — — توسط تیم حل شد (Bias) (Bias).</blockquote>\n"
            "    <pre><code>delve underscores — — —</code></pre>\n"
            "    <svg><text>delve tapestry</text></svg>\n"
            "    <script>const s = 'delve tapestry — — —';</script>\n"
            "    <section data-style-ignore><p>We delve into tapestry. توسط تیم حل شد.</p></section>\n"
            "  </main>\n"
            "  <footer>We delve into tapestry</footer>\n"
            "</body>\n"
            "</html>\n"
        )
        _, html_report = process_text(html_doc, doc_format="html", lang_mode="auto")
        self.assertTrue(html_report.scoped_to_main)
        self.assertEqual(html_report.warnings, ())
        assert html_report.gloss_summary is not None
        self.assertEqual(html_report.gloss_summary.unique_gloss_count, 0)
        self.assertEqual(html_report.gloss_summary.flags, ())

        # 3. LaTeX: preamble, comments, verbatim, quote, ignore, and math envs are excluded;
        #    body prose IS linted (including LaTeX `---` em-dash overuse).
        tex_doc = (
            "\\documentclass{article}\n"
            "\\title{Delve into intricate tapestry --- --- ---}\n"
            "\\begin{document}\n"
            "% delve underscores tapestry --- --- ---\n"
            "\\begin{verbatim}\n"
            "delve underscores tapestry --- --- ---\n"
            "\\end{verbatim}\n"
            "\\begin{quote}\n"
            "We delve into the intricate tapestry --- --- ---.\n"
            "\\end{quote}\n"
            "\\begin{equation}\n"
            "\\text{delve tapestry (Entropy) (Entropy)}\n"
            "\\end{equation}\n"
            "% style:ignore-start\n"
            "Ignored delve tapestry.\n"
            "% style:ignore-end\n"
            "Body text --- first --- second --- third --- fourth.\n"
            "\\end{document}\n"
        )
        _, tex_report = process_text(tex_doc, doc_format="tex", lang_mode="en")
        self.assertEqual([w.code for w in tex_report.warnings], ["PROSE_EM_DASH_OVERUSE"])
        self.assertEqual(tex_report.warnings[0].line, 17)

    def test_cli_bilingual_non_destructive_fix_check_strict_and_json_contract(self) -> None:
        raw_md = (
            "# Signal Notes\n"
            "\n"
            "We delve into adaptive filtering — not just theory, it's practice — "
            "using spectral gain — and clean bounds.\n"
            "\n"
            "در جلسه ی اول، كتاب ها توسط پژوهشگران بررسی می شود و تبدیل فوریه (Fourier Transform) "
            "و دوباره تبدیل فوریه (Fourier Transform) توضیح داده می شود?\n"
        )
        expected_after_fix = (
            "# Signal Notes\n"
            "\n"
            "We delve into adaptive filtering — not just theory, it's practice — "
            "using spectral gain — and clean bounds.\n"
            "\n"
            "در جلسه اول، کتاب\u200cها توسط پژوهشگران بررسی می\u200cشود و تبدیل فوریه (Fourier Transform) "
            "و دوباره تبدیل فوریه (Fourier Transform) توضیح داده می\u200cشود؟\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bilingual_notes.md"
            path.write_text(raw_md, encoding="utf-8")

            # 1. --check --json on unfixed surface diffs exits 1 without mutating disk
            c1 = self._run_cli("--check", "--json", str(path))
            self.assertEqual(c1.returncode, 1, msg=c1.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), raw_md)
            p1 = json.loads(c1.stdout)
            self.assertTrue(p1["changed"])
            self.assertGreater(p1["surface_diff_count"], 0)
            self.assertGreater(p1["warning_count"], 0)
            self.assertEqual(p1["detected_languages"], ["en", "fa"])
            self.assertEqual(p1["exit_code"], 1)

            # 2. --fix --json fixes surface diffs ONLY (never rewrites prose/glosses) and exits 0
            f1 = self._run_cli("--fix", "--json", str(path))
            self.assertEqual(f1.returncode, 0, msg=f1.stderr)
            self.assertEqual(path.read_text(encoding="utf-8"), expected_after_fix)
            fp1 = json.loads(f1.stdout)
            self.assertTrue(fp1["changed"])
            self.assertEqual(fp1["exit_code"], 0)
            warning_codes = {w["code"] for w in fp1["warnings"]}
            self.assertTrue(
                {
                    "PROSE_EN_CLICHE",
                    "PROSE_EN_CONTRAST_CRUTCH",
                    "PROSE_EM_DASH_OVERUSE",
                    "PROSE_FA_AGENTIVE_PASSIVE",
                    "PROSE_FA_GLOSS_DUPLICATE",
                }.issubset(warning_codes)
            )
            for w in fp1["warnings"]:
                for key in (
                    "code",
                    "severity",
                    "line",
                    "block",
                    "lang",
                    "message",
                    "excerpt",
                    "guidance",
                ):
                    self.assertIn(key, w)
                self.assertEqual(w["severity"], "advisory")

            gs = fp1["gloss_summary"]
            self.assertIsNotNone(gs)
            self.assertEqual(gs["unique_gloss_count"], 1)
            self.assertEqual(gs["unique_terms"], ["Fourier Transform"])
            self.assertEqual(gs["duplicate_terms"], ["Fourier Transform"])
            self.assertIn("duplicate_gloss", gs["flags"])

            # 3. Second --fix is idempotent (changed=False) and keeps prose untouched
            f2 = self._run_cli("--fix", "--json", str(path))
            self.assertEqual(f2.returncode, 0, msg=f2.stderr)
            fp2 = json.loads(f2.stdout)
            self.assertFalse(fp2["changed"])
            self.assertEqual(fp2["surface_diff_count"], 0)
            self.assertEqual(path.read_text(encoding="utf-8"), expected_after_fix)

            # 4. --check exits 0 when surface diffs are absent (advisory warnings only)
            c2 = self._run_cli("--check", "--json", str(path))
            self.assertEqual(c2.returncode, 0, msg=c2.stderr)
            p2 = json.loads(c2.stdout)
            self.assertFalse(p2["changed"])
            self.assertGreater(p2["warning_count"], 0)
            self.assertEqual(p2["exit_code"], 0)

            # 5. --check --strict promotes advisory prose & gloss warnings to exit 1
            c_strict = self._run_cli("--check", "--strict", "--json", str(path))
            self.assertEqual(c_strict.returncode, 1, msg=c_strict.stderr)
            p_strict = json.loads(c_strict.stdout)
            self.assertFalse(p_strict["changed"])
            self.assertEqual(p_strict["exit_code"], 1)

            # 6. Human-readable CLI emits warnings and English-Term Coverage Summary
            c_human = self._run_cli("--check", str(path))
            self.assertEqual(c_human.returncode, 0, msg=c_human.stderr)
            self.assertIn("PROSE_EN_CLICHE", c_human.stdout)
            self.assertIn("PROSE_FA_AGENTIVE_PASSIVE", c_human.stdout)
            self.assertIn("English-Term Coverage Summary:", c_human.stdout)
            self.assertIn("duplicate glosses: Fourier Transform", c_human.stdout)

            # 7. Gloss-only warning (no other prose warnings) also promotes under --strict
            gloss_only = Path(tmp) / "gloss_only.txt"
            gloss_only.write_text(
                "مفهوم آنتروپی (Entropy) و تکرار آنتروپی (Entropy) در متن.\n",
                encoding="utf-8",
            )
            g_check = self._run_cli("--check", "--json", str(gloss_only))
            self.assertEqual(g_check.returncode, 0, msg=g_check.stderr)
            g_strict = self._run_cli("--check", "--strict", "--json", str(gloss_only))
            self.assertEqual(g_strict.returncode, 1, msg=g_strict.stderr)
            gp = json.loads(g_strict.stdout)
            self.assertEqual(gp["warnings"][0]["code"], "PROSE_FA_GLOSS_DUPLICATE")
            self.assertEqual(gp["exit_code"], 1)

    def test_review_regressions_zwnj_passives_wrapped_crutches_html_mdash_config_and_fps(
        self,
    ) -> None:
        from clean_prose import LintConfig, process_text

        # 1. Persian ZWNJ present-perfect & subjunctive passives detected; cross-clause comma active+passive NOT flagged
        fa_zwnj = (
            "داده‌ها توسط پژوهشگران تحلیل شده‌اند و مدل‌ها توسط تیم ارزیابی نشده‌اند.\n"
            "این نتایج توسط آزمایشگاه تایید گردیده‌اند تا خطا توسط الگوریتم کم بشود.\n"
            "توسط این ابزار خطا را می‌سنجیم، در نتیجه خروجی پایدار می‌شود.\n"
        )
        _, fa_rep = process_text(fa_zwnj, doc_format="txt", lang_mode="fa")
        calques = [w for w in fa_rep.warnings if w.code == "PROSE_FA_AGENTIVE_PASSIVE"]
        self.assertEqual([w.line for w in calques], [1, 1, 2, 2])

        # 2. Hard-wrapped English contrast crutches across soft newlines ARE detected
        wrapped_en = (
            "Regularization is not just a numerical\n"
            "penalty, it's a structural prior.\n"
        )
        _, wrap_rep = process_text(wrapped_en, doc_format="md", lang_mode="en")
        self.assertEqual(
            [w.code for w in wrap_rep.warnings], ["PROSE_EN_CONTRAST_CRUTCH"]
        )

        # 3. HTML &mdash; / &#8212; / &#x2014; entities counted for em-dash overuse
        html_mdash = (
            "<main><p>Signal &mdash; sampled fast &#8212; filtered cleanly "
            "&#x2014; quantized safely.</p></main>"
        )
        _, mdash_rep = process_text(html_mdash, doc_format="html", lang_mode="en")
        self.assertEqual(
            [w.code for w in mdash_rep.warnings], ["PROSE_EM_DASH_OVERUSE"]
        )

        # 4. Non-technical long Persian narrative (>=160 words, 0 glosses) does NOT trigger low_gloss_coverage
        non_tech_sentence = (
            "صبح زود در خیابان آرام شهر قدم زدیم و هوای خنک پاییزی برگ‌های زرد را روی پیاده‌رو تکان می‌داد. "
        )
        non_tech_fa = (non_tech_sentence * 10) + "\n"
        _, non_tech_rep = process_text(non_tech_fa, doc_format="txt", lang_mode="fa")
        assert non_tech_rep.gloss_summary is not None
        self.assertGreaterEqual(non_tech_rep.gloss_summary.word_count, 160)
        self.assertNotIn("low_gloss_coverage", non_tech_rep.gloss_summary.flags)
        self.assertEqual(non_tech_rep.warnings, ())

        # 5. Routine technical prose with "overall" and "thereby" does NOT trigger meta-signposting burst
        routine_en = (
            "The overall transfer function scales the input, thereby reducing steady-state error.\n"
        )
        _, routine_rep = process_text(routine_en, doc_format="txt", lang_mode="en")
        self.assertEqual(routine_rep.warnings, ())

        # 6. Configurable em-dash threshold works via process_text(lint_config=...) and CLI --em-dash-max-per-1k
        em_text = (
            "A short note — one — two — three — with enough words to evaluate "
            "em-dash density accurately across the sample paragraph.\n"
        )
        # 4 em-dashes in ~20 words -> ~200/1k: flagged at default 4.0, silent at 500.0
        _, default_em = process_text(em_text, doc_format="txt", lang_mode="en")
        self.assertEqual(
            [w.code for w in default_em.warnings], ["PROSE_EM_DASH_OVERUSE"]
        )
        _, relaxed_em = process_text(
            em_text,
            doc_format="txt",
            lang_mode="en",
            lint_config=LintConfig(em_dash_max_per_1k=500.0),
        )
        self.assertEqual(relaxed_em.warnings, ())

        cli_relaxed = self._run_cli(
            "--check",
            "--strict",
            "--json",
            "--format",
            "txt",
            "--em-dash-max-per-1k",
            "500",
            stdin_text=em_text,
        )
        self.assertEqual(cli_relaxed.returncode, 0, msg=cli_relaxed.stderr)
        self.assertEqual(json.loads(cli_relaxed.stdout)["warning_count"], 0)


if __name__ == "__main__":
    unittest.main()

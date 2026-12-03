"""Interface-anchored Seam 1 tests for Persian Surface Normalization (Ticket 02)."""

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


class PersianSurfaceNormalizationSeamTests(unittest.TestCase):
    """Seam 1 tests exercising Persian Surface Normalization via CLI and process_text."""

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

    def test_unifies_kaf_yeh_alef_maksura_and_ascii_digits_in_persian_prose(self) -> None:
        from clean_prose import process_text

        raw = (
            "كتاب علمي و موسى در فصل ۲ و ٥ با مقدار ۳٫۱۴ و ۱٬۰۰۰ و ۹۵٪ و ٠١٢٣٤٥٦٧٨٩.\n"
        )
        expected = (
            "کتاب علمی و موسی در فصل 2 و 5 با مقدار 3.14 و 1,000 و 95% و 0123456789.\n"
        )

        normalized, report = process_text(raw, doc_format="txt", lang_mode="auto")
        self.assertEqual(normalized, expected)
        self.assertTrue(report.changed)
        self.assertEqual(report.detected_languages, ("fa",))

        # Digit-only Persian HTML cell also normalizes to ASCII
        html_raw = "<table><tr><td>۱۲٬۳۴۵٫۶٪</td></tr></table>"
        html_norm, html_report = process_text(html_raw, doc_format="html", lang_mode="auto")
        self.assertEqual(html_norm, "<table><tr><td>12,345.6%</td></tr></table>")
        self.assertTrue(html_report.changed)

    def test_normalizes_bound_affixes_stray_zwnj_and_heh_ast_without_splitting_roots(self) -> None:
        from clean_prose import process_text

        raw = (
            "این روش می شود و نمی توان گفت کتاب ها و کتاب های علمی مهم تر و مهم ترین ها هستند.\n"
            "واژگان میدان و میزان و تنها و بها و بهتر و بیشتر و کمتر و ترکیب و هادی دست نخورده می مانند.\n"
            "کار\u200cها و دریا\u200cها و مواد\u200cتر و کاغذ\u200cها و چیز\u200cها و پاساژ\u200cها و الگو\u200cترین و کار ها اصلاح می\u200c شوند.\n"
            "این نتیجه داده\u200cاست و ثابت شده\u200cاست و گفته\u200cاست.\n"
        )
        expected = (
            "این روش می\u200cشود و نمی\u200cتوان گفت کتاب\u200cها و کتاب\u200cهای علمی مهم\u200cتر و مهم\u200cترین\u200cها هستند.\n"
            "واژگان میدان و میزان و تنها و بها و بهتر و بیشتر و کمتر و ترکیب و هادی دست نخورده می\u200cمانند.\n"
            "کارها و دریاها و موادتر و کاغذها و چیزها و پاساژها و الگوترین و کارها اصلاح می\u200cشوند.\n"
            "این نتیجه داده است و ثابت شده است و گفته است.\n"
        )

        normalized, report = process_text(raw, doc_format="txt", lang_mode="auto")
        self.assertEqual(normalized, expected)
        self.assertTrue(report.changed)

    def test_enforces_bare_heh_ezafe_and_preserves_or_normalizes_indefinite_heh_ei(self) -> None:
        from clean_prose import process_text

        raw = (
            "معادله\u0654 موج و معادل\u06c0 حرارت و خانه\u200cی ما و جلسه ی اول و خانه ي دوم.\n"
            "در جلسه یک و خانه یادگیری و تازه‌\u200cیاب و مسئله یابی تغییری ایجاد نمی شود.\n"
            "مسئله\u200cای پیچیده و مسئله ای تازه و داده اي جدید درباره این موضوع و نتیجه ایجاد مدل.\n"
        )
        expected = (
            "معادله موج و معادله حرارت و خانه ما و جلسه اول و خانه دوم.\n"
            "در جلسه یک و خانه یادگیری و تازه\u200cیاب و مسئله یابی تغییری ایجاد نمی\u200cشود.\n"
            "مسئله\u200cای پیچیده و مسئله\u200cای تازه و داده\u200cای جدید درباره این موضوع و نتیجه ایجاد مدل.\n"
        )

        normalized, report = process_text(raw, doc_format="txt", lang_mode="auto")
        self.assertEqual(normalized, expected)
        self.assertTrue(report.changed)

    def test_normalizes_persian_punctuation_and_guillemets_safely(self) -> None:
        from clean_prose import process_text

        raw = (
            "مقادیر 1,000 و ۱٬۲۳۴, همچنین 1, 2, 3 و شرط اول; شرط دوم? چرا?\n"
            "مفهوم \"یادگیری عمیق\" و واژه\" آنتروپی \"است و (\"مقیاس\") و **\"آزمون\"** و \"نقل قول\".\n"
            "مفهوم « فضای اضافی » و واژه«تست»است و گزینه \"strict\" و عرض 5\" و \"طول\" است.\n"
        )
        expected = (
            "مقادیر 1,000 و 1,234، همچنین 1، 2، 3 و شرط اول؛ شرط دوم؟ چرا؟\n"
            "مفهوم «یادگیری عمیق» و واژه «آنتروپی» است و («مقیاس») و **«آزمون»** و «نقل قول».\n"
            "مفهوم «فضای اضافی» و واژه «تست» است و گزینه \"strict\" و عرض 5\" و «طول» است.\n"
        )

        normalized, report = process_text(raw, doc_format="txt", lang_mode="auto")
        self.assertEqual(normalized, expected)
        self.assertTrue(report.changed)

        # HTML entities ending in ';' stay intact while Persian prose ';' and '?' normalize
        html_raw = "<p data-q=\"test, 1; 2?\">شرط &lt; مقدار&nbsp;کل; آیا درست است?</p>"
        html_expected = "<p data-q=\"test, 1; 2?\">شرط &lt; مقدار&nbsp;کل؛ آیا درست است؟</p>"
        html_norm, _ = process_text(html_raw, doc_format="html", lang_mode="auto")
        self.assertEqual(html_norm, html_expected)

        # Backslash-escaped LaTeX spacing \, and \; inside Persian LaTeX prose remain intact
        tex_raw = "مقدار ۵\\,کیلوگرم, و ۱۰\\;متر; درست است?\n"
        tex_expected = "مقدار 5\\,کیلوگرم، و 10\\;متر؛ درست است؟\n"
        tex_norm, _ = process_text(tex_raw, doc_format="tex", lang_mode="auto")
        self.assertEqual(tex_norm, tex_expected)

    def test_review_regressions_cross_region_quotes_latex_percent_inch_colon_and_diacritics(
        self,
    ) -> None:
        from clean_prose import process_text

        # 1. Quotes spanning inline math or inline HTML must never invert middle prose
        md_cross = "واژه \"مقدار $x$ و $y$\" و \"داده $z$\" است.\n"
        self.assertEqual(process_text(md_cross, doc_format="md")[0], md_cross)

        html_cross = "<p>مفهوم \"مقدار <em>اول</em>\" و \"مقدار <em>دوم</em>\" است.</p>"
        self.assertEqual(process_text(html_cross, doc_format="html")[0], html_cross)

        html_cross_punct = "<p>مفهوم \"مقدار <em>اول</em>\"، \"سلام\" است.</p>"
        self.assertEqual(
            process_text(html_cross_punct, doc_format="html")[0],
            "<p>مفهوم \"مقدار <em>اول</em>\"، «سلام» است.</p>",
        )

        # 2. Inch mark before punctuation, outer space after colon/comma, and non-Persian guillemets
        punct_raw = "عرض 5\"، و (5\") و \"طول\" است. گفت:\"سلام\" و «strict».\n"
        punct_expected = "عرض 5\"، و (5\") و «طول» است. گفت: «سلام» و «strict».\n"
        self.assertEqual(process_text(punct_raw, doc_format="txt")[0], punct_expected)

        # 3. Diacritics (shadda) inside Persian words do not block ezafe, indefinite, heh-ast, or affixes
        diacritic_raw = "مادّه ی اول و مادّه ای تازه و قوّه\u200cاست و کلّی تر.\n"
        diacritic_expected = "مادّه اول و مادّه\u200cای تازه و قوّه است و کلّی\u200cتر.\n"
        self.assertEqual(
            process_text(diacritic_raw, doc_format="txt")[0], diacritic_expected
        )

        # 4. CLI on .tex escapes Persian percent (٪ -> \%) so rest of line is not commented out,
        #    and CLI on .txt honors --lang en / --lang fa overrides cleanly
        tex_doc = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "نرخ خطا ۵٪ و معادله $x = ۱۲۳, y$ و كتاب ها است?\n"
            "\\end{document}\n"
        )
        tex_expected = (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "نرخ خطا 5\\% و معادله $x = ۱۲۳, y$ و کتاب\u200cها است؟\n"
            "\\end{document}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            tex_path = Path(tmp) / "note.tex"
            tex_path.write_text(tex_doc, encoding="utf-8")

            fix_tex = self._run_cli("--fix", "--json", str(tex_path))
            self.assertEqual(fix_tex.returncode, 0, msg=fix_tex.stderr)
            self.assertEqual(tex_path.read_text(encoding="utf-8"), tex_expected)

            # Second --fix on .tex is strictly idempotent and keeps $x = ۱۲۳, y$ as a Math Span
            fix_tex_2 = self._run_cli("--fix", "--json", str(tex_path))
            self.assertEqual(fix_tex_2.returncode, 0, msg=fix_tex_2.stderr)
            tex_payload = json.loads(fix_tex_2.stdout)
            self.assertFalse(tex_payload["changed"])
            self.assertGreaterEqual(tex_payload["zone_summary"]["math"], 1)

            # CLI on .txt with --lang en skips Persian normalization; --lang fa applies it
            txt_path = Path(tmp) / "plain.txt"
            txt_raw = "كتاب ها و ۵٪?\n"
            txt_path.write_text(txt_raw, encoding="utf-8")

            en_check = self._run_cli("--check", "--json", "--lang", "en", str(txt_path))
            self.assertEqual(en_check.returncode, 0, msg=en_check.stderr)
            self.assertFalse(json.loads(en_check.stdout)["changed"])

            fa_fix = self._run_cli("--fix", "--json", "--lang", "fa", str(txt_path))
            self.assertEqual(fa_fix.returncode, 0, msg=fa_fix.stderr)
            self.assertEqual(txt_path.read_text(encoding="utf-8"), "کتاب\u200cها و 5%؟\n")

        # Stdin CLI smoke check for --format txt
        stdin_proc = self._run_cli(
            "--fix", "--format", "txt", stdin_text="مسئله ای در جلسه یک و جلسه ی اول?\n"
        )
        self.assertEqual(stdin_proc.returncode, 0, msg=stdin_proc.stderr)
        self.assertEqual(stdin_proc.stdout, "مسئله\u200cای در جلسه یک و جلسه اول؟\n")

    def test_cli_bilingual_markdown_zone_math_immunity_and_strict_fix_idempotency(self) -> None:
        raw_md = (
            "---\n"
            "title: كتاب ها و جلسه ی اول؟ ۱۲۳\n"
            "---\n"
            "\n"
            "English prose stays untouched: \"hello\", item1, item2; really?\n"
            "\n"
            "در جلسه ی اول, كتاب ها و مهم ترين نكات \"يادگيري عميق\" با مقدار ۱٬۰۰۰ و ۳٫۱۴ و ۹۵٪ بررسی می شود; آیا جلسه یک و مسئله‌ای و مسئله ای آماده است?\n"
            "مقادیر $x_{۱۲۳}, \\text{كتاب ها و جلسه ی اول?}$ و \\(a, b; \\text{می شود}\\) و $x$, $y$ هستند?\n"
            "لینک [كتاب ها](https://example.com/كتاب?a=1,2) و [[جلسه ی اول|كتاب هاي مهم]] و `كتاب ها, می شود?`.\n"
            "\n"
            "$$\n"
            "f(x) = \\text{معادلهٔ موج و ۱۲۳, ۴۵۶; می شود?}\n"
            "$$\n"
            "\n"
            "```python\n"
            "msg = \"كتاب ها, می شود? ۱۲۳\"\n"
            "```\n"
            "\n"
            "> نقل قول مستقیم: كتاب ها و جلسه ی اول و ۱۲۳, می شود?\n"
            "\n"
            "> [!note] نكتهٔ مهم\n"
            "> در این بخش داده\u200cاست و کار\u200cها و معادل\u06c0 خط بررسی می شود?\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "كتاب ها و جلسه ی اول و ۱۲۳ نباید تغییر کند?\n"
            "<!-- style:ignore-end -->\n"
        )

        expected_md = (
            "---\n"
            "title: كتاب ها و جلسه ی اول؟ ۱۲۳\n"
            "---\n"
            "\n"
            "English prose stays untouched: \"hello\", item1, item2; really?\n"
            "\n"
            "در جلسه اول، کتاب\u200cها و مهم\u200cترین نکات «یادگیری عمیق» با مقدار 1,000 و 3.14 و 95% بررسی می\u200cشود؛ آیا جلسه یک و مسئله\u200cای و مسئله\u200cای آماده است؟\n"
            "مقادیر $x_{۱۲۳}, \\text{كتاب ها و جلسه ی اول?}$ و \\(a, b; \\text{می شود}\\) و $x$، $y$ هستند؟\n"
            "لینک [کتاب\u200cها](https://example.com/كتاب?a=1,2) و [[جلسه ی اول|کتاب\u200cهای مهم]] و `كتاب ها, می شود?`.\n"
            "\n"
            "$$\n"
            "f(x) = \\text{معادلهٔ موج و ۱۲۳, ۴۵۶; می شود?}\n"
            "$$\n"
            "\n"
            "```python\n"
            "msg = \"كتاب ها, می شود? ۱۲۳\"\n"
            "```\n"
            "\n"
            "> نقل قول مستقیم: كتاب ها و جلسه ی اول و ۱۲۳, می شود?\n"
            "\n"
            "> [!note] نکته مهم\n"
            "> در این بخش داده است و کارها و معادله خط بررسی می\u200cشود؟\n"
            "\n"
            "<!-- style:ignore-start -->\n"
            "كتاب ها و جلسه ی اول و ۱۲۳ نباید تغییر کند?\n"
            "<!-- style:ignore-end -->\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            doc_path = Path(tmp) / "bilingual.md"
            doc_path.write_text(raw_md, encoding="utf-8")

            # 1. --check --json exits 1 on unfixed surface diffs and leaves disk untouched
            check_1 = self._run_cli("--check", "--json", str(doc_path))
            self.assertEqual(check_1.returncode, 1, msg=check_1.stderr)
            payload_1 = json.loads(check_1.stdout)
            self.assertTrue(payload_1["changed"])
            self.assertGreater(payload_1["surface_diff_count"], 0)
            self.assertEqual(payload_1["detected_languages"], ["en", "fa"])
            self.assertEqual(doc_path.read_text(encoding="utf-8"), raw_md)

            # 2. --fix --json writes deterministic normalization and exits 0
            fix_1 = self._run_cli("--fix", "--json", str(doc_path))
            self.assertEqual(fix_1.returncode, 0, msg=fix_1.stderr)
            fix_payload_1 = json.loads(fix_1.stdout)
            self.assertTrue(fix_payload_1["changed"])
            self.assertEqual(doc_path.read_text(encoding="utf-8"), expected_md)

            # 3. Second --fix --json is strictly idempotent (zero diff, unchanged bytes, exit 0)
            fix_2 = self._run_cli("--fix", "--json", str(doc_path))
            self.assertEqual(fix_2.returncode, 0, msg=fix_2.stderr)
            fix_payload_2 = json.loads(fix_2.stdout)
            self.assertFalse(fix_payload_2["changed"])
            self.assertEqual(fix_payload_2["surface_diff_count"], 0)
            self.assertEqual(doc_path.read_text(encoding="utf-8"), expected_md)

            # 4. Subsequent --check --json exits 0
            check_2 = self._run_cli("--check", "--json", str(doc_path))
            self.assertEqual(check_2.returncode, 0, msg=check_2.stderr)
            self.assertFalse(json.loads(check_2.stdout)["changed"])

    def test_cli_html_study_shell_main_scoping_and_tex_zone_immunity(self) -> None:
        raw_html = (
            "<!DOCTYPE html>\n"
            "<html lang=\"fa\" dir=\"rtl\">\n"
            "<head><title>كتاب ها ۱۲۳</title></head>\n"
            "<body>\n"
            "  <header>۱. كتاب ها و جلسه ی اول</header>\n"
            "  <main>\n"
            "    <p data-note=\"كتاب ها, می شود?\">در جلسه ی اول, كتاب ها با مقدار ۳٫۱۴ و \"آنتروپی\" بررسی می شود? <span class=\"tex\">۱۲۳, می شود?</span></p>\n"
            "    <div class=\"tex-block\">\\text{معادلهٔ موج و ۱۲۳}</div>\n"
            "    <blockquote>كتاب ها و جلسه ی اول نباید تغییر کند?</blockquote>\n"
            "    <p>English block inside main: \"keep\", one, two; three?</p>\n"
            "  </main>\n"
            "  <footer>كتاب ها ۱۲۳</footer>\n"
            "</body>\n"
            "</html>\n"
        )
        expected_html = (
            "<!DOCTYPE html>\n"
            "<html lang=\"fa\" dir=\"rtl\">\n"
            "<head><title>كتاب ها ۱۲۳</title></head>\n"
            "<body>\n"
            "  <header>۱. كتاب ها و جلسه ی اول</header>\n"
            "  <main>\n"
            "    <p data-note=\"كتاب ها, می شود?\">در جلسه اول، کتاب\u200cها با مقدار 3.14 و «آنتروپی» بررسی می\u200cشود؟ <span class=\"tex\">۱۲۳, می شود?</span></p>\n"
            "    <div class=\"tex-block\">\\text{معادلهٔ موج و ۱۲۳}</div>\n"
            "    <blockquote>كتاب ها و جلسه ی اول نباید تغییر کند?</blockquote>\n"
            "    <p>English block inside main: \"keep\", one, two; three?</p>\n"
            "  </main>\n"
            "  <footer>كتاب ها ۱۲۳</footer>\n"
            "</body>\n"
            "</html>\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "study.html"
            html_path.write_text(raw_html, encoding="utf-8")

            fix_proc = self._run_cli("--fix", "--json", str(html_path))
            self.assertEqual(fix_proc.returncode, 0, msg=fix_proc.stderr)
            payload = json.loads(fix_proc.stdout)
            self.assertTrue(payload["scoped_to_main"])
            self.assertTrue(payload["changed"])
            self.assertEqual(payload["detected_languages"], ["en", "fa"])
            self.assertEqual(html_path.read_text(encoding="utf-8"), expected_html)

            # Second --fix is strictly idempotent
            fix_again = self._run_cli("--fix", "--json", str(html_path))
            self.assertEqual(fix_again.returncode, 0, msg=fix_again.stderr)
            self.assertFalse(json.loads(fix_again.stdout)["changed"])


if __name__ == "__main__":
    unittest.main()

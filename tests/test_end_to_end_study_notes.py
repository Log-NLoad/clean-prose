"""End-to-end CLI verification on realistic English & Persian study notes and SKILL.md."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
CLI_SCRIPT = REPO_ROOT / "scripts" / "clean_prose.py"
SKILL_MD = REPO_ROOT / "SKILL.md"


def _run_cli(*args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI_SCRIPT), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


class EndToEndStudyNotesTests(unittest.TestCase):
    """Verify realistic EN/FA Markdown/Obsidian and HTML study notes via CLI Seam 1."""

    def _fix_and_verify_check(
        self, filename: str, sample: str
    ) -> tuple[str, dict[str, Any], dict[str, Any], int]:
        """Run --fix --json, then --check --json and --check --strict on a temp file."""
        with tempfile.TemporaryDirectory() as tmp:
            note_path = Path(tmp) / filename
            note_path.write_text(sample, encoding="utf-8")

            fix_res = _run_cli("--fix", "--json", str(note_path))
            self.assertEqual(fix_res.returncode, 0, fix_res.stderr)
            fix_data = json.loads(fix_res.stdout)
            self.assertTrue(fix_data["changed"])
            self.assertGreater(fix_data["surface_diff_count"], 0)

            fixed_text = note_path.read_text(encoding="utf-8")

            check_res = _run_cli("--check", "--json", str(note_path))
            self.assertEqual(check_res.returncode, 0, check_res.stderr)
            check_data = json.loads(check_res.stdout)
            self.assertFalse(check_data["changed"])
            self.assertEqual(check_data["surface_diff_count"], 0)

            strict_res = _run_cli("--check", "--strict", str(note_path))
            return fixed_text, fix_data, check_data, strict_res.returncode

    def test_english_obsidian_study_note_fix_check_and_zone_fidelity(self) -> None:
        sample = """---
title: "Lecture 04: Control Systems --- Stability"
tags: [control, study-guide]
---

# Control Systems Notes
<!-- generated boilerplate comment -->
---

## Frequency Response
* Phase margin measures stability near unity gain for \\( \\omega \\simeq 10 \\text{ rad/s} \\).
* Inverse tangent phase lag uses \\( \\tan^{-1}(\\omega / p) \\) and differential \\( dx \\).

> [!note] Key Identity
> \\[
> \\begin{align*}
> G(j\\omega) &\\simeq \\frac{K}{1 + j\\omega\\tau}
> \\end{align*}
> \\]

> "Verbatim quote: it's not just a filter, it's a delve into tapestry --- untouched."

```python
# Protected code: \\( x \\simeq y \\) and ---
margin = 10  # not just a number, it's a constant
```

This framework is not just an approximation, it's a robust tapestry for stability analysis.
"""
        fixed_text, fix_data, check_data, strict_code = self._fix_and_verify_check(
            "en_study_note.md", sample
        )
        warn_codes = {w["code"] for w in fix_data["warnings"]}
        self.assertIn("PROSE_EN_CONTRAST_CRUTCH", warn_codes)
        self.assertIn("PROSE_EN_CLICHE", warn_codes)

        # Frontmatter, verbatim quote, and code fence remain bit-for-bit intact
        self.assertIn('title: "Lecture 04: Control Systems --- Stability"', fixed_text)
        self.assertIn(
            '> "Verbatim quote: it\'s not just a filter, it\'s a delve into tapestry --- untouched."',
            fixed_text,
        )
        self.assertIn("# Protected code: \\( x \\simeq y \\) and ---", fixed_text)
        # Boilerplate comment and decorative prose HR removed
        self.assertNotIn("<!-- generated boilerplate comment -->", fixed_text)
        self.assertNotIn("\n---\n\n## Frequency Response", fixed_text)
        # Math delimiters & conservative micro-macros normalized, callout prefix kept
        self.assertIn("$\\omega \\approx 10 \\,\\mathrm{rad/s}$", fixed_text)
        self.assertIn("$\\arctan(\\omega / p)$", fixed_text)
        self.assertIn("> $$\n> \\begin{aligned}\n> G(j\\omega) &\\approx", fixed_text)

        self.assertIsNone(check_data["gloss_summary"])
        self.assertEqual(strict_code, 1)

        # Regression: appending a single real diff to a clean doc must report exactly 1 diff
        one_diff_res = _run_cli(
            "--check", "--json", "--format", "md", "-", stdin_text=fixed_text + "\n* trailing\n"
        )
        self.assertEqual(one_diff_res.returncode, 1)
        one_diff_data = json.loads(one_diff_res.stdout)
        self.assertEqual(one_diff_data["surface_diff_count"], 1)

    def test_persian_obsidian_study_note_fix_check_and_gloss_summary(self) -> None:
        sample = """---
title: "جزوه سیگنال — جلسه یک"
---

# تحلیل سیگنال ها
<!-- auto-generated draft -->
---

در جلسه یک, تبدیل فوریه گسسته (Discrete Fourier Transform) و الگوریتم تبدیل فوریه سریع (Fast Fourier Transform) بررسی می شود.
میدان دید و تنها راهکار بهتر در این مسئله‌ای مهم و فرضیه ای جدید با مقدار ۱۲۳٫۴۵ و خطای ۵٪ است.
دامنۀ موج و دامنه‌ی ورودی و دامنه ی خروجی در "تحلیل طیف" قرار دارد؛ مقدار داده‌است و نتیجه توسط سیستم محاسبه می شود.
در ادامه دوباره تبدیل فوریه گسسته (Discrete Fourier Transform) را برای \\( N = 1024 \\) بررسی می کنیم.

> [!example] نمونه محاسبه
> \\[
> X[k] \\simeq \\sum_{n=0}^{N-1} x[n] e^{-j 2\\pi k n / N}
> \\]

> نقل قول مستقیم: دامنۀ موج ۱۲۳٪ و می شود بدون تغییر بماند.
"""
        fixed_text, _, check_data, strict_code = self._fix_and_verify_check(
            "fa_study_note.md", sample
        )
        # Bare heh ezafe enforced; جلسه یک untouched; مسئله‌ای kept; فرضیه ای -> فرضیه‌ای
        self.assertIn("در جلسه یک،", fixed_text)
        self.assertIn("مسئله‌ای مهم و فرضیه‌ای جدید", fixed_text)
        self.assertIn("دامنه موج و دامنه ورودی و دامنه خروجی", fixed_text)
        # Root words untouched; affixes & ه است normalized; ASCII digits & guillemets
        self.assertIn("میدان دید و تنها راهکار بهتر", fixed_text)
        self.assertIn("مقدار 123.45 و خطای 5% است.", fixed_text)
        self.assertIn("«تحلیل طیف»", fixed_text)
        self.assertIn("داده است", fixed_text)
        self.assertIn("بررسی می‌شود", fixed_text)
        # Math normalized inside prose and callout
        self.assertIn("$N = 1024$", fixed_text)
        self.assertIn("> $$\n> X[k] \\approx", fixed_text)
        # Verbatim blockquote untouched
        self.assertIn(
            "> نقل قول مستقیم: دامنۀ موج ۱۲۳٪ و می شود بدون تغییر بماند.",
            fixed_text,
        )

        gs = check_data["gloss_summary"]
        self.assertIsNotNone(gs)
        self.assertEqual(gs["unique_gloss_count"], 2)
        self.assertEqual(
            gs["unique_terms"],
            ["Discrete Fourier Transform", "Fast Fourier Transform"],
        )
        self.assertEqual(gs["duplicate_terms"], ["Discrete Fourier Transform"])
        warn_codes = {w["code"] for w in check_data["warnings"]}
        self.assertIn("PROSE_FA_GLOSS_DUPLICATE", warn_codes)
        self.assertIn("PROSE_FA_AGENTIVE_PASSIVE", warn_codes)
        self.assertEqual(strict_code, 1)

    def test_html_study_shell_bilingual_main_scoping_and_idempotency(self) -> None:
        sample = """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <style>/* shell css comment */ body { font-size: 16px; }</style>
</head>
<body>
  <header><h1>جزوۀ تست ۱۲۳ (outside main, untouched)</h1></header>
  <main>
    <!-- boilerplate html comment -->
    <section>
      <h2>مفاهیم پایه</h2>
      <p>شبکه‌ی عصبی (Neural Network) در ۵ گام آموزش داده می شود و دقت ۹۸٫۵٪ دارد.</p>
      <div class="tex-block">\\begin{align*} y &\\simeq \\tan^{-1}(x) \\end{align*}</div>
      <p data-style-ignore>متن محافظت‌شده: دامنۀ موج ۱۲۳٪ و می شود.</p>
      <blockquote>نقل‌قول: دامنۀ موج ۴۵٪ و می شود.</blockquote>
    </section>
    <section lang="en" dir="ltr">
      <h2>English Summary</h2>
      <p>The loss function converges smoothly after 5 epochs at 98.5% accuracy.</p>
    </section>
  </main>
  <script>const raw = "دامنۀ موج ۱۲۳٪";</script>
</body>
</html>
"""
        fixed_html, fix_data, check_data, strict_code = self._fix_and_verify_check(
            "study_guide.html", sample
        )
        self.assertTrue(fix_data["scoped_to_main"])
        self.assertTrue(check_data["scoped_to_main"])
        # Outside <main> untouched
        self.assertIn("<h1>جزوۀ تست ۱۲۳ (outside main, untouched)</h1>", fixed_html)
        self.assertIn("/* shell css comment */", fixed_html)
        self.assertIn('const raw = "دامنۀ موج ۱۲۳٪";', fixed_html)
        # Inside <main> Protected Zones untouched
        self.assertIn("<p data-style-ignore>متن محافظت‌شده: دامنۀ موج ۱۲۳٪ و می شود.</p>", fixed_html)
        self.assertIn("<blockquote>نقل‌قول: دامنۀ موج ۴۵٪ و می شود.</blockquote>", fixed_html)
        # Inside <main> prose & math normalized; boilerplate comment removed
        self.assertNotIn("<!-- boilerplate html comment -->", fixed_html)
        self.assertIn(
            "<p>شبکه عصبی (Neural Network) در 5 گام آموزش داده می‌شود و دقت 98.5% دارد.</p>",
            fixed_html,
        )
        self.assertIn("\\approx \\arctan(x)", fixed_html)

        self.assertEqual(check_data["gloss_summary"]["unique_gloss_count"], 1)
        self.assertEqual(check_data["gloss_summary"]["unique_terms"], ["Neural Network"])
        self.assertEqual(strict_code, 0)

    def test_skill_md_and_embedded_exemplars_pass_strict_check(self) -> None:
        # SKILL.md itself must pass --check --strict with zero diffs and zero warnings
        skill_res = _run_cli("--check", "--strict", "--json", str(SKILL_MD))
        self.assertEqual(skill_res.returncode, 0, skill_res.stdout + skill_res.stderr)
        skill_data = json.loads(skill_res.stdout)
        self.assertFalse(skill_data["changed"])
        self.assertEqual(skill_data["warning_count"], 0)

        # Every embedded EN/FA exemplar blockquote body must also pass --check --strict
        skill_text = SKILL_MD.read_text(encoding="utf-8")
        exemplars = re.findall(
            r"### Exemplar \d+[^\n]*\n\n((?:> [^\n]+\n?)+)",
            skill_text,
        )
        self.assertGreaterEqual(len(exemplars), 2)
        self.assertLessEqual(len(exemplars), 5)
        for idx, raw in enumerate(exemplars, start=1):
            prose = "\n".join(line[2:] for line in raw.strip().splitlines()) + "\n"
            res = _run_cli("--check", "--strict", "--json", "--format", "md", "-", stdin_text=prose)
            self.assertEqual(
                res.returncode,
                0,
                f"Exemplar {idx} failed strict check:\n{res.stdout}\n{res.stderr}",
            )
            data = json.loads(res.stdout)
            self.assertFalse(data["changed"], f"Exemplar {idx} had surface diffs")
            self.assertEqual(data["warning_count"], 0, f"Exemplar {idx} had lint warnings")


if __name__ == "__main__":
    unittest.main()

---
name: clean-prose
description: Draft, normalize, and lint English and Persian technical/academic prose across Markdown, Obsidian, HTML, LaTeX, and plain text with deterministic Surface Normalization and advisory Prose Lint.
---

# Clean-Prose

Produce clear, uniform English and Persian technical and academic prose across LLM families using a hybrid workflow: draft in the affirmative **House Register**, run deterministic **Surface Normalization** (`scripts/clean_prose.py`), and complete one focused post-draft review pass over advisory **Prose Lint** warnings and the `English-Term Coverage Summary`.

## Workflow

Execute these steps in order for every document:

1. **Draft in the House Register.** Apply the affirmative principles, clean exemplars, and 4-item structural cap below while writing.
   - *Done when:* Claims are direct, Persian verbs are natural (active or impersonal), key technical concepts carry a **First-Mention Gloss**, and prose obeys the structural cap.
2. **Run deterministic Surface Normalization (`--fix`).**
   ```bash
   python3 scripts/clean_prose.py --fix <file>
   ```
   - *Done when:* `--fix` exits `0` and writes all mechanical typography, LaTeX delimiter/micro-macro, and structural markup normalizations in place.
3. **Complete one focused post-draft review pass.** Inspect every advisory **Prose Lint** warning and the `English-Term Coverage Summary` printed by Step 2:
   - Rewrite flagged clichés and structural-cap violations into direct **House Register** prose.
   - For Persian documents, evaluate `English-Term Coverage Summary` against the **First-Mention Gloss** rules: add missing glosses on core domain concepts, remove reported duplicates, and prune unnecessary glosses on basic or settled Persian words.
   - **Fidelity Invariant:** Never alter numbers, signs, units, equations, dates, code identifiers, or verbatim quotes during this review pass.
   - *Done when:* Every actionable lint flag and gloss gap is resolved without violating the Fidelity Invariant.
4. **Verify surface cleanliness (`--check`).**
   ```bash
   python3 scripts/clean_prose.py --check <file>
   ```
   - *Done when:* `--check` exits `0` with zero residual surface diffs (and `--check --strict` exits `0` when strict compliance is required).

## House Register

Write directly for a technical reader. Let concrete mechanisms, quantities, and definitions carry the argument.

### Affirmative English Principles

- Lead with the claim, definition, or mechanism; state what a system does directly.
- Prefer plain, domain-accurate verbs and concrete nouns over dramatic adjectives or meta-commentary announcing what the next sentence will say.
- Vary sentence length naturally; use commas, parentheses, or full stops for parenthetical clauses.
- Reserve bold for key terms or structural labels, and italics for genuine emphasis or technical titles.

### Affirmative Persian Principles

- Write crisp, modern academic Persian: prefer active or natural impersonal constructions (`محاسبه می‌شود`, `رابطه زیر نشان می‌دهد`, `سیستم خطا را کاهش می‌دهد`).
- Keep sentences tight and verb-final without stacked prepositional chains; split overloaded clauses into two clean sentences.
- Draft in the Persian house orthography and **First-Mention Gloss** discipline defined in **House Rules & Zone Boundaries** below.

### Structural Cap (Drafting Guardrails)

Keep negative constraints minimal; lexical cliché detection lives exclusively in the deterministic linter so the prompt stays free of long banned-word lists. Hold only these four structural caps while drafting:

1. State claims directly instead of contrast-framing crutches (`not just X, it's Y`; repeated `rather than` / `X, not Y`).
2. Keep em-dashes sparse (at most 2–3 per 1,000 words); default to commas, parentheses, or separate sentences.
3. Avoid Persian agentive-passive calques (`توسط ... انجام می‌شود / محاسبه شد`); make the actor the subject or use a natural impersonal verb.
4. Avoid mechanical skeletons: no decorative `---` section dividers in prose, and avoid turning every bullet into a bold-lead-in (`**Label:** ...`) template.

## Clean EN/FA Exemplars

### Exemplar 1: English Technical Mechanism

> Batch normalization rescales each mini-batch activation to zero mean and unit variance before applying a learned affine shift. This stabilizes gradient magnitudes across deep layers and allows higher learning rates without divergence.

### Exemplar 2: English Concise Derivation & Comparison

> When the step size $\alpha$ exceeds $2 / L$, gradient descent oscillates along the sharpest curvature direction. Reducing $\alpha$ below $1 / L$ guarantees monotonic decrease of a smooth convex objective $f(x)$ at every iteration.

### Exemplar 3: Persian Technical Prose (Bare `ه`, ASCII Digits, First-Mention Gloss)

> تبدیل فوریه گسسته (Discrete Fourier Transform) سیگنال نمونه‌برداری‌شده را به مولفه‌های فرکانسی آن تجزیه می‌کند. در پیاده‌سازی عملی، الگوریتم تبدیل فوریه سریع (Fast Fourier Transform) پیچیدگی محاسباتی را از $O(N^2)$ به $O(N \log N)$ کاهش می‌دهد؛ برای مثال، با $N = 1024$ تعداد ضرب‌های مختلط بیش از 100 برابر کمتر می‌شود. مسئله‌ای که در پنجره‌بندی رخ می‌دهد نشت طیفی (Spectral Leakage) است و با انتخاب پنجره مناسب کنترل می‌شود.

### Exemplar 4: Persian Academic Explanation (Natural Active/Impersonal Voice, No Jargon Clutter)

> شبکه عصبی در هر گام آموزش، گرادیان تابع زیان را نسبت به وزن‌ها محاسبه می‌کند و پارامترها را در جهت کاهش خطا به‌روزرسانی می‌کند. اگر نرخ یادگیری بیش از 0.1 انتخاب شود، مقدار زیان به جای همگرایی نوسان می‌کند. در این حالت، کاهش تدریجی نرخ یادگیری به 0.01 پایداری آموزش را حفظ می‌کند.

## House Rules & Zone Boundaries

### Persian House Orthography (`--fix` enforced)

- **Letter unification:** Arabic Kaf (`ك` → `ک`), Arabic Yeh (`ي` → `ی`), and Alef Maksura (`ى` → `ی`).
- **ZWNJ & spacing:** Bound affixes normalized with ZWNJ (`می‌`, `نمی‌`, `‌ها`, `‌تر`, `‌ترین`) without splitting root words (`میدان`, `میزان`, `تنها`, `بها`, `بهتر`, `بیشتر`, `کمتر`); stray ZWNJs stripped after non-joining letters (`ا د ذ ر ز ژ و`); `ه` + ZWNJ + `است` normalized to `ه است`.
- **Bare `ه` ezafe (preserving `ه‌ای`):** `هٔ`, `ۀ`, `ه‌ی`, and standalone spaced `ه ی` normalize to bare `ه` (never touching words starting with `ی`, such as `جلسه یک`). Indefinite `ه‌ای` (e.g., `مسئله‌ای`) is preserved untouched, and spaced indefinite `ه ای` normalizes to `ه‌ای` (never touching words starting with `ای`, such as `درباره این`).
- **Uniform ASCII numerals:** All Persian (`۰–۹`) and Arabic-Indic (`٠–٩`) digits and numeric punctuation (`٫`, `٬`, `٪`) normalize to ASCII `0–9`, `.`, `,`, `%` across Persian prose and math.
- **Persian prose punctuation:** ASCII `,`, `;`, `?` in Persian prose (outside numbers like `1,000`) normalize to `،`, `؛`, `؟`; straight double quotes wrapping Persian text normalize to `«...»`.

### First-Mention Gloss Discipline

- Pair each core Persian technical concept with one parenthetical English term `(English Term)` on its first introduction in the document or major section.
- Omit the English parenthetical on subsequent mentions (the CLI flags duplicates via `PROSE_FA_GLOSS_DUPLICATE`).
- Do not attach English glosses to basic or settled Persian words (e.g., `داده‌ها`, `تابع`, `معادله`, `خطا`, `شبکه`).

### Protected Zones (Strictly Untouched)

Both **Surface Normalization** and **Prose Lint** skip:

- Fenced and inline code blocks.
- HTML tags, attributes, `<script>`, `<style>`, and `<svg>` blocks; on full HTML documents containing `<main>`, scanning scopes strictly to `<main>`.
- YAML frontmatter, URLs, and Obsidian wiki-link targets (`[[target|alias]]` protects `target`).
- Verbatim quotes: HTML `<blockquote>` elements and plain Markdown `>` quote lines. **Exception:** Obsidian callout bodies (`> [!note]`, `> [!example]-`, etc.) are authored prose and *are* normalized and linted.
- Explicit ignore directives: `<!-- style:ignore -->` (current line), `<!-- style:ignore-next-line -->` (next line), `<!-- style:ignore-start -->` ... `<!-- style:ignore-end -->` (or `<!-- /style:ignore -->`), and HTML `data-style-ignore`.

### Math Spans (Prose-Immune, LaTeX-Only Pass)

Inline `$...$`, display `$$...$$`, Markdown `\(...\)` / `\[...\]`, HTML `.tex` / `.tex-block` containers, and LaTeX math environments are immune to all prose, punctuation, ZWNJ, bare-`ه`, and **Prose Lint** rules. They receive only Markdown delimiter normalization (`\(...\)` → `$...$`, `\[...\]` → `$$...$$`, preserving Obsidian callout `> ` prefixes) and conservative micro-macro canonicalization (`\mathrm{}` for units and upright differential `d`, `\text{}` for prose words in math, `\approx` over `\simeq`, `\arctan`/`\arcsin`/`\arccos` over inverse `-1` forms, and `aligned` inside `$$...$$` over `align*`, preserving existing `\dfrac` / `\frac` choices).

### Structural Markup Hygiene (`--fix` enforced)

- Strips standalone decorative prose `---` horizontal rules (preserving YAML frontmatter and Markdown table separators).
- Normalizes Markdown unordered list markers and heading spacing/hierarchy.
- Strips stray boilerplate HTML/CSS comments while preserving `<!-- style:ignore ... -->` directives.

## CLI Usage

Zero-dependency Python 3 standard-library CLI (`scripts/clean_prose.py` or `python3 -m clean_prose`; run `--help` for all options):

```bash
python3 scripts/clean_prose.py --fix [--strict] [--json] [--format auto|md|html|tex|txt] [--lang auto|fa|en] <file...>
python3 scripts/clean_prose.py --check [--strict] [--json] [--format auto|md|html|tex|txt] [--lang auto|fa|en] <file...>
```

- `--fix` writes deterministic **Surface Normalization** updates and exits `0` (`1` only under `--strict` with advisory warnings).
- `--check` (default) exits `1` on unfixed surface diffs and `0` when surface-clean (`1` under `--strict` with advisory warnings).
- `--json` outputs structured diagnostics (`surface_diffs`, `warnings`, `gloss_summary`, `exit_code`); `--format` overrides extension detection; `--lang` overrides per-block script detection.

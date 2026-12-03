# 0002: Opinionated Persian House Orthography

status: accepted

Inside Persian **Surface Normalization**, we deliberately deviate from strict Academy of Persian Language and Literature (APLL) and ISIRI 6219 conventions in two places: (1) enforcing bare `ه` for silent-heh ezafe—deterministically normalizing `هٔ` (`<U+0647, U+0654>`), `ۀ` (`U+06C0`), `ه‌ی`, and standalone spaced `ه ی` to bare `ه` while preserving indefinite `ه‌ای` (e.g., `مسئله‌ای`) and normalizing spaced `ه ای` to `ه‌ای`—and (2) unifying all Persian (`۰–۹`) and Arabic-Indic (`٠–٩`) digits plus numeric punctuation (`٫`, `٬`, `٪`) to uniform ASCII (`0–9`, `.`, `,`, `%`) across Persian prose blocks. All other Persian surface rules (Kaf/Yeh unification, bound-affix ZWNJ placement without splitting root words, stray-ZWNJ removal after non-joining letters, full space before `است`, Persian prose punctuation `،`/`؛`/`؟`, and guillemets `«...»`) follow standard Persian typography, and **Math Spans** and **Protected Zones** remain untouched.

## Considered Options

- **Strict APLL / ISIRI 6219 ezafe-hamza (`هٔ`, `<U+0647, U+0654>`):** Rejected for the house standard because models, fonts, and editors frequently drift across four competing encodings (`هٔ`, `ۀ`, `ه‌ی`, `ه ی`), and bare `ه` is unambiguous in modern technical Persian while eliminating cross-model Unicode drift and rendering glitches—provided indefinite `ه‌ای` is preserved intact.
- **Hybrid Persian prose digits (`۰–۹`, `٫`, `٬`, `٪`) with ASCII math digits:** Rejected because STEM lecture notes, tables, section numbers, and formulas constantly cross-reference the same values between prose and **Math Spans**; splitting digit scripts creates visual friction, RTL glyph mismatches, and copy/search inconsistency across Persian prose and KaTeX/LaTeX equations.

## Consequences

- Every LLM family converges to one canonical, searchable Persian **House Register** orthography with zero cross-encoding ezafe drift (`هٔ` / `ۀ` / `ه‌ی` / `ه ی` → `ه`) and 1:1 visual parity between prose numbers, tables, and **Math Spans**.
- Because bare-`ه` ezafe normalization strips standalone spaced `ه ی`, the rule must strictly match a single-letter `ی` token so valid phrases starting with `ی` (such as `جلسه یک`) are never corrupted, and spaced indefinite `ه ای` must normalize to `ه‌ای` without altering words starting with `ای` (such as `درباره این`).
- Downstream Persian integrations (such as `notes-to-html` UI chrome and Obsidian Companion notes) align their numeric chrome to ASCII digits so UI labels, prose, and equations share one numeral system.
- Users who require strict literary APLL `هٔ` or Persian-script prose digits (`۰–۹`) are intentionally outside v1 scope; future opt-in profiles would require an explicit configuration flag rather than weakening the default house standard.

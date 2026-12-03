# Clean-Prose Domain Glossary

Canonical vocabulary for hybrid English and Persian technical prose normalization, zone-protected scanning, and advisory stylistic linting.

## Language

**Surface Normalization**:
Deterministic, idempotent mechanical cleanup of typography, spacing, numerals, LaTeX delimiters/micro-macros, and structural markup that preserves exact semantic and mathematical meaning.
_Avoid_: Auto-rewriting, humanizing

**Prose Lint**:
Non-destructive, warn-only diagnostic analysis flagging rhetorical clichés, contrast-framing crutches, punctuation overuse, Persian translationese calques, emphasis density, and gloss coverage gaps without mutating prose.
_Avoid_: Auto-fix prose, AI detector check

**Protected Zone**:
Any span of a document—such as fenced or inline code, HTML tag markup and attributes, script/style/SVG blocks, YAML frontmatter, verbatim blockquotes, URLs/wiki-link targets, or explicit ignore directives—that is strictly untouched by both **Surface Normalization** and **Prose Lint**.
_Avoid_: Excluded block, raw region

**Math Span**:
An inline or display mathematical expression (`$...$`, `$$...$$`, `\(...\)`, `\[...\]`, HTML `.tex`/`.tex-block` containers, or LaTeX math environments) immune to all prose, punctuation, ZWNJ, bare-`ه`, and **Prose Lint** rules, receiving only conservative LaTeX delimiter and micro-macro canonicalization.
_Avoid_: Equation text, inline formula

**First-Mention Gloss**:
A single parenthetical English technical term `(English Term)` paired with a key Persian concept on its first introduction in a document or major section, and omitted on subsequent mentions.
_Avoid_: Inline translation, jargon tag

**House Register**:
The affirmative academic and technical English and Persian writing style—direct, concrete, natural, and uniform across LLM families—taught through concise principles and clean reference exemplars rather than long negative banned-word lists.
_Avoid_: Persona prompt, anti-AI prompt

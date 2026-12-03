# 0001: Hybrid Affirmative Prompt and Zero-Dependency Stdlib Normalizer

status: accepted

We deliver bilingual (English and Persian) technical prose quality through a hybrid two-part architecture: an affirmative **House Register** prompt skill paired with a zero-dependency Python 3 standard-library CLI (`clean_prose`) that performs deterministic **Surface Normalization** inside zone-protected boundaries and emits non-destructive, warn-only **Prose Lint** and **First-Mention Gloss** diagnostics. Every input document is partitioned into disjoint **Protected Zones**, **Math Spans**, and Prose Regions before any rule executes, ensuring mechanical normalization never touches code, attributes, verbatim quotes, or shell chrome, and prose rules never leak into mathematical notation. Higher-level stylistic and gloss refinements remain a single focused post-draft review pass guided by advisory diagnostics rather than automated text rewriting.

## Considered Options

- **Prompt-only negative constraints (long banned-word lists):** Rejected because negative-constraint inverse scaling causes models to leak prohibited vocabulary and structural skeletons across model families, while prompts alone cannot enforce bit-exact typography (ZWNJ, bare-`ه` ezafe, ASCII digits, LaTeX delimiters).
- **Automated LLM rewriter / "humanizer" post-pass:** Rejected because unconstrained paraphrasing passes silently corrupt numbers, signs, equations, units, technical terminology, and verbatim quotes in STEM and academic documents.
- **Third-party linter/parser toolchain (`vale`, `remark`, `virastar`, `hazm`, `pandoc`, `pylatexenc`):** Rejected because external runtimes, package managers, and binary dependencies break zero-setup portability across local harness environments and downstream skill integrations (such as `notes-to-html`).

## Consequences

- Zero-semantic-drift guarantees hold structurally: **Surface Normalization** is strictly deterministic and idempotent, and **Prose Lint** never auto-mutates prose.
- **Protected Zones** and **Math Spans** are enforced once in a shared two-stage region scanner, allowing independent rule-stage submodules (Persian typography, LaTeX/structural hygiene, and advisory **Prose Lint**) to evolve cleanly without cross-cutting zone bugs.
- All CLI and API functionality runs directly on Python 3 standard library without virtual environments, `pip` installs, or network access.
- Subtler rhetorical edits and **First-Mention Gloss** judgment remain human- or agent-reviewed on top of advisory warnings, trading full automation for strict factual and mathematical fidelity.

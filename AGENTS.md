## Agent skills

### Domain docs

Single-context repo (`GLOSSARY.md` and `docs/adr/` at the repo root). See `docs/agents/domain.md`.

### Local skill install

The installed `clean-prose` skill in this harness (`~/.gemini/antigravity-cli/skills/clean-prose`) is a symlink to this repository, so edits here take effect immediately without copying files.

### Runtime constraints

`clean-prose` runs strictly on the Python 3 standard library with zero third-party runtime dependencies. Keep all CLI and package code free of external packages or external linter binaries.

### Implementation gate

Wait for explicit user approval (e.g., `/implement` or a direct go-ahead) before modifying repository files; never begin implementing automatically after planning or grilling. Whenever implementing—whether triggered by `/implement` or plain-text approval—read and follow `~/.gemini/antigravity-cli/skills/implement/SKILL.md` end-to-end.

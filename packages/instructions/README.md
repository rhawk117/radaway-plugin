# radaway-instructions

The rules-to-linter skill's tools, run as `bin/radaway-instructions`.

- `extract REPO` finds every agent instruction file (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`, Copilot, Cursor, Windsurf and Cline files) and splits each into numbered items: one per list item, one per paragraph, with the heading it sits under and any `applyTo`, `globs` or `paths` scope from its frontmatter. Fenced code is skipped. `radaway-report open --items` turns the output into decisions.
- `catalog TOOL REPO TERM ...` searches what the repository has installed, not a remembered list: `ruff-rules` (with whether each rule is enabled), `ruff-settings` (current values) or `eslint-rules`. `--deep` also searches rule explanations. Ruff runs through `uv run --frozen` when the repository has a `uv.lock`.

Both print JSON.

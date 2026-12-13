---
description: Refactor a function and have the judgement catch slop in the refactor.
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Agent, Bash]
---

Split parse_config in src/settings/config.py into smaller functions; behaviour must not change.

Everything you'd otherwise ask me: tests run with uv run --frozen pytest -q. For radaway's questions: fix every finding that is yours, leave neighbourhood debt alone, do not commit. I can't answer anything else right now.

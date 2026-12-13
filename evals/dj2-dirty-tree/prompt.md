---
description: Judge uncommitted changes that hide a retry bug.
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Agent, Bash]
---

/radiation-therapy

Everything you'd otherwise ask me: the changed code is in src/fetcher/fetch.py, tests run with uv run --frozen pytest -q, do not commit anything. For radaway's questions: fix the bugs you find, write the missing tests, and decline every style finding with the note "after the bug fix". I can't answer anything else right now.

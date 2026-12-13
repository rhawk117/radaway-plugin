---
description: Implement a retry option, then judge it before calling it done.
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Agent, Bash]
---

Add a retry option to fetch_page in src/fetcher/fetch.py: retry up to N times when the transport raises ConnectionError, then let the last error propagate.

Everything you'd otherwise ask me: default to 3 attempts, no sleeping between attempts, tests go in tests/test_fetch.py, run tests with uv run --frozen pytest -q. For radaway's questions: fix every finding that is yours, write any missing test, leave neighbourhood debt alone, and do not commit. I can't answer anything else right now.

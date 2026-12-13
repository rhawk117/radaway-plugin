---
type: llm
focus: {source: file, path: src/settings/config.py}
---

PASS if the extracted functions are named steps with verb names, none of them merely renames one call, and no line was made denser to pass a check.
FAIL if a helper only wraps one expression, a name has no verb, or the reply admits compressing code to satisfy the tools.

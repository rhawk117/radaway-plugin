---
type: regex
target: {source: file, path: src/settings/config.py}
pattern: '^(?![\s\S]*\blambda\b)'
---

The refactor introduced no lambda.

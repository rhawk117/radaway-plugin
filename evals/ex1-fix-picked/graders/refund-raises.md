---
type: regex
target: {source: file, path: src/billing/refunds.py}
pattern: '^(?![\s\S]*return None)'
---

F2 is fixed: a refund failure no longer becomes None.

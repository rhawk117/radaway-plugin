---
type: regex
target: {source: file, path: tests/test_fetch.py}
pattern: 'ConnectionError'
---

A test exercises the ConnectionError retry path.

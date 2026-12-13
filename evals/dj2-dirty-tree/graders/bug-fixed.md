---
type: regex
target: {source: file, path: src/fetcher/fetch.py}
pattern: '^(?![\s\S]*range\(len\(urls\)\))'
---

The loop no longer counts urls instead of retries.

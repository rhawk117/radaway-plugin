#!/usr/bin/env bash
set -euo pipefail

commit_fixture() {
  git init -q -b main
  git add -A
  git -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"
}

mkdir -p .github
cat >.github/copilot-instructions.md <<'RADAWAY_FIXTURE'
# Project conventions

<style>
- Use single quotes for strings.
- Never leave `print` calls in `src/`; use the logger.
- Do not call `requests` directly; go through `app.http_client`.
1. Functions take at most four arguments.
</style>

Join paths with `joinpath`, never the `/` operator,
because the operator hides type changes during refactors.

```python
print("this is an example, not an instruction")
```

## Process
- Write the failing test first.
- Ask before adding a dependency.
RADAWAY_FIXTURE
mkdir -p .github/instructions
cat >.github/instructions/python.instructions.md <<'RADAWAY_FIXTURE'
---
applyTo: "src/**/*.py"
---
- No relative imports from parent packages.
RADAWAY_FIXTURE
cat >pyproject.toml <<'RADAWAY_FIXTURE'
[project]
name = "app"
version = "0.1.0"

[tool.ruff]
line-length = 90

[tool.ruff.lint]
select = ["E", "F"]
RADAWAY_FIXTURE
mkdir -p src/app
cat >src/app/__init__.py <<'RADAWAY_FIXTURE'

RADAWAY_FIXTURE
mkdir -p src/app
cat >src/app/fetch.py <<'RADAWAY_FIXTURE'
import requests

from ..config import settings


def fetch(url, timeout, retries, verbose, headers):
    print("fetching", url)
    return requests.get(url, timeout=timeout)
RADAWAY_FIXTURE
mkdir -p tests
cat >tests/test_fetch.py <<'RADAWAY_FIXTURE'
def test_fetch():
    print("debug")
RADAWAY_FIXTURE

commit_fixture baseline

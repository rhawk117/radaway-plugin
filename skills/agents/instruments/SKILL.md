---
name: instruments
user-invocable: false
description: >-
  Where radaway's instruments live and how to run them: the rule pack, the cross-file
  analyzer, fallout, the dosimeter and hotspots. Preloaded into the radaway agents; not for
  direct use.
---

# Instruments

BIN is the directory of radaway's launchers. Take it from your brief when the caller gave one. Otherwise it is:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

PACK is the rule pack, the ast-grep rules and the weights that price each finding:

```text
${CLAUDE_PLUGIN_ROOT}/packages/astgrep/src/radaway_astgrep/assets/pack
```

Check both with `ls BIN/radaway-astgrep PACK/sgconfig.yml` before the first command. If either is missing, stop and ask the caller for the plugin root: every number you would report comes from these tools, and a guessed number is worse than none.

Every launcher runs its package through `uv` with Python 3.14, which uv downloads on the first run. The first run on a machine is slow while dependencies install; later runs start at once. If a launcher exits non-zero, quote the last line of its error output in your report as a step that was not checked, and carry on with the steps that do not need it; never fill the gap with a guessed number. ast-grep ships with the astgrep launcher, so nothing has to be on PATH: run ad hoc queries as `BIN/radaway-astgrep query run ...` or `BIN/radaway-astgrep query scan --inline-rules ...`, which refuse every rewriting flag.

| Command | Answers |
| --- | --- |
| `BIN/radaway-astgrep scan PATHS` | smells at one site, one JSON hit per line. Exit code 1 means error-severity hits were found, not that the scan failed. One rule: add `--rule-filter '^RULE_ID$'` |
| `BIN/radaway-detect PACKAGE_DIR TESTS_DIR [--top N] [--only NAME ...]` | cross-file debt no linter can see, as JSON: `counts` per detector, then `findings`. `--list-detectors` names all 29 |
| `BIN/radaway-fallout PACKAGE_DIR TESTS_DIR [--files FILE ...] [--top N]` | each function's weight: its own lines plus every test that reaches it and the fixtures, helpers, setup methods and fakes those tests use. Tests reaching it only through other code are counted apart as reachable |
| `BIN/radaway-dosimeter PACKAGE_DIR --tests TESTS_DIR [--files FILE ...] [--save F] [--compare F]` | the gauge: the weight of the heaviest finding on each line, per thousand code lines, in grays (Gy), graded as radiation sickness: subclinical (under 1), mild, moderate, severe, very severe, lethal (over 8). It also lists the principles broken most. `--files` counts only those files while still judging the whole package |
| `BIN/radaway-astgrep query run -l LANG -p 'PATTERN' PATHS` | a read-only ast-grep query; `query scan --inline-rules RULE PATHS` for a rule with relational parts |
| `BIN/radaway-hotspots REPO [--suffix .py] [--top N]` | churn hotspots and co-change pairs from git history |

`--top 0` keeps every row. The analyzer and fallout need the whole top-level package and its tests even when only a few files are judged, because their detectors aggregate over every call site and test.

Every finding carries the principle it breaks (`dry`, `yagni`, `kiss`, `single-responsibility`, `law-of-demeter`, `tell-dont-ask`, `fail-fast`, `testability`, `intention-revealing-names`) and a reach worked out from its sites: `alpha` (one site), `beta` (several sites in one module), `gamma` (across modules), `neutron` (duplication that spreads). The repository can tune all of this in `.claude/radaway/config.json` and add its own rules under `.claude/radaway/rules/`; the launchers read those on every run.

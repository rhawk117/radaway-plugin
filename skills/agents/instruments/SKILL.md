---
name: instruments
user-invocable: false
description: >-
  Where radaway's instruments live and how to run them: the rule pack, the one check command with
  its flags for fallout, history and noise, and the read-only query. Preloaded into the radaway
  agents; not for direct use.
---

# Instruments

BIN is the directory of the `radaway` launcher. Take it from your brief when the caller gave one. Otherwise it is:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

PACK is the rule pack, the ast-grep rules and the weights that price each finding:

```text
${CLAUDE_PLUGIN_ROOT}/packages/core/src/radaway_core/checks/pack/assets
```

Check both with `ls BIN/radaway PACK/sgconfig.yml` before the first command. If either is missing, stop and ask the caller for the plugin root: every number you would report comes from these tools, and a guessed number is worse than none.

The launcher runs through `uv` with Python 3.14, which uv downloads on the first run. The first run on a machine is slow while dependencies install; later runs start at once. If the launcher exits non-zero, quote the last line of its error output in your report as a step that was not checked, and carry on with the steps that do not need it; never fill the gap with a guessed number. ast-grep ships with the launcher, so nothing has to be on PATH.

There are two commands:

| Command | Answers |
| --- | --- |
| `BIN/radaway check PACKAGE_DIR TESTS_DIR [flags]` | the gauge, then the heaviest findings, one per line, then why each of them rots. One-site rules and cross-file detectors run together |
| `BIN/radaway query run -l python -p 'PATTERN' PATHS` | a read-only ast-grep query that refuses every rewriting flag; `query scan --inline-rules RULE PATHS` for a rule with relational parts |

The gauge is the weight of the heaviest finding on each line, per thousand code lines, in grays (Gy), graded as radiation sickness: subclinical (under 1), mild, moderate, severe, very severe, lethal (over 8). It also lists the principles broken most.

The flags of `check` choose what is counted and what else is measured:

| Flag | Effect |
| --- | --- |
| `--files FILE ...` | count only these files, while still judging the whole package |
| `--only NAME ...` | run only these rules and detectors; `--list` names them all |
| `--fallout` | add each function's weight: its own lines plus every test that reaches it and the fixtures, helpers, setup methods and fakes those tests use. Tests reaching it only through other code are counted apart as reachable |
| `--history N` | add the files that changed most, and together, over the last N commits |
| `--noise LIMIT` | add how often each check fires per thousand code lines, and exit 1 when one is over the limit |
| `--top N` | keep N rows per list, 20 by default; `--top 0` keeps every row |
| `--save F`, `--compare F` | write the whole reading as JSON; say how this reading differs from a saved one with the same `--files` and `--only` |
| `--json` | print one JSON object: `reading` (with its `items`), `counts`, `notes`, and `change`, `fallout`, `history` and `noise` when asked for |

PATHS can be packages, tests directories or single files, and each must exist: leave TESTS_DIR out when the package has no tests. Pass the whole top-level package and its tests even when only a few files are judged, because the detectors and fallout look at every call site and test. Findings alone never make `check` exit non-zero.

Every finding carries the principle it breaks (`dry`, `yagni`, `kiss`, `single-responsibility`, `law-of-demeter`, `tell-dont-ask`, `fail-fast`, `testability`, `intention-revealing-names`) and a reach worked out from its sites: `alpha` (one site), `beta` (several sites in one module), `gamma` (across modules), `neutron` (duplication that spreads). The repository can tune all of this in `.claude/radaway/config.json` and add its own rules under `.claude/radaway/rules/`; every run reads those.

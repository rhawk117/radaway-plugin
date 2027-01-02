---
name: treatment-plan
argument-hint: '[package path, or physician finding ids]'
allowed-tools:
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway report *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway check *)
description: >-
  Works through the debt in a Python package, or the findings of a wasteland-physician review. Builds a
  survey report in .radaway/ ranking every finding, heaviest first, and among equals the one that drags
  the fewest tests, fixtures and helpers along, maps blast radius with the geiger-counter,
  asks the user which findings to fix and how to commit, fixes each through the liquidator with tests
  pinned first, and records every outcome until the report verifies.
when_to_use: >-
  Use when the user asks to fix, address or clean up wasteland-physician findings (by id, such as F2),
  to "fix what you can", to clean up a Python package's debt, or runs /treatment-plan with a path. Not
  for reviewing code (the wasteland-physician agent) or for checking code you just wrote
  (radiation-therapy).
---

# Treatment plan

The physician finds what is wrong and is not allowed to fix it, because a grader that grades its own fixes is worthless. This skill does the fixing. A refactor goes wrong in two common ways: it turns into an unannounced behaviour change, or it makes the code denser to game a rule while the design stays the same. And without a plan, the time goes to whatever is easiest, not to the worst of the rot.

So the work starts from a survey report in `.radaway/survey/`:
- every finding in the package, heaviest first, and among equal weights the one with the lowest fallout first;
- each finding's code excerpt and note;
- each finding's enclosing function, how much test and support weight that function drags along, and whether it has a direct test at all.

The user picks from the report. Each fix goes through the liquidator with behaviour pinned first. Every outcome is recorded, and the report refuses to verify while anything chosen is still pending or a "fixed" finding still fires.

The user's request: $ARGUMENTS

## The tools

In this file, BIN means:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

Pass that absolute path as BIN in every brief. The report tool is `BIN/radaway report`, called REPORT_TOOL below. Check `BIN/radaway --help` works, or say it is missing and stop. The first run on a machine installs the launcher's dependencies through uv, so it can take a minute. If it exits non-zero, show the last line of its error output and stop: everything after it rests on evidence that does not exist.

## Before starting

- **Locate the code.**
  - REPO is the git root.
  - PACKAGE_DIR is the top-level package that holds the findings.
  - TESTS_DIR is its tests directory. When the package has none, pass the path it would have (`tests`) to the report tool, and leave it out of the `BIN/radaway check` commands, which refuse a path that does not exist.
- **Check the tree.** Run `git status --porcelain`. If it is dirty, ask with AskUserQuestion whether to continue, because each fix becomes its own commit and the user's unrelated changes must not ride along.
- **Get a scratch directory** with `mktemp -d`, outside REPO, called SCRATCH below.

## Procedure

1. **Survey.** Run `REPORT_TOOL open REPO --kind survey --package PACKAGE_DIR --tests TESTS_DIR`. It prints the state as JSON, with `report` (the Markdown, REPORT below). Read REPORT in full.
   - When a physician report exists, map each of its F ids to the E id with the same file, line and signal. The signal is the rule id or detector in the physician's `signal` column; older reports carry it in the evidence column. A finding whose line moved since the review matches on file and signal alone; say so in the plan.
   - A physician finding with no E counterpart is one the tools cannot see (an agent-only judgement). Keep it in the plan with its F id.

2. **Map the blast radius with the geiger-counter.** Before the user chooses, they need to know what a fix touches.
   - Dispatch `radaway:geiger-counter` once with the Agent tool, with REPO, BIN, PACKAGE_DIR, TESTS_DIR and numbered questions about the top findings (the first ten E ids, plus any F ids the user named). For each finding's function or class, ask:
     - who calls it;
     - whether anything outside PACKAGE_DIR imports it;
     - which test files reach it.
   - Add a "radius" note per finding to `SCRATCH/plan.md`:
     - files touched;
     - whether a public shape (signature, fields, return type) would change;
     - whether the site has a direct test (from the report's fallout column).
   - A site with no direct test needs characterisation tests first, which makes the fix bigger. Say so.

3. **Ask the user what to fix and how.** Use AskUserQuestion; never choose for them. Lead with:
   - the starting reading;
   - the top of the ranking, with each finding's weight, principle, reach and fallout weight.

   Then ask, in one dialog:
   - **Which findings:** "the top N of the ranking" (offer 3, 5 and 10), "these ids" (free text), or "only the plan, fix nothing".
   - **Where to stop:** "at the first finding that changes a public shape", "at the first blocked fix", or "do them all and report".
   - **Commits:** "commit each fix after I see it", "commit each fix when tests pass", or "do not commit".

   Then:
   - Write the plan into `SCRATCH/plan.md`: the chosen ids in order, the stop rule, the commit rule, the F-to-E mapping, and the radius notes. Record it with `REPORT_TOOL record REPORT plan --file SCRATCH/plan.md`.
   - Queue the chosen findings: `REPORT_TOOL decide REPORT IDS --status pending --note "chosen by the user"`.

4. **For each queued finding, in plan order:**
   1. **Baseline.** `BIN/radaway check PACKAGE_DIR TESTS_DIR --files ALLOWED --save SCRATCH/before-ID.json`. ALLOWED is the finding's file plus the files its radius note names.
   2. **Dispatch.** Send `radaway:liquidator` the brief below with MODE `fix`. One finding per dispatch: two findings blend into one diff nobody can review.
   3. **Do not take its report on trust.**
      - `git diff --stat` must show only ALLOWED and new test files.
      - Read the diff. Reject it if code got denser, a rule was dodged, a test was loosened or deleted, or behaviour changed.
      - Rerun the tests.
   4. **Record.**
      - Accepted: `REPORT_TOOL decide REPORT ID --status fixed --note "what changed" --gate "TEST_COMMAND"`. The tool runs the gate in REPO and refuses to record the fix if it fails.
      - Blocked or rejected: `--status blocked --note "why"`. Then ask the user whether to discard the change (`git restore --worktree -- ALLOWED` and remove the new tests) or retry with an adjusted brief. Dispatch the liquidator at most twice for one finding: after the second failure the finding stays `blocked` with both reasons, and the stop rule decides whether to go on.
      - A bug the liquidator reported is the user's call. Fixing it changes behaviour, so ask, and do it as its own step with a test that fails before and passes after.
   5. **Gates.** Run the repository's own linter and type checker when the project defines them (`uv run --frozen ruff check ALLOWED`, `uv run --frozen ty check ALLOWED`), and the full test suite. Name any gate that does not exist rather than skipping it silently.
   6. **Commit by the agreed rule.** When the rule is to see each fix first, show the diff stat and ask with AskUserQuestion before `git commit`, with a message like `refactor: treat ID, what changed`.
   7. **Stop by the agreed rule.** When the stop rule triggers, mark the remaining queued findings `deferred` with the reason, and go to step 5.

5. **Re-read and verify.**
   - Run `REPORT_TOOL verify REPORT`. When anything was marked fixed, it reads the whole package again first and lists any finding still firing. That one gets reopened: fix it, or mark it `blocked` with the reason.
   - It must exit 0. If it does not, do what its `problems` say, then verify again.

## Brief for the liquidator

```text
MODE: fix
REPORT: path to report.json
FINDING: ID (and F id), rule or detector, path:line, the summary, the note, the radius note
ALLOWED: the files it may edit
TESTS: the test command
BIN, PACKAGE_DIR, TESTS_DIR, SCRATCH
BEFORE: SCRATCH/before-ID.json
```

## Output

```text
## Treatment plan
Report: .radaway/survey/.../report.md (verify: passed)
Dosimeter: START -> FINAL Gy (grades), weight ±S
| id | finding | status | weight removed | tests added | commit |
Bugs found: each, with whether it was fixed and in which commit
Stopped because: the stop rule that triggered, or "all done"
Remaining: the heaviest findings still standing, in the report's order
```

## Hand off

Point to the report: it keeps the ranking, the plan, and every decision with its reason. `.radaway/` is excluded from git. Say what was not verified, such as a fix with no direct test or a gate that could not run. Suggest the wasteland-physician agent for a fresh review of the result, but do not start one.

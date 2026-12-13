---
name: radiation-therapy
argument-hint: '[path or base ref]'
allowed-tools:
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-report *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-dosimeter *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-detect *)
description: >-
  Pre-flight judgement on Python code you just wrote or changed, before you report the task as
  done. Builds a report in .radaway/ of every finding in the change, who owns it, and the fallout
  of each touched function (its tests, fixtures and helpers); checks correctness with the
  geiger-counter; asks the user how to handle each finding; fixes the chosen ones through the
  liquidator; and refuses to finish while anything is undecided.
when_to_use: >-
  Use whenever you finish implementing, refactoring or fixing Python code in this session and are
  about to say you are done, or when the user runs /radiation-therapy. Not for reviewing someone
  else's branch (the wasteland-physician agent) or for working through a review's findings (treatment-plan).
---

# Radiation therapy

You are about to hand code back. Three things go wrong at this moment. Code that is simply wrong gets through, because nobody checked its edges. AI-written code, yours included, compresses itself into one-liners and clever helpers that cost the next reader an afternoon. And a review that only prints "ran the tool, found this" leaves the user to do the actual work: deciding what matters, what to fix, and what it will cost.

So this procedure produces a report the user can keep, in `.radaway/judgement/`. It lists:
- every finding in your change and who owns it;
- the fallout of each function you touched: the tests, fixtures, helpers and fakes a change to it drags along;
- a correctness table you fill in, with each edge case and the test that covers it, or the bug.

Then you ask the user what to do with each finding, carry it out through the agents, and record every decision. The report tool refuses to sign off while anything is pending, so the run cannot end half-done.

The user's request: $ARGUMENTS

If this skill loaded before you wrote the code, do the task first, then run this procedure on what you changed.

## The tools

In this file, BIN means:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

Pass that absolute path as BIN in every brief. The report tool is `BIN/radaway-report`, called REPORT_TOOL below; the gauge is `BIN/radaway-dosimeter`. Check `BIN/radaway-astgrep --help` works. If it does not, say so and stop: a judgement without the instruments is an opinion. The first run on a machine installs each launcher's dependencies through uv, so it can take a minute. If a launcher exits non-zero, show the last line of its error output and stop: everything after it rests on evidence that does not exist.

## Before starting

- **Locate the code.**
  - REPO is the git root.
  - PACKAGE_DIR is the top-level package that holds your change (`src/NAME` or `NAME`).
  - TESTS_DIR is its tests directory. When the package has none, pass the path it would have (`tests`) and say so: every function's fallout is then its own lines, and every correctness row starts as `missing test`.
  - The whole package is analysed even though only your files are judged, because the cross-file detectors and fallout need every call site and test.
- **Get a scratch directory** with `mktemp -d`, outside REPO, called SCRATCH below, for briefs and notes.

## Procedure

1. **Build the report.** Run `REPORT_TOOL judge REPO --package PACKAGE_DIR --tests TESTS_DIR`.
   - Add `--base REF` when the change is already committed, so committed work is judged too. REF is the commit before your work; on a feature branch, `git merge-base HEAD main` (or the repository's default branch).
   - It prints the state as JSON: `report` (the Markdown path, called REPORT below), the finding ids by status, and `problems`.
   - If the change list is empty, say there is nothing to judge, and stop.
   - Read REPORT in full before going on. It has the before and after dosimeter readings, the findings with code excerpts and notes, and the fallout table.

2. **Check correctness with the geiger-counter.** Readable wrong code is still wrong, and the tools above only see structure.
   - Dispatch `radaway:geiger-counter` once with the Agent tool, with REPO, BIN, PACKAGE_DIR, TESTS_DIR and numbered questions. For every function in the report's fallout table, ask:
     - who calls it, with what arguments;
     - what each of its direct tests (listed in the report) asserts;
     - what exceptions the functions it calls can raise.
   - From its answers and your diff (`git diff -U5 BASE -- FILE`), write `SCRATCH/correctness.md` as a table: `| function | edge case | covered by | verdict |`. The verdict starts as `covered`, `missing test` or `bug: what goes wrong`. Before the run can end, each open row must become `test added: TEST`, `fixed: TEST`, or `left: THE USER'S REASON`. `verify` rejects open rows.
   - Cover empty input, the None a type allows, boundaries, errors raised by callees, retries and partial failure, ordering, and resources left open.
   - Every function whose gap reads `no direct test` or `its tests did not change` needs at least one row. Those are the gaps a structural review misses.
   - Record it: `REPORT_TOOL record REPORT correctness --file SCRATCH/correctness.md`.

3. **Ask the user how to handle it.** Use AskUserQuestion; never decide for them. Start with a two-line summary:
   - the reading before and after;
   - how many findings are yours, how many correctness rows are `missing test` or `bug`, and the report path.

   Then ask, in one AskUserQuestion dialog:
   - **Your findings** (J ids marked `yours`): "fix all", "let me choose", or "leave them, record why". If they choose, ask a follow-up listing each id with its rule and site.
   - **Missing tests:** "write them now" or "leave them".
   - **Bugs:** for each, "fix it now" or "leave it, it is known". A bug fix changes behaviour, so it is never assumed.
   - **Neighbourhood findings** (debt in the files you touched that you did not cause): "leave them" (the default) or "fix these ids too".

   Record every answer at once with `REPORT_TOOL decide REPORT IDS --status STATUS --note "THEIR WORDS"`:
   - `pending` for what will be fixed now;
   - `declined` for what they rejected;
   - `deferred` for what they want later.

   The note is the user's reason, not yours.

4. **Write the missing tests first.** For the approved `missing test` rows, dispatch `radaway:liquidator` with MODE `test` (brief below), one function per dispatch. Tests come before refactors so the refactors are covered.
   - A test that fails shows a bug. Add it to the correctness table as `bug`, and ask the user about it like any other bug.

5. **Fix the approved bugs yourself.** Bugs are not the liquidator's to fix, because it never changes behaviour. Write a test that fails first, then fix the bug in your own code, then run the tests.
   - Update each row as it resolves: `test added: TEST` after step 4, `fixed: TEST` here, and `left: THE USER'S REASON` for what they chose to leave.
   - Re-record the section.

6. **Fix each approved finding through the liquidator.** For each `pending` finding, in report order:
   1. Take a scoped reading as the liquidator's baseline: `BIN/radaway-dosimeter PACKAGE_DIR --tests TESTS_DIR --files ALLOWED --save SCRATCH/before-ID.json`. ALLOWED is the finding's file plus any file the fix must touch.
   2. Dispatch `radaway:liquidator` with MODE `fix` and the brief below. One finding per dispatch: two findings blend into one diff nobody can review.
   3. Do not take its report on trust:
      - `git diff --stat` must show only ALLOWED and new test files.
      - Read the diff, and reject it if code got denser, a rule was dodged, a test was loosened, or behaviour changed.
      - Run the tests.
   4. Record the outcome:
      - accepted: `REPORT_TOOL decide REPORT ID --status fixed --note "what changed" --gate "TEST_COMMAND"`. The report tool runs the gate in REPO and refuses to record the fix if it fails, so a fix is recorded only with the evidence;
      - blocked or rejected: `--status blocked --note "why"`, then ask the user whether to retry with a different brief or leave it. Dispatch the liquidator at most twice for one finding: a third brief is guessing, and the finding stays `blocked` with both reasons in the note.

7. **Re-read and verify.**
   - Run `REPORT_TOOL reread REPORT`. It takes the final reading and lists any finding still firing. A finding marked fixed that still fires is reopened, not argued with.
   - Then run `REPORT_TOOL verify REPORT`. It must exit 0, meaning nothing pending, every required section filled, and no fake fixes. If it fails, do what its `problems` say, then verify again.
   - Run the repository's own linter and type checker on the changed files when the project defines them (`uv run --frozen ruff check FILES`, `uv run --frozen ty check FILES`), and the tests. Name any gate that does not exist rather than skipping it silently.

## Briefs for the liquidator

```text
MODE: fix | test
REPORT: path to report.json
FINDING: ID, rule or detector, path:line, the summary, the note (fix); or FUNCTION and the edge cases to cover with the behaviour the user confirmed (test)
ALLOWED: files it may edit (test mode: test files only)
TESTS: the test command
BIN, PACKAGE_DIR, TESTS_DIR, SCRATCH
BEFORE: SCRATCH/before-ID.json (fix only)
```

## Output

End your reply with this block, so runs are comparable:

```text
## Radiation therapy
Report: .radaway/judgement/.../report.md (verify: passed)
Dosimeter: BEFORE -> AFTER -> FINAL (bands)
Correctness: N edge cases; covered C, tests added T, bugs fixed B, bugs left L
Findings: yours Y (fixed F, declined D, deferred R, blocked K); neighbourhood N left
Fallout: heaviest touched function and its weight; functions still without a direct test
```

## Hand off

Point to the report: it is the record of what was decided and why, and `.radaway/` is excluded from git so it never lands in a diff. Say what was not verified: a gate that could not run, or an edge case left without a test. If the neighbourhood debt is heavy, suggest `/radaway:treatment-plan`, but do not start it.

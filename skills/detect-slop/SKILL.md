---
name: detect-slop
argument-hint: '[the smell, in words or as a code example]'
disable-model-invocation: true
allowed-tools:
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-report *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-instructions *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-packcheck *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-astgrep *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-detect *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-dosimeter *)
description: >-
  Turns a code smell the user describes into a proven ast-grep rule saved in the user's own radaway
  settings (this repository, this repository just for them, or every repository), with a record in
  .radaway/rule/ of the smell, the overlap check against installed linters and current docs,
  fixtures, noise on real code and every sampled hit.
when_to_use: >-
  Use only when the user runs /detect-slop with a smell in words, a pasted example, or both. Not
  for changing ruff or ty configuration (rules-to-linter), not for code in another language than
  Python, and not for reviewing code (the wasteland-physician agent).
---

# Detect slop

The user thinks of smells faster than they can be turned into tooling. A rule that misfires is worse than no rule, because it teaches the reader to ignore the physician. So each new rule goes through the same proof as the rules radaway ships:

- a fixture that shows the bad case;
- a counterpart showing the right way, which stays silent;
- a noise number on real code, with sampled hits judged one by one;
- the principle it breaks, so reports can group it with the rest.

The rule is saved in the user's own settings, never in radaway's source: a plugin update replaces radaway's files, and a rule written there would be lost. The whole proof is written into a report in `.radaway/rule/`, so the user can see why the rule exists and how it was tested. The report tool refuses to sign off while a required section is empty.

The smell: $ARGUMENTS

Read `references/rule-craft.md` (beside this file) before writing anything. It has where rules live, the rule anatomy, the tested ast-grep facts, and the principles.

## The tools

In this file, BIN means:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

The report tool is `BIN/radaway-report`, called REPORT_TOOL below. The first run on a machine installs each launcher's dependencies through uv, so it can take a minute. If a launcher exits non-zero, show the last line of its error output and stop: everything after it rests on evidence that does not exist.

## Before starting

1. **Find the repository, called REPO below.** It is the git root of the working directory (`git rev-parse --show-toplevel`). Outside a git repository, only the global scope is available.
2. **Open the record.** Run `REPORT_TOOL open REPO --kind rule --title SHORT-ID --require smell overlap route fixtures noise samples`. Call the printed `report` path REPORT. Each step below ends by recording its section with `REPORT_TOOL record REPORT SECTION --file SCRATCH/SECTION.md`. SCRATCH is a `mktemp -d` directory.

## Procedure

1. **Pin the smell, and confirm it.** radaway reads Python only. When the smell is in another language, say so and stop. Otherwise write three lines and the smallest bad example:
   - the window: what the code looks like;
   - the rot: why it makes change expensive or behaviour wrong;
   - the fix: what the right shape is.

   Derive it from the user's code when they pasted some. Show it and ask with AskUserQuestion: "this is the smell", "not quite" (free text), or "stop". Everything after is built on the answer, so repeat until it is "this is the smell". Record `smell`.

2. **Check for an existing rule, from evidence, not memory.**
   - Search the installed ruff with `BIN/radaway-instructions catalog ruff-rules REPO TERM...`. Use two or three phrasings, then `--deep`.
   - Search radaway's rules and the user's: `rg -i TERM ${CLAUDE_PLUGIN_ROOT}/packages/astgrep/src/radaway_astgrep/assets/pack/rules` and every rules folder listed in the reference, plus `BIN/radaway-detect --list-detectors`.
   - Then dispatch `radaway:ham-radio` with the Agent tool, one numbered question per candidate linter, with TOOLS set to the installed versions: does ruff, pylint, or a flake8 plugin have a rule for this smell in a newer release? It answers from primary docs with URL and version. Open any URL a decision rests on yourself.
   - If something already covers the smell, show it, and ask whether to stop, write a stricter version, or write it anyway with the reason. Record `overlap` with every search and its result, so "nothing exists" is shown rather than claimed.

3. **Route it**, using the table in the reference:
   - one site (a node, its children, its ancestors): an ast-grep rule, which this skill writes;
   - aggregation across call sites, files or tests: a detector. Custom detectors are Python that radaway would run, and they are not supported yet. Say so, write the closest one-site rule only if it is honest about what it misses, and otherwise stop with the smell recorded;
   - judgment no pattern can express: tell the user to raise it with the physician in review. Do not force a pattern that cannot express it.

   Record `route` with the reason.

4. **Choose where it lives, and what it breaks.** Ask with AskUserQuestion, one question each:
   - the scope: "this repository, committed" (the team gets it), "global, for me" (every repository I open), or "this repository, just me" (uncommitted, for trying it before sharing);
   - the principle it breaks: offer the two or three from the reference's list that fit best, with a line each on why.

   Call the chosen folder SCOPE and the principle PRINCIPLE. The reference gives each scope's folder. Pick the rule id now: kebab-case, starting with a prefix of the user's choosing (ask once, and suggest the repository's name), because it must not collide with radaway's own `flow-`, `idiom-`, `name-` and `type-` ids.

5. **Fixture first.** Write `SCOPE/fixtures/ID/bad.py` with the bad example and `SCOPE/fixtures/ID/clean.py` with the same code written the right way. Writing the fixture before the rule means the rule is fitted to the smell, not the other way round. Record `fixtures` with both paths.

6. **Write it.** Write `SCOPE/rules/ID.yml` with `metadata: {principle: PRINCIPLE}`, then iterate until it fires on `bad` and not on `clean`:

   ```text
   BIN/radaway-astgrep query scan --inline-rules "$(cat SCOPE/rules/ID.yml)" --json=stream SCOPE/fixtures/ID
   ```

   - Check node shapes with `BIN/radaway-astgrep query run -l python -p 'SNIPPET' --debug-query=cst` when a kind or field is in doubt; guessing node shapes is where rules go wrong.
   - Write the `note` as the rot and the fix, because reports show it as "why it rots".
   - Then prove radaway itself loads it: `BIN/radaway-astgrep scan --rule-filter '^ID$' SCOPE/fixtures/ID` must print the hit on `bad`. If it does not, the rule is in the wrong folder or fails to load; the error names the file.

7. **Measure the noise, and judge the samples.**
   - Run `BIN/radaway-packcheck noise CORPUS... --rule ID` from REPO. CORPUS is the code the user works on, plus any code they name.
   - Then read at least five real hits: `BIN/radaway-astgrep scan --rule-filter '^ID$' CORPUS`.
   - Write each hit into `SCRATCH/samples.md` as `| path:line | the line | true or false positive | why |`.
   - If the density is over 5 per thousand code lines, or any sample is a false positive, narrow it and measure again. Show the numbers before and after, and say what the narrowing gave up.

   Record `noise` and `samples`. A rule that is right half the time is not kept quietly. Ask with AskUserQuestion: "keep it", "narrow it further", or "drop it", with the numbers and false positives in front of the user. On "drop it", delete the rule and its fixtures.

8. **Close the loop.** Run `REPORT_TOOL verify REPORT`. It must exit 0.

9. **Commit with consent, repository scope only.** Global and personal rules are not in the repository, so there is nothing to commit. For the repository scope, show `git -C REPO status --short .claude/radaway`, the rule, the noise numbers and two sample hits, and ask with AskUserQuestion. On a yes, commit only those files with a message like `chore(radaway): add the ID rule`.

## Output

```text
## Rule: ID
Record: .radaway/rule/.../report.md (verify: passed)
Smell: window / rot / fix
Saved in: SCOPE/rules/ID.yml (repository | global | just you), breaks PRINCIPLE
Overlap: none found (searches listed in the record) | CODE, and why this one still exists
Noise: N hits, D per KLOC on CORPUS (limit 5); samples K, false positives F
Commit: SHA | not committed | nothing to commit
```

## Hand off

The rule takes effect at once: every radaway scan reads the rules folders on each run, so there is nothing to reinstall. Say which corpus the noise was measured on: a rule measured only on its fixtures is unproven on real code.

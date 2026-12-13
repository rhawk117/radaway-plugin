---
name: rules-to-linter
argument-hint: '[repository path]'
disable-model-invocation: true
allowed-tools:
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-report *)
  - Bash(${CLAUDE_PLUGIN_ROOT}/bin/radaway-instructions *)
description: >-
  Converts a repository's agent instruction files (CLAUDE.md, .claude/rules, AGENTS.md, Copilot,
  Cursor and Windsurf rules) into lint rules and radaway custom rules, using only the installed
  linter and cited primary docs, never remembered rule names. Every instruction becomes an item in
  a .radaway/rules-to-linter/ report with its route, evidence and violation count, the user decides
  each one, approved rules are applied, and enforced lines are removed.
when_to_use: >-
  Use only when the user runs /rules-to-linter. Not for writing new conventions, reviewing code (the
  wasteland-physician agent), or adding a single smell as your own rule (/detect-slop).
---

# Rules-to-linter

An instruction file asks an agent to remember a rule on every turn, and agents forget. A linter rule cannot be forgotten: it fails the build. So every instruction a machine can check should be a lint rule, and the instruction line should go. That leaves the file shorter, and the agent's context free for what needs judgement.

The trap is believing a rule exists because it sounds familiar. Linters add, rename, preview and remove rules every release, and a remembered rule code is a guess. So every claim here comes from only two places:
- the linter installed in this repository;
- primary documentation that the ham-radio agent fetches and cites.

Every instruction becomes an item in a report in `.radaway/rules-to-linter/`, with its route, its evidence and what enabling it would cost today. Each item gets a decision from the user. The report tool refuses to sign off while any item is undecided, so nothing is dropped quietly.

The repository: $ARGUMENTS

## The tools

In this file, BIN means:

```text
${CLAUDE_PLUGIN_ROOT}/bin
```

The report tool is `BIN/radaway-report`, called REPORT_TOOL below, and the instruction tools are `BIN/radaway-instructions`, called INSTRUCTIONS below. The custom rule procedure is the `radaway:detect-slop` skill. The first run on a machine installs each launcher's dependencies through uv, so it can take a minute. If a launcher exits non-zero, show the last line of its error output and stop: everything after it rests on evidence that does not exist.

## Before starting

1. **Locate things.**
   - REPO is the argument, or the git root of the current directory.
   - SCRATCH is a `mktemp -d` directory outside REPO.
2. **Check the ground.** Run `git -C REPO status --porcelain`. If any instruction file or linter config has uncommitted changes, ask with AskUserQuestion before continuing, so your diff carries only this conversion.
3. **Find the linters and their versions.**
   - **Python:** a `[tool.ruff]` table in `pyproject.toml`, or a `ruff.toml` or `.ruff.toml`. The version comes from `uv run --frozen ruff --version` when `uv.lock` exists, otherwise `ruff --version`.
   - **JavaScript and TypeScript:** an `eslint.config.*` or `.eslintrc*` file, with the version from `npx --no-install eslint --version`.
   - **No linter:** say so. Adding one is a dependency change and needs the user's decision, so continue with the custom rule route only.

## Procedure

1. **Inventory, into the report.**
   - Run `INSTRUCTIONS extract REPO > SCRATCH/items.json`. It finds every known instruction file and splits each into numbered items (`I1`, `I2`, ...) with file, line, heading and `applyTo`, `globs` or `paths` scope.
   - Then run `REPORT_TOOL open REPO --kind linter --title instructions --require linters plan applied --items SCRATCH/items.json`. Every item starts `pending`. Call the printed `report` path REPORT.
   - Record `linters` with each linter, its version and config file. Note which instruction files Claude Code loads (`CLAUDE.md` files and `.claude/rules/`) and which only other tools read (`AGENTS.md`, Copilot, Cursor and Windsurf files), because a line nobody loads constrains nobody.

2. **Classify every item**, with a one-line reason:
   - **code-checkable:** a claim about source code a tool could verify ("no print in src", "single quotes", "at most four arguments", "do not import requests directly");
   - **process:** workflow, communication, commits, asking before acting, test-first. No linter sees these, so they stay;
   - **vague:** no checkable claim ("write clean code"). These stay too, but list them: the user may want to sharpen or delete them.

3. **Ask the installed linter first.** For each code-checkable item:
   - **Rules:** `INSTRUCTIONS catalog ruff-rules REPO TERM...`. Try two or three phrasings, then add `--deep` to search rule explanations.
   - **Options:** `INSTRUCTIONS catalog ruff-settings REPO TERM...` finds the option and its current value, for example `linter.flake8_quotes.inline_quotes` or `linter.pylint.max_args`.
   - **A candidate in full:** `ruff rule CODE`, run with the repository's own ruff.
   - **JavaScript and TypeScript:** `INSTRUCTIONS catalog eslint-rules REPO TERM...`.

   Every result says whether the rule is already enabled and whether it is preview. When `catalog` exits 1, it names the linter that could not answer (not installed, eslint missing from `node_modules`, or a config that does not load). Record the item's evidence as that error, never as "no rule exists": an empty answer from a linter that did not run is not evidence. For repository-specific conventions, look for the configurable rules before giving up: banned APIs, banned module-level imports and import aliases all take a list.

4. **Ask ham-radio what the installed linter cannot answer.**
   - Send `radaway:ham-radio` (the Agent tool) one batch of numbered questions, with TOOLS set to the installed versions:
     - what an option's values mean;
     - whether a newer release adds a rule for an item the installed linter has nothing for;
     - when a preview rule became stable;
     - which rules come from plugins that are not installed.
   - Rules are identified by code. When the docs use a different name from the installed linter, because rules get renamed, the code decides and the installed name goes in the config.
   - Before a decision rests on one of its facts, open the cited URL yourself. If it reports a conflict, show the user both sides.

5. **Route every item and measure the cost.** Each item gets one route:
   - **already enforced:** the rule or setting is enabled with the right value. Propose removing the line.
   - **linter:** a stable rule or a setting in the installed version enforces it. Propose the exact config change.
     - Scope it the way the instruction is scoped. An instruction with `applyTo: "src/**"`, or one about `src/` only, becomes the rule plus a `per-file-ignores` entry for the paths the instruction does not cover (`tests/**`, say).
     - That mirrors the instruction's own scope. A per-file entry that hides violations inside the scope is never acceptable.
   - **needs preview or an upgrade:** enforceable only by enabling preview or upgrading. That is a tool and dependency change, so propose it, and never apply it without an explicit yes.
   - **custom rule:** no linter rule exists, but ast-grep can see the pattern. A custom rule is saved in the repository, globally or just for the user, so for a repository-specific instruction, ask whether it should become one or stay.
   - **stays:** process, vague, or not expressible either way.

   For each linter change, count what it would raise today, with the options you are proposing, because many rules only bite once their option is set: `ruff check --select CODE --config 'OPTION = VALUE' --output-format json REPO | jq length`, run with the repository's own ruff.

   Write `SCRATCH/plan.md` as one table: `| item | class | route | rule or setting | evidence (catalog result or URL) | violations today |`. Record it as `plan`.

6. **Ask the user, by group, and record each item.** Use AskUserQuestion, one question per group with the items listed:
   - linter changes;
   - preview or upgrade changes;
   - custom rules;
   - instruction-line removals.

   Offer "all of these", "let me choose" and "none". For a high violation count, the user decides whether to enable now and fix, or not to enable. Never add `noqa`, ignores or exclusions to make a new rule pass.

   Record every item with `REPORT_TOOL decide REPORT ID --status STATUS --note "route: ROUTE; rule: CODE or setting; evidence: SOURCE; decision: THEIR WORDS"`:
   - `fixed` once applied, with `--gate "ruff check --show-settings CONFIG_FILE"` (or the eslint `--print-config` command), so the record proves the config loads;
   - `declined` when rejected;
   - `deferred` when they want it later;
   - `left` for items that stay as instructions.

   Mark approved items only after step 7 or 8 has actually applied them.

7. **Apply the approved linter changes.** Edit `pyproject.toml` or `ruff.toml`, or the eslint config, keeping its existing style and ordering. Confirm the result:
   - ruff: `ruff check --show-settings FILE` must exit 0 and list the new code under `linter.rules.enabled`, with the new option values;
   - eslint: `npx --no-install eslint --print-config FILE`.

   Then run the full linter and note the violation count. A config that does not load is worse than none.

8. **Carve the approved custom rules.** For each one, load the `radaway:detect-slop` skill with the Skill tool and follow it from its procedure step 1, including its rule that it edits the radaway repository and never the install cache. Each custom rule gets its own record, fixture, noise measurement, pack tests and commit consent.

9. **Remove the enforced lines.** For every item now enforced by the linter, newly or already, remove its line from the instruction file.
   - Keep everything else as written. Drop a heading only when every line under it has gone.
   - Items that became custom rules are enforced only when the physician reviews, not on every build, so their removal is a separate question that defaults to keeping them.
   - Show the diff of the instruction files and apply it on approval.

   Record `applied` with the config diff, the `--show-settings` confirmation, the violation count, and the removed lines.

10. **Verify, then commit with consent.**
    - Run `REPORT_TOOL verify REPORT`. It must exit 0, meaning every item decided and every section filled.
    - Then show `git -C REPO diff --stat` and ask with AskUserQuestion. On a yes, commit the linter config and instruction changes together, with a message like `chore(lint): enforce N instructions as lint rules`.
    - Custom rules are committed in the radaway repository by step 8, not here.

## Output

```text
## Rules-to-linter: REPO
Report: .radaway/rules-to-linter/.../report.md (verify: passed)
Linters: ruff VERSION | eslint VERSION | none
Items: N; enforced now E (already A), custom rules C, declined D, deferred R, staying S
Removed from instructions: N lines (files)
Needs your decision later: deferred preview or upgrade items, high-violation rules
```

## Hand off

Point to the report: it holds the evidence for every route, so a later reader can see why a line was removed. Say which facts came from the installed linter and which from ham-radio's cited pages. Remind the user that the instruction files are now shorter on purpose: what was removed is enforced by the build, not by an agent's memory.

# radaway: agent instructions

radaway is a Claude Code plugin that finds and removes structural debt in Python code. The `wasteland-physician` agent reviews a diff or a package and never edits. The `radiation-therapy` skill checks code just written, the `treatment-plan` skill fixes a package's debt in ranked order, the `detect-slop` skill turns a described smell into a proven rule or detector, and the `rules-to-linter` skill turns instruction files into lint rules. Each skill records its work in a report under `.radaway/` that refuses to verify until every finding is decided. `docs/design.md` holds the design and the decisions: read it before changing a skill, an agent, a detector or the report format.

## Commands

Every command goes through `make`. Each target delegates to uv, prek or a script under `scripts/`.

- `make setup` installs the prek git hooks and syncs every workspace package and dependency group. A fresh clone has no git hook, so run it before the first commit.
- `make sync` syncs the workspace packages and dependency groups.
- `make format` runs the prek hooks in the `format` group on all files: the hygiene fixers, uv-lock, ruff fix and format, shfmt and mdformat.
- `make lint` runs the prek hooks in the `lint` group on all files: the hygiene checks, ruff check, ty and shellcheck.
- `make typecheck` runs ty alone.
- `make test` runs `pytest -q -m "unit or agents or smoke"`, with coverage.
- `make test.end-to-end` runs `pytest -q -m e2e`: the tests under `tests/plugin/launchers/e2e`, which run `bin/radaway` as a child process from outside the repository.
- `make pre-commit` runs every prek hook in `.pre-commit-config.yaml` on all files.
- `make check` runs lint, then test.
- `make quality` runs every prek hook on all files, then `pytest -q -m "not integration"`, which matches CI's quality job.
- `make pack.expected` rewrites the pack's expected outputs. Run it only when a change to a rule, a detector or a fixture is intended, and read the diff it leaves.

## Stack

Python 3.14 (`requires-python` in `pyproject.toml`), uv, ruff, ty, pytest with Hypothesis, mdformat and prek. `packages/core` depends on msgspec, on pygit2, on PyYAML for the rule files and on the pinned `ast-grep-cli` package, which puts the ast-grep binary in every environment that needs it, so nothing has to be on PATH. Only `packages/cli` depends on cyclopts. `astral-sh/setup-uv` takes its uv version from the `UV_VERSION` repository variable, and `actions/setup-node` takes its Node version from the `NODE_VERSION` repository variable.

## Layout

- The plugin sits at the repository root, and `.claude-plugin/plugin.json` contains its manifest. The root `pyproject.toml` is both the plugin project and the uv workspace root, with members under `packages/` (shipped) and `harness/` (development only).
- `agents/` holds the four agent files. `wasteland-physician` (Opus) and `liquidator` (Sonnet) read the repository's CLAUDE.md; `geiger-counter` and `ham-radio` (Haiku) do not. All of them except `ham-radio` preload `skills/agents/instruments`, which names the launcher, its commands and flags, and the rule pack. They are dispatched as `radaway:<name>`.
- `hooks/hooks.json` runs `hooks/dispatch-hook.sh` before every Agent call. The shell script runs `hooks/roster.py`, a PEP 723 script, within a time limit, and refuses a radaway agent's dispatch when the roster cannot run. The roster denies a radaway agent's dispatch outside its roster, including to agents outside the plugin: `wasteland-physician` may dispatch only `geiger-counter`, and the others dispatch nobody. A new agent needs an entry in that roster.
- `skills/radiation-therapy/`, `skills/treatment-plan/`, `skills/detect-slop/` and `skills/rules-to-linter/` hold the four user-facing skills; `detect-slop` keeps `references/rule-craft.md`. `skills/agents/instruments/` is not invocable. `plugin.json` lists `skills/agents/` under `skills` so that it loads.
- Two packages ship, each with its own `pyproject.toml`, `src/radaway_<name>/` and `tests/`: `packages/core` holds everything radaway knows and `packages/cli` the command line over it. The core never imports cyclopts or the CLI.
- `packages/core` is layered, and `tests/plugin/layers` fails when a layer imports one above it. From the bottom:
  - `errors.py` and `util/`: the one error base, JSON, grouping over `itertools.groupby`, ranking with one meaning for a top of 0, and the one reachability walk every graph uses (`graphs.py`);
  - `instructions/`: the instruction extractor and the lint catalog. No other layer uses it;
  - `settings.py`: the three `config.json` layers, their structs and the schema they generate;
  - `source/`: the one listing of Python files (`files.py`), code-line counting (`lines.py`) and the corpus (parsed files, functions, classes, calls);
  - `checks/`: the taxonomy (`taxonomy.py`: the principle a finding breaks and its reach), the declarative rules under `pack/assets/` (`sgconfig.yml`, `rules/*.yml`, each with `metadata.principle`, and `weights.toml` with the price of every severity and detector, the sickness grades and a note per detector), the scanner that adds the user's rule folders and the read-only query (`rules/`), the 30 detectors registered in `detectors/suite.py`, and `selection.py`, whose `CheckSet` holds rules and detectors together;
  - `measures/`: the dosimeter, fallout (each function with the tests and test support it drags along), history (hotspots and files that change together) and noise;
  - `report/`: the reports under `.radaway/`.
- `packages/cli` holds `radaway_cli`: one module per command under `commands/` (`check`, `query`, `instructions` and `report` with its four steps), and the exit codes in `app.py`. Something new to measure becomes a flag on `check`, not a command.
- `harness/testkit` holds `radaway_testkit`, the test support both packages' tests import, `expected.py`, which renders the pack's expected outputs, and `harness/testkit/fixtures/pack/`, the planted smells and those outputs.
- `harness/study` holds `radaway_study`: three experiments on whether a signal predicts later fixes (`placement`, `hidden_coupling`, `test_burden`) and the clone reading, statistics and report tables they share. It is development-only; nothing shipped uses it.
- `schemas/settings.schema.json` is the published schema for `config.json`; a test fails when it drifts from the structs.
- `bin/radaway` is the only launcher. It starts `packages/cli` with `uv run --no-project`, so it installs nothing into the repository under review. `bin/` holds what ships with the plugin; `scripts/` holds repository tooling.
- A package keeps its tests in `packages/<name>/tests/<concept>/{unit,integration,smoke,e2e}/`, and the core's concepts follow its layers; tests that span the plugin (components, launchers, manifest, the self-check, the roster hook) live in `tests/plugin/<concept>/<tier>/`. The root `conftest.py` marks each test from its tier directory. `harness/testkit/fixtures/pack/` holds code the tests read as input, with deliberate smells; pytest, ruff and ty skip it.
- A report lives in `.radaway/<kind>/<stamp>-<label>/` in the repository under review: `report.json`, the record, and `report.md`, rendered from it on every command.
- `.claude/hooks/pyhooks.py` is the project's own hook script, a PEP 723 script that `.claude/settings.json` wires to Write, Edit and Read.
- Read `.claude/rules/python.md` before writing Python and `.claude/rules/testing.md` before writing tests. Both load on their own when you touch a matching file.

## Conventions

- Commit subjects follow Conventional Commits: `type(scope): subject`, with the subject in lowercase imperative and no closing period.
- The plugin version lives in `pyproject.toml`, `.claude-plugin/plugin.json`, every `packages/*/pyproject.toml` and `harness/*/pyproject.toml`. Keep them equal: `tests/plugin/manifest` fails when they differ.
- An agent file or a skill is a prompt for one model. Write it for the model that will read it. `tests/plugin/components` fails when a skill or agent names a command, a flag or an agent that does not exist.

## Parity with our own rules

Our own code obeys every rule radaway ships and every rule in `.claude/rules/`. radaway tells other people their code carries debt, so a workaround in our code is the first thing a user will find and laugh at.

- The code passes because it is written the way the rule asks. Never reshape code to dodge a rule: no literal moved into a constant only to escape a check, no alias, wrapper or indirection whose only purpose is a clean scan.
- No suppressions, exclusions, per-file ignores or raised limits to get a clean run. When a check fails, fix the code. When the rule is wrong, show the false positive to the owner, fix the rule for every user, and add the smell and clean fixtures that pin it.
- `tests/plugin/pack/integration/test_self.py` runs every rule and detector over the packages, `harness/testkit/src`, `harness/study/src`, `hooks/`, `.claude/hooks/`, `.github/actions/test-suite/`, every test and `conftest.py`, and fails on any hit. Tests answer to the whole pack, not only to the `test-*` rules. First-party Python in a new place is added to `tests/plugin/pack/paths.py` in the same change.
- The only accepted suppressions are four `noqa: S603` on the subprocess calls in `radaway_core` (`checks/rules/query.py`, `checks/rules/scan.py`, `instructions/catalog/store.py` and `report/services/gate.py`). Each starts a program it has to start and states its reason. Do not add a fifth. git is read with pygit2, never through a subprocess.
- Debt is fixed on the branch that finds it, before the merge. Never write it down as known debt for later. When a fix needs a decision, ask the owner on that branch and record the ruling in `docs/design.md`.

## Boundaries

- Always: run the Verification commands before calling work done.
- Ask first: edits to `pyproject.toml`, `ruff.toml`, `pytest.toml`, `ty.toml` and `CLAUDE.md`, which `.claude/settings.json` lists under `permissions.ask`; edits to `uv.lock`; version bumps, which the release workflow (`.github/workflows/cd.yml`) owns; changes to `.claude/settings.json` or `.claude/hooks/pyhooks.py`, because every session runs the hooks they define.
- Never: weaken the ruff or ty configuration; add a suppression or an exclusion to pass a rule; hand-edit `uv.lock`; commit `.radaway/`.

## Verification

`.github/workflows/ci.yml` defines CI's quality job, which runs every prek hook on all files and then the tests. Match it with `make pre-commit`, then `uv run pytest -q -m "not integration"`, because `make test` skips the unmarked tests that CI runs. CI's integration job runs `pytest -q -m integration` and `claude plugin validate --strict .`. `make check` is the faster local loop, but it skips the `format` group, so it can pass where CI fails.

# radaway

[![CI](https://github.com/rhawk117/radaway-plugin/actions/workflows/ci.yml/badge.svg?event=pull_request)](https://github.com/rhawk117/radaway-plugin/actions/workflows/ci.yml)
[![Weekly Supply Chain Audit](https://github.com/rhawk117/radaway-plugin/actions/workflows/weekly-security-scan.yml/badge.svg?branch=main)](https://github.com/rhawk117/radaway-plugin/actions/workflows/weekly-security-scan.yml)
[![Create Release](https://github.com/rhawk117/radaway-plugin/actions/workflows/cd.yml/badge.svg?branch=main)](https://github.com/rhawk117/radaway-plugin/actions/workflows/cd.yml)
[![Latest release](https://img.shields.io/github/v/release/rhawk117/radaway-plugin?sort=semver)](https://github.com/rhawk117/radaway-plugin/releases/latest)
[![Python 3.14+](https://img.shields.io/badge/python-3.14%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

radaway is a Claude Code plugin that measures AI slop and structural rot in Python code, then treats it. It reads a package the way a dosimeter reads a body: every finding deposits a dose, the dose is graded as radiation sickness, and every finding names the design principle it breaks and how far its fallout reaches. A bitter reviewer proves every charge, radiation therapy checks code you just wrote before you call it done, a treatment plan works through a package's debt highest value first, and your own rules live in your own settings, where a plugin update never touches them.

## How it works

1. **Measure.** Two instruments see what a linter cannot. Declarative ast-grep rules find smells that need judgment at one site: a failure turned into None, a predicate extracted for a single `if`, a name with no verb, code written by hand that the standard library already has. Dynamically evaluated detectors find debt that only shows across call sites, files and tests: scattered discriminators, data clumps, tramp parameters, lonely abstractions, structural clones, operators on collections, lists nothing changes, enum values spelled out by hand, None tests the type makes pointless, objects copied field by field, import cycles and 19 more.
2. **Classify.** Every finding names the principle it breaks and its reach, worked out from where its sites are.
3. **Weigh.** Fallout links each function to every test that reaches it and to the fixtures (with conftest scoping and autouse), helpers, setup methods and fakes those tests use, so "how risky is this change" has a number.
4. **Report.** The skills write a report under `.radaway/` in the repository you work on: every finding with its excerpt, owner, principle, reach, why it rots, the fallout of its function, and a decision. The report tool refuses to sign off while anything is pending, a section is empty, a correctness row is open, a fix has no passing gate, or a finding marked fixed still fires.
5. **Treat.** You choose what gets fixed. The liquidator fixes one finding at a time, behaviour pinned by tests first, and the dosimeter proves the dose went down.

Here is httpx 0.29 with its tests, read by the dosimeter:

```text
Dosimeter: 10.45 Gy, grade 5 (lethal): Survival unlikely without cutting out the worst of it.
weight 2880 from 1358 findings over 13786 code lines
heaviest: flow-literal-in-loop 363, test-parametrize 265, test-sequence-equality 252, idiom-list-handed-away 219, idiom-magic-literal 216
principles broken: intention-revealing-names 1240, testability 567, kiss 464, dry 186, law-of-demeter 162
```

One of those findings: `URL.scheme is switched on at 8 sites in 4 files`, a scattered discriminator that breaks tell-dont-ask with gamma reach.

### The dose and its grade

Each finding weighs what its severity or detector is worth in `weights.toml`. The weight per thousand code lines, divided by 20, is the dose in grays. Three rules decide what counts:

- A line is charged once, for its heaviest finding, because one fix usually clears them all. Findings about a whole file sit on its first line and are all charged.
- Files that only pass names on (imports, a docstring and `__all__`) are left out of the code lines, because almost no rule can hit them.
- When the tests are among the paths, they count on both sides: their lines and their rule hits.

The dose is graded by the stages of acute radiation sickness:

| Grade | Sickness | Dose | Verdict |
| --- | --- | --- | --- |
| 0 | subclinical | up to 1 Gy | No symptoms. Keep it that way. |
| 1 | mild | up to 2 Gy | Fatigue: the next change takes a little longer than it should. |
| 2 | moderate | up to 4 Gy | Nausea within hours: every change needs a second look. |
| 3 | severe | up to 6 Gy | Bleeding: changes break things far from where they were made. |
| 4 | very severe | up to 8 Gy | Intensive care: nothing changes without a fight. |
| 5 | lethal | over 8 Gy | Survival unlikely without cutting out the worst of it. |

The scale is fixed: one gray is always 20 weight per thousand code lines, and the ceilings are those of the medical table. No project sets the standard for healthy code, so a dose says most beside another reading of the same code, before a change and after it. Compare doses only over the same scope, because tests carry findings of their own and can move the dose either way: httpx reads 10.45 Gy with its tests and 9.39 Gy without them, SuperAGI 12.04 Gy with and 14.13 Gy without.

### Principles

Every rule and detector belongs to exactly one principle, so a group name tells you what is wrong and which way the fix goes.

| Principle | Rules | Detectors | What breaking it looks like |
| --- | --- | --- | --- |
| `kiss` | 39 | 3 | control flow and idioms more complicated than the problem |
| `intention-revealing-names` | 16 | 3 | names, positions, literals and operators the reader has to decode |
| `dry` | 6 | 7 | the same knowledge written in two places |
| `single-responsibility` | 2 | 6 | a function, class or module doing several jobs |
| `yagni` | 2 | 4 | abstraction and flexibility nothing uses |
| `fail-fast` | 4 | 2 | failures swallowed, guessed or found late |
| `tell-dont-ask` | 2 | 2 | callers inspecting state to decide what an object should do |
| `law-of-demeter` | 2 | 2 | values threaded through, or reached for, past their owner |
| `testability` | 8 | 1 | state and time a test cannot control, and tests that check less than they claim |

### Reach

Reach is computed from a finding's sites, never labelled by hand:

| Reach | Meaning |
| --- | --- |
| `alpha` | one site |
| `beta` | several sites in one module |
| `gamma` | sites across modules |
| `neutron` | duplication across several sites: it makes other code radioactive |

## Prerequisites

| You need | Why |
| --- | --- |
| [Claude Code](https://code.claude.com/docs/en/setup) | It loads the plugin. CI validates the plugin with Claude Code 2.1.346. |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) on your `PATH` | The launcher and the roster hook start through `uv run`. |
| Python 3.14 | The packages require it. uv downloads it when it is missing. |
| `git` | The agents read diffs and blame with it, and the skills check and commit fixes. The launcher reads git history without it. |
| Linux, macOS or WSL | The launcher is a `bash` script. Native Windows is not supported. |
| Network access on first use | uv downloads Python and radaway's dependencies, ast-grep included, the first time. |

ast-grep is not a prerequisite: it ships with radaway as the pinned `ast-grep-cli` package, so nothing has to be on `PATH`.

To check your machine, run [`precheck.sh`](precheck.sh). It lists what is installed and, for anything missing, where to get it. It exits non-zero only when a required tool is missing.

```sh
curl -fsSL https://raw.githubusercontent.com/rhawk117/radaway-plugin/main/precheck.sh | bash
```

## Install

> [!NOTE]
> No marketplace lists radaway yet. Load it from a clone:

```sh
git clone https://github.com/rhawk117/radaway-plugin
claude --plugin-dir ./radaway-plugin
```

Then, in a session opened in the repository you work on:

```text
/radaway:radiation-therapy
/radaway:treatment-plan src/shop
```

`radiation-therapy` also runs on its own when Claude finishes changing Python code. For a review of a branch before merge, ask for the reviewer by name: "have radaway:wasteland-physician review this branch against main".

## Configure

radaway reads up to three `config.json` files, each beside a `rules/` folder of your own ast-grep rules. Later rows override earlier ones; lists add up.

| Scope | Folder | Applies to | Committed |
| --- | --- | --- | --- |
| global | `~/.claude/radaway/` (or `$CLAUDE_CONFIG_DIR/radaway/`) | you, in every repository | no |
| repository | `.claude/radaway/` | everyone who works in the repository | yes |
| just you | `.claude/radaway/local/` | you, in this repository | no; the report tool adds it to `.git/info/exclude` |

```json
{
  "$schema": "https://raw.githubusercontent.com/rhawk117/radaway-plugin/main/schemas/settings.schema.json",
  "exclude": ["src/shop/migrations/**", "src/shop/_generated/**"],
  "disable": ["lonely-abstraction"],
  "verbs": ["reindex", "enqueue"],
  "limits": { "envy_accesses": 6, "line_expressions": 5 },
  "weights": { "detector": { "tramp-parameters": 2 } }
}
```

| Key | What it does |
| --- | --- |
| `exclude` | glob patterns, relative to the repository root, that are never measured |
| `disable` | rule ids and detector names that never run, radaway's or yours |
| `verbs` | verbs of your own that `name-missing-verb` accepts at the start of a function name, in lowercase |
| `limits` | the thresholds the detectors use; the schema describes each one, including `line_expressions`, the most operations (calls, subscripts, slices, operators, comparisons, comprehensions) one line may hold, 4 by default |
| `weights` | what a rule hit (by severity) or a detector finding (by name) weighs in the dose |

Every file is checked against [`schemas/settings.schema.json`](schemas/settings.schema.json) on every run: an unknown key, a misspelled limit or a negative threshold stops the launcher with one line naming the file, instead of being ignored.

> [!WARNING]
> Why not Claude Code's own settings? Claude Code ignores plugin options in a repository's `.claude/settings.json` on purpose: they are substituted into hooks and servers, and a cloned repository must not be able to supply them. radaway's files are data only. They can tune thresholds and add ast-grep rules, which are declarative, but they can never make radaway run code. radaway also writes its own `sgconfig.yml` for every scan, so a repository's ast-grep configuration, including its custom language libraries, is never loaded.

### Your own rules

Run `/radaway:detect-slop` and describe a smell in words or paste an example. It pins the smell with you, searches your installed linters and their current docs for an existing rule, writes fixtures before the rule, measures the rule's noise on your code, has you judge sampled hits, and saves it under the scope you pick as `rules/ID.yml`, with the principle it breaks. Every scan picks it up at once. Rules are for Python only: a rule for another language stops the scan with an error that names it.

## What's included

### Skills

| Skill | How it runs | What it does |
| --- | --- | --- |
| `radiation-therapy` | on its own after Claude changes Python, or `/radaway:radiation-therapy` | checks code you just wrote: findings you own, a correctness table, your decisions, fixes |
| `treatment-plan` | `/radaway:treatment-plan PACKAGE` | ranks a package's debt, heaviest first and cheapest to change among equals, then fixes it in the order you choose |
| `detect-slop` | `/radaway:detect-slop SMELL` only | turns a smell into a proven ast-grep rule in your settings |
| `rules-to-linter` | `/radaway:rules-to-linter` only | turns your instruction files into lint rules, from the installed linter and cited docs |

### Agents

| Agent | Model | What it does |
| --- | --- | --- |
| `wasteland-physician` | Opus | the reviewer: read-only, traces every symptom to the design decision behind it, ends with `verdict: PASS` or `verdict: HOLD` |
| `geiger-counter` | Haiku | the navigator: answers numbered questions with `path:line` facts and no opinions |
| `liquidator` | Sonnet | the fixer: one finding per dispatch, behaviour pinned first, never commits |
| `ham-radio` | Haiku | the web researcher: linter facts from primary docs only, each with its URL and version |

### Hooks

| Hook | When it runs | What it does |
| --- | --- | --- |
| `roster` | before every Agent call | keeps each radaway agent's dispatches inside its roster: the physician may dispatch only the geiger-counter, the others nobody; when the roster cannot run, a radaway agent's dispatch is refused and any other goes ahead |

### The `radaway` command

`bin/radaway` runs the command line through `uv run --no-project`, so nothing is installed into the repository under review. One command measures, and its flags choose what:

| Command | What it does |
| --- | --- |
| `radaway check PATHS` | runs every rule and detector over the paths, then prints the dose, the grade, the heaviest findings and why each of them rots |
| `radaway query run ...` | a read-only ast-grep query; every rewriting flag is refused |
| `radaway instructions REPO` | what the agent instruction files ask for, as numbered items; `--find TERM ...` searches the rules of the installed ruff, and its settings with `--settings` |
| `radaway report open REPO` | starts a report: a change is judged by default, `--kind survey` ranks a whole package, `--kind rule` and `--kind linter` list what has to be settled |
| `radaway report decide REPORT ID ...` | records what was decided on findings; a fix has to pass its `--gate` |
| `radaway report record REPORT SECTION` | writes a section the procedure requires |
| `radaway report verify REPORT` | reads the fixed code again and exits 1 while anything is pending, empty, ungated or still firing |

The flags of `radaway check`:

| Flag | Effect |
| --- | --- |
| `--files FILE ...` | count only these files, while still judging all the paths |
| `--only NAME ...` | run only these rules and detectors; `--list` names them all |
| `--fallout` | weigh each function with the tests, fixtures and helpers it drags along |
| `--history N` | rank what changed most, and together, over the last N commits |
| `--noise LIMIT` | exit 1 when a check fires more often than this per thousand code lines |
| `--top N` | rows kept per list, 20 by default; 0 keeps all |
| `--save FILE`, `--compare FILE` | keep a reading, and say how the next one differs |
| `--json` | everything as one JSON object |

```sh
bin/radaway check src/shop tests --fallout --history 500
```

## Development

You need the prerequisites above, plus `make` and `bash`. uv installs the Python tooling (ruff, ty, pytest, prek, shellcheck, shfmt and mdformat), and the `claude` CLI runs `claude plugin validate` and the evals.

```sh
git clone https://github.com/rhawk117/radaway-plugin.git
cd radaway-plugin
make setup
```

| Command | What it runs |
| --- | --- |
| `make sync` | syncs every workspace package and dependency group |
| `make format` | the prek `format` hook group on all files |
| `make lint` | the prek `lint` hook group on all files, without fixing anything |
| `make typecheck` | ty alone |
| `make test` | pytest on the `unit`, `agents` and `smoke` markers |
| `make test.end-to-end` | the launcher, run from outside the repository |
| `make pack.expected` | rewrites the expected outputs of the planted fixtures, when a change to a rule or a detector is intended |
| `make check` | lint, then test |
| `make quality` | every prek hook, then every test not marked `integration`, as CI's quality job |

CI's integration job runs `pytest -q -m integration` and `claude plugin validate --strict .`. To match CI before you open a pull request, run `make quality`, then `uv run pytest -q -m integration`.

The pack obeys itself: a test runs every rule and detector over all of radaway's own Python (the packages, the hooks, the tests and their support, and the CI script) and fails on any hit. When it fails, fix the code, or fix the rule when the catch is wrong; never exempt the plugin.

### Layout

| Path | What lives there |
| --- | --- |
| `.claude-plugin/plugin.json` | the plugin manifest; its version must match every `pyproject.toml` |
| `agents/`, `skills/`, `hooks/` | the agents, the skills and the roster hook |
| `bin/radaway` | the launcher that ships with the plugin |
| `packages/core/` | everything radaway knows, without a command line: `source` reads Python, `checks` holds the rules and detectors, `measures` the dose, fallout, history and noise, `report` the reports, `instructions` the instruction files |
| `packages/cli/` | the `radaway` command: arguments in, printed results out |
| `harness/testkit/` | development only: the test support both packages import, and the planted fixtures in `fixtures/pack/` |
| `harness/study/` | development only: three experiments on whether a signal predicts later fixes (placement drift, hidden coupling and test burden), each with its result, and the clone reading and statistics they share |
| `schemas/settings.schema.json` | the published schema for `config.json`; a test fails when it drifts from the code |
| `tests/plugin/` | tests of the plugin as a whole: components, launchers, manifest, the self-check, the roster hook |
| `evals/` | `claude plugin eval` cases |
| `docs/design.md` | the design and every decision with its date |

### Evals

```sh
claude plugin eval . --case dj1-after-feature
```

> [!WARNING]
> `claude plugin eval` refuses a plugin that contains a hard-linked file, and uv can install files into `.venv` as hard links. If every case fails within seconds and the per-run `error` in the JSON report mentions a hard link, reinstall in copy mode, then check that the `find` prints nothing:
>
> ```sh
> UV_LINK_MODE=copy uv sync --all-packages --all-groups --reinstall
> find . -type f -links +1 -not -path './.git/*'
> ```

## Security

[SECURITY.md](SECURITY.md) says what the plugin runs and stores, and how to report a vulnerability.

## License

[MIT](LICENSE)

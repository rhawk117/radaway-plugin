# radaway-core

Everything radaway knows about Python code, without a command line. `radaway-cli` turns it into commands; nothing in here prints or reads arguments.

The folders are layers. Each one imports only the ones above it in this table, and a test (`tests/plugin/layers`) fails when one reaches the other way:

| Folder | What it holds |
| --- | --- |
| `errors.py`, `util/` | the error every expected failure derives from, so a command exits with one line instead of a traceback; JSON, grouping, ranking and the one reachability walk every graph uses |
| `instructions/` | agent instruction files as numbered items, and a search through the rules and settings of the installed ruff. Nothing else uses it |
| `settings.py` | the three `config.json` layers, their structs and the schema they generate |
| `source/` | Python files as the code model: the corpus (parsed files, functions, classes, calls), imports, literals and code lines |
| `checks/` | what can be wrong: the ast-grep rules, the detectors and the principle each breaks |
| `measures/` | what it amounts to: the dose, fallout, git history and noise |
| `report/` | the reports under `.radaway/`: opening one, deciding its findings, reading the code again |

## Checks

- `pack/assets/` is the rule pack: the ast-grep rules, their `sgconfig.yml`, and `weights.toml`, which holds the price of every severity and detector and the note for every detector.
- `rules/` runs `ast-grep scan` with that pack and your own rule folders, and runs the read-only query. ast-grep comes from the pinned `ast-grep-cli` dependency, so nothing has to be on `PATH`.
- `detectors/` holds the checks that need every call site and test to judge what one site cannot show: scattered discriminators, data clumps, tramp parameters, lonely abstractions, structural clones, import cycles and the rest. `suite.py` registers them.
- `selection.py` joins both into one `CheckSet`: the checks your settings leave on, or the ones a run picks by name.

## Measures

**The dose** (`dosimeter/`). Every rule hit and detector finding is priced with `weights.toml`, plus any `weights` in your settings. A line is charged once, for its heaviest finding; findings about a whole file sit on its first line and are all charged. Files that only pass names on (imports, a docstring and `__all__`) are left out of the code lines. The weight per thousand code lines, divided by 20, is the dose in grays (Gy), graded as acute radiation sickness:

| Grade | Sickness | Dose |
| --- | --- | --- |
| 0 | subclinical | up to 1 Gy |
| 1 | mild | up to 2 Gy |
| 2 | moderate | up to 4 Gy |
| 3 | severe | up to 6 Gy |
| 4 | very severe | up to 8 Gy |
| 5 | lethal | over 8 Gy |

A reading keeps every finding with its own weight, charged or not. Two readings can only be compared when they counted the same files with the same checks.

**Fallout** (`fallout/`) weighs each production function: its own lines, every test that reaches it, and the fixtures, helpers, setup methods and fakes those tests use. Tests that reach it only through other code, or through a call that cannot be pinned to one definition, are counted apart as reachable. The weight is how much a change to the function drags along. Each test framework needs its own front end; pytest, with conftest scoping and autouse fixtures, is the first.

**History** (`history/`) reads git through pygit2. A hotspot is a file touched by many commits; it is where debt costs the most. A coupled pair changed together in at least three commits. Commits touching more than 12 files (formatting sweeps, renames) are left out of the pairs.

**Noise** (`noise.py`) is how often a check fires per thousand code lines. A rule that fires all over code nobody would call slop teaches people to ignore it.

# radaway-placement

Development only; never shipped to a user. This package is an experiment that asks whether placement drift, the folder distance between a module and the deepest common folder of everything that imports it, predicts which Python files later need fixing. It computes three placement formulas and three baselines per file and prints how well each one ranks files against later fixes. No detector, weight or tool that ships with the plugin uses it.

## Formulas

Folder distance between folders a and b is depth(a) + depth(b) - 2 * depth(deepest common folder). It is 0 for two files in one folder and 2 for sibling folders.

- A, plain drift: distance from the module's folder to the deepest common folder of its importers' folders.
- B, move gain: mean distance from the module's folder to its importers' folders, minus the same mean from the best folder in the package. One importer gives the same value as A.
- C, outside share: the share of the module's import links, in and out, whose other end is in a different folder.
- Baselines: code lines, importer count, and pack weight per file.

Defaults, stated once: tests never count as importers. `TYPE_CHECKING` imports count. Importing a submodule counts for the submodule only, and importing a name that `__init__.py` re-exports counts for that `__init__.py`. Files with no importer are left out of the main result.

## Data

| Package | Import root | Measured at | Counted until | Subjects read | Not a fix | Too vague |
| --- | --- | --- | --- | --- | --- | --- |
| SuperAGI | superagi | 0ceb9eb68be57ce227ba594f6a2190594b407f97 (2023-08-01) | c3c1982e7bd6a11cfed53c5a193ea502f924b1b6 | 47 | 1 | 9 |
| dagster | python_modules/dagster/dagster | 2650a72f196b0b501e302f8a9cf54d661a9e3b1f (2024-12-01) | afa38da5e107662d3b620bbb01cd3f53ba105c7e (2026-12-01) | 50 | 4 | 0 |
| prefect | src/prefect | 1aa0186ddab86038d35cfcf9f0d2cc3d32471b03 (2024-12-01) | 8efb12f69b0cd25cb5e06d150daf435e9861d7c1 (2026-12-01) | 50 | 0 | 0 |
| conda | conda | cc21508563912268649f207723fd5114fa21b906 (2024-12-01) | ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6 (2026-12-01) | 30 | 3 | 0 |

The last three columns count the fix subjects read by hand: how many were read, how many of those are not a fix, and how many are too vague to judge.

A later commit is a non-merge commit reachable from the end commit and not from the measured one. A fix commit is a later commit whose subject contains one of these whole words, in any case and not directly after a hyphen: fix, fixes, fixed, fixing, bug, bugs, bugfix, bugfixes, revert, reverts, reverted. It is not a fix commit when the subject also contains one of these whole words: test, tests, testing, flake, flakes, flaky, doc, docs, docstring, docstrings, comment, comments, typo, typos, lint, linting, ruff, pyright, mypy, ty, typing, types, type hint, type hints. The second list was added on 2026-12-13 at the owner's choice, from reading up to 50 subjects per repository and before any correlation was computed. Later fixes for a file is the number of fix commits that changed it. Later churn is the lines added and removed in it by later commits. A renamed file keeps its history.

## Decision rule

Fixed before any correlation was computed.

1. A formula's score in a package is the rank correlation (Spearman) between the formula and later fixes over that package's files with at least one importer, after removing code lines and importer count from both (partial rank correlation). The pack's score is computed the same way on the same files. The lead is the formula's score minus the pack's.
2. A package supports a formula when its score is at least 0.10, its lead is at least 0.05, and the formula also scores higher than the pack when later churn replaces later fixes.
3. A formula passes when at least 3 of the 4 packages support it.
4. It cannot be told when the formula does not pass and either fewer than 3 packages have 30 files with a later fix, or the 95% range of the four packages combined still reaches a score of 0.10 and a lead of 0.05. Combined means the plain average of the four packages. The range is the average plus or minus 1.96 standard errors, taken from leaving out one file at a time (jackknife), which needs no random numbers.
5. It fails otherwise.
6. The headline verdict is formula A's. B and C each get their own verdict beside it; if only B or C passes, that is a lead to test on fresh packages, not a pass.

Plain correlations, the wording of SPEC.md's gate, are printed beside the adjusted ones and do not decide.

Three extra runs are reported and do not decide: files with no importer scored 0, `TYPE_CHECKING` imports left out, and files deleted before the end commit left out. The pack reads package code only, without tests.

## Running it

Make one full clone of each package in one folder, named as the table above names the package. A shallow clone lacks the history.

```sh
mkdir clones
git clone https://github.com/TransformerOptimus/SuperAGI clones/SuperAGI
git clone https://github.com/dagster-io/dagster clones/dagster
git clone https://github.com/PrefectHQ/prefect clones/prefect
git clone https://github.com/conda/conda clones/conda
```

Then read the clones and print the report:

```sh
uv run python -m radaway_placement clones
```

The report is one Markdown text on standard output. It opens with plain drift's verdict, then gives each formula's verdict, the scores per package, the correlation table, the packages table, the three extra runs and a listing of the ten SuperAGI modules with the highest drift, listed at the end commit (Counted until) and not at the measured commit, with the folders their importers sit in. It holds no date, duration or machine path, so two runs print the same text. A problem with a clone ends the command with exit code 1 and the message on standard error.

`results.md` is the output of the command on the pinned commits, produced twice from separately made clones with identical output on 2026-12-13.

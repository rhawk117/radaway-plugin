# radaway-hidden-coupling

Development only; never shipped to a user. This package is an experiment that asks whether hidden partners, the files a module keeps changing together with although neither imports the other, predict which Python files later need fixing.

## Hidden coupling: decision rule

Written and approved by the owner on 2026-12-13, before any correlation was computed. Fixed since then.

### Question

Among files of similar length that changed about equally often, do the ones with more hidden partners get more bug fixes later?

### Definitions

- **Measured commit.** The last commit on the main line before 2024-12-01. SuperAGI keeps its placement pin.
- **Past.** Every non-merge commit reachable from the measured commit, except the pinned first commit. Merged-in histories are included.
- **Judged file.** A non-test module of the package at the measured commit that at least 3 past commits changed. Renames are followed back. A rename that changes no line is not a change.
- **Partner.** Another non-test module of the same package that changed in the same commit at least 3 times. A commit that changes more than 12 Python files, anywhere in the repository, is left out; a renamed file counts once. These are the limits radaway-hotspots ships with.
- **Hidden partner.** A partner with no direct import either way. Imports under `TYPE_CHECKING` and inside functions count as imports. Importing a submodule counts for the submodule only; importing a name that `__init__.py` re-exports counts for that `__init__.py`. Same reading as the placement study.
- **Later fixes and later churn.** As in the placement study, unchanged: same fix words, same excluded words, non-merge commits reachable from the end commit and not from the measured one, renames followed.

### Formulas

| Name | Formula | Verdict |
| --- | --- | --- |
| hidden partners | number of hidden partners | the headline |
| hidden strength | sum over hidden partners of shared commits divided by the file's own past commits | its own, beside |
| hidden share | hidden partners divided by all partners; 0 with no partner | its own, beside |
| unreachable partners | number of partners with no chain of imports either way, which is SPEC.md's wording | its own, beside |

Reported without a verdict: visible partners (partners with a direct import), code lines, past commits, pack weight.

### Rule

1. A formula's score in a package is the rank correlation (Spearman) between the formula and later fixes over the judged files, after removing code lines and past commits from both (partial rank correlation). The pack's score is computed the same way on the same files. The lead is the formula's score minus the pack's.
2. A package supports a formula when its score is at least 0.10, its lead is at least 0.05, and the formula also scores higher than the pack when later churn replaces later fixes.
3. A formula passes when at least 5 of the 7 deciding packages support it.
4. It cannot be told when the formula does not pass and either fewer than 5 deciding packages have 30 judged files with a later fix, or the 95% range of the seven packages combined still reaches a score of 0.10 and a lead of 0.05. Combined means the plain average of the seven. The range is the average plus or minus 1.96 standard errors from leaving out one file at a time (jackknife).
5. It fails otherwise.
6. The headline verdict is that of hidden partners. If only another formula passes, that is a lead to test on fresh packages, not a pass.

Plain correlations, the wording of SPEC.md's gate, are printed beside the adjusted ones and do not decide.

### Packages

Deciding, all not used before: celery, pylint, scrapy, sphinx, mitmproxy, matplotlib, SQLAlchemy. Of twelve fresh candidates, these have at least 30 files with a later fix, at least 30 files with a hidden partner and 30 with an unreachable one, and at most one fix subject in five that is not a bug fix. poetry, dvc and streamlit miss the unreachable count. Twisted and Django miss the label check.

Beside, not deciding: SuperAGI, dagster, prefect, conda (the placement study's four), Django and Twisted.

| Package | Import root | First commit | Measured at | Counted until | Subjects read | Not a fix | Too vague |
| --- | --- | --- | --- | --- | --- | --- | --- |
| celery | celery | dd5db41a55cd49f387dc9c5351ec8923b3cb1a19 | 3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba (2024-11-28) | 5c67264064e141411af2ed10ae7aa63d967a8d05 (2026-11-30) | 50 | 3 | 2 |
| pylint | pylint | 4becf6f9e596b45401680c4947e2d92c953d5e08 | 3e9e613bf5e84c9078466c8650209079a4e8ce4b (2024-11-24) | 0cf049ca0afe03826f9124643bf9cb9cbdb2b341 (2026-11-29) | 50 | 0 | 0 |
| scrapy | scrapy | 5c13be380afe5829b456197c01a611d7f204b3a8 | 37be9da4e4d65c90b26197b7efafde0f213e56b0 (2024-11-25) | d2052b866c35f036d00307b80208b47ba1f9aa6f (2026-11-27) | 50 | 2 | 3 |
| sphinx | sphinx | 6219bccc477caba671e7c4a3a92a6626b33d5006 | 19dfc3f5afa31407df2c009540237bd09731a51b (2024-11-30) | 793bb7e01c2196250d2ac644d6cc85af3efb53b9 (2026-11-30) | 38 | 4 | 2 |
| mitmproxy | mitmproxy | cb0e3287090786fad566feb67ac07b8ef361b2c3 | 18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3 (2024-11-28) | 046618526875cad96d23043bef78b3ffd422b033 (2026-11-23) | 36 | 5 | 1 |
| matplotlib | lib/matplotlib | 48111d043ec52f9afb511ac447438877b236e7f3 | 7025fb9b5d35de66a3abcd51f0e15b87950f34f2 (2024-11-30) | f8c028304a90dea3d20aa3dbae189cf698ae8f6b (2026-11-30) | 50 | 5 | 0 |
| sqlalchemy | lib/sqlalchemy | ec052c6a1f1fb0236bd367c510d82f076cb67bc9 | 0683eb9b9b54f6a6f62a56a08868232328796c90 (2024-11-30) | a754bdfeb83e5eff76a496a9368e37bb0b749850 (2026-11-30) | 50 | 6 | 2 |
| SuperAGI | superagi | a65a557db33a2572be77dbb0bd961128f08d1788 | 0ceb9eb68be57ce227ba594f6a2190594b407f97 (2023-07-29) | c3c1982e7bd6a11cfed53c5a193ea502f924b1b6 (2025-01-22) | 47 | 1 | 9 |
| dagster | python_modules/dagster/dagster | 7bd58d800766aad0c0501539b8f6ee3dbf74331c | 2650a72f196b0b501e302f8a9cf54d661a9e3b1f (2024-11-29) | afa38da5e107662d3b620bbb01cd3f53ba105c7e (2026-11-30) | 50 | 4 | 0 |
| prefect | src/prefect | 5d64e2da1bd11f31d16993ae1730599e13de4016 | 1aa0186ddab86038d35cfcf9f0d2cc3d32471b03 (2024-11-30) | 8efb12f69b0cd25cb5e06d150daf435e9861d7c1 (2026-11-30) | 50 | 0 | 0 |
| conda | conda | c9aea053d8619e1754b24b7283491b182a01dde8 | cc21508563912268649f207723fd5114fa21b906 (2024-11-29) | ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6 (2026-11-30) | 30 | 3 | 0 |
| django | django | d6ded0e91bcdd2a8f7a221f6a5552a33fe545359 | 3d819e23240ab6f903eb60d76237628981fd52b5 (2024-11-29) | fe7b7dc8b47937e6e4e7979a8b2ec1ba0fa122b2 (2026-11-30) | 50 | 11 | 10 |
| twisted | src/twisted | 81dd97482dc36f6c0871dcea1efebfc59203f709 | 0e4ee19218e2bf02de8324e909626afb99e8829e (2024-11-26) | 8ea2370e8d34e71ff6765ab4739419e309230486 (2026-11-14) | 50 | 30 | 3 |

### Extra runs, not deciding

- every non-test module, not only the judged ones
- imports under `TYPE_CHECKING` left out of the import links
- files deleted before the end commit left out

### Known weaknesses, accepted in advance

- matplotlib, pylint and scrapy merge backported fixes into the history that is read, so some fixes count twice.
- Links that are not imports (string paths, plugin registries, settings names) look hidden. That is what the measure claims to find, but it also marks agreed extension points.
- A pass shows that the measure predicts fixes, not that hidden partners cause them.

## Running it

Make one full clone of each package in one folder, named as the table above names the package. A shallow clone lacks the history.

```sh
mkdir clones
git clone https://github.com/celery/celery clones/celery
git clone https://github.com/pylint-dev/pylint clones/pylint
git clone https://github.com/scrapy/scrapy clones/scrapy
git clone https://github.com/sphinx-doc/sphinx clones/sphinx
git clone https://github.com/mitmproxy/mitmproxy clones/mitmproxy
git clone https://github.com/matplotlib/matplotlib clones/matplotlib
git clone https://github.com/sqlalchemy/sqlalchemy clones/sqlalchemy
git clone https://github.com/TransformerOptimus/SuperAGI clones/SuperAGI
git clone https://github.com/dagster-io/dagster clones/dagster
git clone https://github.com/PrefectHQ/prefect clones/prefect
git clone https://github.com/conda/conda clones/conda
git clone https://github.com/django/django clones/django
git clone https://github.com/twisted/twisted clones/twisted
```

Then read the clones and print the report:

```sh
uv run python -m radaway_hidden_coupling clones
```

The report is one Markdown text on standard output: the headline verdict, each formula's verdict, the scores per package, the correlation tables, the packages, the three extra runs, and for every deciding package the five hidden pairs that share the most commits up to the measured commit. It holds no date, duration or machine path, so two runs print the same text. A run takes about 20 minutes. A problem with a clone ends the command with exit code 1 and the message on standard error.

`results.md` is the output of the command on the pinned commits, produced twice from separately made clones with identical output on 2026-12-14.

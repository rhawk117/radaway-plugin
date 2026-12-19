# radaway-test-burden

Development only; never shipped to a user. This package is an experiment that asks whether the inputs of a function, its parameters and the self attributes it reads, predict which functions of a file later need fixing, once the function's length and branching are set aside.

## Test burden: decision rule

Written and approved by the owner on 2026-12-15, before any score was computed. Fixed since then.

### Question

Among functions of the same file, with code lines and cyclomatic complexity removed, do the ones with more inputs get more bug fixes later?

### Definitions

- **Measured commit, past, later fixes.** As in the hidden coupling study: the same measured commits, fix words, excluded words and end commits, non-merge commits reachable from the end commit and not from the measured one, renames followed.
- **Judged function.** Every `def` and `async def` at any depth, nested ones included, in the package's non-test modules at the measured commit, except `typing.overload` stubs and bodies that are only a docstring, `pass` or `...`.
- **Inputs.** The parameters without `self` or `cls` (positional-only, positional, keyword-only; `*args` and `**kwargs` count one each) plus the distinct `self` attributes read, not counting calls to the object's own methods.
- **Code lines.** The lines of the function's span that are not blank and do not start with `#`, docstrings included, as `radaway_core` counts them.
- **Cyclomatic complexity.** 1 plus each decision point: `if`, `elif`, conditional expression, `for`, `async for`, `while`, `except` handler, `match` case, comprehension `if`, and each extra operand of `and`/`or`.
- **Fixed later.** At least one later fix commit (fix words, excluded words and end commits as in the hidden coupling study) is credited to the function, by blame through renames and moves, else by name. A fix that changes only type annotations in the function is not credited to it. Fix commits with the same git patch id count once.

### Formulas

| Name | Formula | Verdict |
| --- | --- | --- |
| inputs | parameters plus distinct self attributes read | the headline |

Reported without a verdict: parameters alone, self fields alone, SPEC.md's burden in bits, seams.

### Rule

1. The score of a package is taken among pairs of one fixed and one unfixed function in the same file: the share of pairs where the fixed function ranks higher on inputs after code lines and cyclomatic complexity are removed from the ranks. A tie counts half. Files weigh by their number of fixed functions. A file with no fixed or no unfixed function adds nothing.
2. The verdict is taken on the average of the seven deciding packages, with a 95% range from leaving out one file at a time.
3. It passes when the average is at least 0.55 and the whole range is above 0.5.
4. It fails when the whole range is below 0.55.
5. Otherwise, or when a deciding package cannot be scored, it cannot be told.

### Packages

Deciding: celery, pylint, scrapy, sphinx, mitmproxy, matplotlib, SQLAlchemy.

Beside, not deciding: SuperAGI, dagster, prefect, conda, Django, Twisted.

Import roots, first commits, measured commits and end commits are those of the hidden coupling study.

| Package | Import root | First commit | Measured at | Counted until |
| --- | --- | --- | --- | --- |
| celery | celery | dd5db41a55cd49f387dc9c5351ec8923b3cb1a19 | 3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba (2024-11-28) | 5c67264064e141411af2ed10ae7aa63d967a8d05 (2026-11-30) |
| pylint | pylint | 4becf6f9e596b45401680c4947e2d92c953d5e08 | 3e9e613bf5e84c9078466c8650209079a4e8ce4b (2024-11-24) | 0cf049ca0afe03826f9124643bf9cb9cbdb2b341 (2026-11-29) |
| scrapy | scrapy | 5c13be380afe5829b456197c01a611d7f204b3a8 | 37be9da4e4d65c90b26197b7efafde0f213e56b0 (2024-11-25) | d2052b866c35f036d00307b80208b47ba1f9aa6f (2026-11-27) |
| sphinx | sphinx | 6219bccc477caba671e7c4a3a92a6626b33d5006 | 19dfc3f5afa31407df2c009540237bd09731a51b (2024-11-30) | 793bb7e01c2196250d2ac644d6cc85af3efb53b9 (2026-11-30) |
| mitmproxy | mitmproxy | cb0e3287090786fad566feb67ac07b8ef361b2c3 | 18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3 (2024-11-28) | 046618526875cad96d23043bef78b3ffd422b033 (2026-11-23) |
| matplotlib | lib/matplotlib | 48111d043ec52f9afb511ac447438877b236e7f3 | 7025fb9b5d35de66a3abcd51f0e15b87950f34f2 (2024-11-30) | f8c028304a90dea3d20aa3dbae189cf698ae8f6b (2026-11-30) |
| sqlalchemy | lib/sqlalchemy | ec052c6a1f1fb0236bd367c510d82f076cb67bc9 | 0683eb9b9b54f6a6f62a56a08868232328796c90 (2024-11-30) | a754bdfeb83e5eff76a496a9368e37bb0b749850 (2026-11-30) |
| SuperAGI | superagi | a65a557db33a2572be77dbb0bd961128f08d1788 | 0ceb9eb68be57ce227ba594f6a2190594b407f97 (2023-07-29) | c3c1982e7bd6a11cfed53c5a193ea502f924b1b6 (2025-01-22) |
| dagster | python_modules/dagster/dagster | 7bd58d800766aad0c0501539b8f6ee3dbf74331c | 2650a72f196b0b501e302f8a9cf54d661a9e3b1f (2024-11-29) | afa38da5e107662d3b620bbb01cd3f53ba105c7e (2026-11-30) |
| prefect | src/prefect | 5d64e2da1bd11f31d16993ae1730599e13de4016 | 1aa0186ddab86038d35cfcf9f0d2cc3d32471b03 (2024-11-30) | 8efb12f69b0cd25cb5e06d150daf435e9861d7c1 (2026-11-30) |
| conda | conda | c9aea053d8619e1754b24b7283491b182a01dde8 | cc21508563912268649f207723fd5114fa21b906 (2024-11-29) | ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6 (2026-11-30) |
| django | django | d6ded0e91bcdd2a8f7a221f6a5552a33fe545359 | 3d819e23240ab6f903eb60d76237628981fd52b5 (2024-11-29) | fe7b7dc8b47937e6e4e7979a8b2ec1ba0fa122b2 (2026-11-30) |
| twisted | src/twisted | 81dd97482dc36f6c0871dcea1efebfc59203f709 | 0e4ee19218e2bf02de8324e909626afb99e8829e (2024-11-26) | 8ea2370e8d34e71ff6765ab4739419e309230486 (2026-11-14) |

### Extra runs, not deciding

- parameters alone
- self fields alone
- SPEC.md's burden in bits
- seams
- the six beside packages
- a shuffled-label run: the fix labels are shuffled within each file
- a run counting only credits where at least half the commit's changed lines come from that function

### Known weaknesses, accepted in advance

- Some credits rest on few changed lines (SQLAlchemy: 81 of 113 in the investigation).
- One fix can touch several functions, so the range may be wider than shuffles suggest.
- Later churn is not used.
- A pass shows that the measure predicts fixes, not that inputs cause them.

## Running it

Make one full clone of each package in one folder, named as the hidden coupling README names it, then run:

```sh
uv run python -m radaway_test_burden clones
```

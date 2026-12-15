The output of `uv run python -m radaway_test_burden clones` on the pinned commits of the hidden coupling study, at repository commit a6d2f4a, produced twice from separately made clones with identical output on 2026-12-15. Each run took about 47 minutes and exited 0.

# Test burden study

Headline: inputs cannot be told, average over the deciding packages 0.536 (0.510 to 0.562).

## Rule

Among functions of the same file, with code lines and cyclomatic complexity removed, do the ones with more inputs get more bug fixes later?

1. The score of a package is taken among pairs of one fixed and one unfixed function in the same file: the share of pairs where the fixed function ranks higher on inputs after code lines and cyclomatic complexity are removed from the ranks. A tie counts half. Files weigh by their number of fixed functions. A file with no fixed or no unfixed function adds nothing.
2. The verdict is taken on the average of the seven deciding packages, with a 95% range from leaving out one file at a time.
3. It passes when the average is at least 0.55 and the whole range is above 0.5.
4. It fails when the whole range is below 0.55.
5. Otherwise, or when a deciding package cannot be scored, it cannot be told.

## Packages

| Package | Role | Judged functions | Fixed functions | Score | 95% range | Shuffled-label score |
| --- | --- | --- | --- | --- | --- | --- |
| celery | deciding | 2855 | 268 | 0.534 | 0.489 to 0.580 | 0.500 |
| pylint | deciding | 1785 | 164 | 0.539 | 0.488 to 0.589 | 0.495 |
| scrapy | deciding | 1540 | 89 | 0.538 | 0.465 to 0.610 | 0.500 |
| sphinx | deciding | 4348 | 52 | 0.533 | 0.437 to 0.628 | 0.497 |
| mitmproxy | deciding | 2567 | 55 | 0.527 | 0.434 to 0.620 | 0.503 |
| matplotlib | deciding | 5611 | 338 | 0.545 | 0.502 to 0.589 | 0.500 |
| sqlalchemy | deciding | 9224 | 100 | 0.536 | 0.481 to 0.590 | 0.500 |
| SuperAGI | beside | 645 | 80 | 0.482 | 0.387 to 0.577 | 0.501 |
| dagster | beside | 8581 | 299 | 0.550 | 0.515 to 0.585 | 0.498 |
| prefect | beside | 4411 | 463 | 0.530 | 0.491 to 0.570 | 0.500 |
| conda | beside | 2448 | 97 | 0.453 | 0.383 to 0.524 | 0.499 |
| django | beside | 8757 | 929 | 0.546 | 0.519 to 0.573 | 0.500 |
| twisted | beside | 8706 | 66 | 0.479 | 0.395 to 0.562 | 0.501 |

A package that cannot be scored prints as no score. The shuffled-label score is the average of 100 shuffles of the fix labels within each file.

## Formulas beside

These runs carry no verdict.

| Package | parameters alone | self fields alone | SPEC.md's burden in bits | seams |
| --- | --- | --- | --- | --- |
| celery | 0.525 | 0.531 | 0.551 | 0.481 |
| pylint | 0.481 | 0.534 | 0.549 | 0.526 |
| scrapy | 0.456 | 0.586 | 0.521 | 0.512 |
| sphinx | 0.493 | 0.491 | 0.481 | 0.358 |
| mitmproxy | 0.456 | 0.530 | 0.483 | 0.610 |
| matplotlib | 0.530 | 0.542 | 0.551 | 0.488 |
| sqlalchemy | 0.546 | 0.441 | 0.555 | 0.433 |
| SuperAGI | 0.428 | 0.497 | 0.463 | 0.517 |
| dagster | 0.545 | 0.535 | 0.540 | 0.534 |
| prefect | 0.523 | 0.522 | 0.549 | 0.569 |
| conda | 0.460 | 0.445 | 0.506 | 0.525 |
| django | 0.529 | 0.531 | 0.555 | 0.485 |
| twisted | 0.493 | 0.501 | 0.483 | 0.584 |
| Average of the deciding packages | 0.498 (0.466 to 0.531) | 0.522 (0.496 to 0.549) | 0.527 (0.501 to 0.554) | 0.487 (0.454 to 0.519) |

## Extra run

These runs carry no verdict.

| Package | inputs, credits of at least half the changed lines |
| --- | --- |
| celery | 0.540 |
| pylint | 0.491 |
| scrapy | 0.563 |
| sphinx | 0.435 |
| mitmproxy | 0.462 |
| matplotlib | 0.547 |
| sqlalchemy | 0.568 |
| SuperAGI | 0.481 |
| dagster | 0.512 |
| prefect | 0.553 |
| conda | 0.475 |
| django | 0.558 |
| twisted | 0.482 |
| Average of the deciding packages | 0.515 (0.473 to 0.557) |

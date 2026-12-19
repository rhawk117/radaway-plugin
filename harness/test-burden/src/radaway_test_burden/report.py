"""The test burden report: the verdict, package scores, formulas beside and the extra run."""

import itertools
from types import MappingProxyType
from typing import TYPE_CHECKING

from radaway_study.scores import Z_95
from radaway_study.tables import NO_SCORE, format_range, format_score, render_table

from radaway_test_burden.runs import EXTRA_RUNS, HEADLINE, MAIN_RUNS

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from radaway_study.scores import Estimate

    from radaway_test_burden.runs import (
        PackageCounts,
        PackageScores,
        Run,
        RunMerge,
        RunScore,
        StudyScores,
    )
    from radaway_test_burden.scores import Value

TITLE = '# Test burden study'
QUESTION = (
    'Among functions of the same file, with code lines and cyclomatic complexity removed, '
    'do the ones with more inputs get more bug fixes later?'
)
RULE = (
    '1. The score of a package is taken among pairs of one fixed and one unfixed function in '
    'the same file: the share of pairs where the fixed function ranks higher on inputs after '
    'code lines and cyclomatic complexity are removed from the ranks. A tie counts half. '
    'Files weigh by their number of fixed functions. A file with no fixed or no unfixed '
    'function adds nothing.\n'
    '2. The verdict is taken on the average of the seven deciding packages, with a 95% range '
    'from leaving out one file at a time.\n'
    '3. It passes when the average is at least 0.55 and the whole range is above 0.5.\n'
    '4. It fails when the whole range is below 0.55.\n'
    '5. Otherwise, or when a deciding package cannot be scored, it cannot be told.'
)
LABELS: Mapping[Value, str] = MappingProxyType({
    'inputs': 'inputs',
    'parameters': 'parameters alone',
    'self_fields': 'self fields alone',
    'burden_bits': "SPEC.md's burden in bits",
    'seams': 'seams',
})
NO_VERDICT = 'These runs carry no verdict.'
HALF_LABEL = 'credits of at least half the changed lines'
AVERAGE_ROW = 'Average of the deciding packages'
DECIDING = 'deciding'
BESIDE = 'beside'
HEADLINE_RUN = next(run for run in MAIN_RUNS if run.is_headline)
BESIDE_RUNS = tuple(run for run in MAIN_RUNS if run.value != HEADLINE)


def label_run(run: Run) -> str:
    label = LABELS[run.value]
    return f'{label}, {HALF_LABEL}' if run.min_share else label


def find_run_score(scores: Sequence[RunScore], run: Run) -> RunScore:
    return next(score for score in scores if score.run == run)


def format_estimate(estimate: Estimate | None) -> str:
    return NO_SCORE if estimate is None else format_score(estimate.value)


def format_span(estimate: Estimate | None) -> str:
    if estimate is None:
        return NO_SCORE

    margin = Z_95 * estimate.error
    return f'{format_score(estimate.value - margin)} to {format_score(estimate.value + margin)}'


def render_score_row(role: str, package: PackageScores) -> Sequence[str]:
    headline = find_run_score(package.scores, HEADLINE_RUN)
    return (
        package.counts.package.name,
        role,
        str(package.counts.judged),
        str(package.counts.fixed),
        format_estimate(headline.estimate),
        format_span(headline.estimate),
        format_score(headline.placebo),
    )


def render_headline(scores: StudyScores) -> str:
    merged = {merge.run: merge.combined for merge in scores.merges}
    return (
        f'Headline: inputs {scores.verdict}, average over the deciding packages '
        f'{format_range(merged[HEADLINE_RUN])}.'
    )


def render_packages(scores: StudyScores) -> str:
    header = (
        'Package',
        'Role',
        'Judged functions',
        'Fixed functions',
        'Score',
        '95% range',
        'Shuffled-label score',
    )
    deciding = (render_score_row(DECIDING, package) for package in scores.deciding)
    beside = (render_score_row(BESIDE, package) for package in scores.beside)
    table = render_table(header, itertools.chain(deciding, beside))
    note = (
        'A package that cannot be scored prints as no score. The shuffled-label score is the '
        'average of 100 shuffles of the fix labels within each file.'
    )
    return f'## Packages\n\n{table}\n\n{note}'


def render_run_row(package: PackageScores, runs: Sequence[Run]) -> Sequence[str]:
    estimates = (find_run_score(package.scores, run).estimate for run in runs)
    return (package.counts.package.name, *map(format_estimate, estimates))


def render_average_row(merges: Sequence[RunMerge], runs: Sequence[Run]) -> Sequence[str]:
    merged = {merge.run: merge.combined for merge in merges}
    return (AVERAGE_ROW, *(format_range(merged[run]) for run in runs))


def render_run_table(scores: StudyScores, runs: Sequence[Run]) -> str:
    header = ('Package', *map(label_run, runs))
    packages = itertools.chain(scores.deciding, scores.beside)
    body = tuple(render_run_row(package, runs) for package in packages)
    average = render_average_row(scores.merges, runs)
    return render_table(header, (*body, average))


def render_report(scores: StudyScores) -> str:
    sections = (
        f'{TITLE}\n\n{render_headline(scores)}',
        f'## Rule\n\n{QUESTION}\n\n{RULE}',
        render_packages(scores),
        f'## Formulas beside\n\n{NO_VERDICT}\n\n{render_run_table(scores, BESIDE_RUNS)}',
        f'## Extra run\n\n{NO_VERDICT}\n\n{render_run_table(scores, EXTRA_RUNS)}',
    )
    return '\n\n'.join(sections) + '\n'


def render_counts_row(counts: PackageCounts) -> Sequence[str]:
    return (counts.package.name, str(counts.judged), str(counts.fixed))


def render_counts(counts: Iterable[PackageCounts]) -> str:
    header = ('Package', 'Judged functions', 'Fixed functions')
    return render_table(header, map(render_counts_row, counts)) + '\n'

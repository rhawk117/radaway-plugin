"""A study as Markdown text: headline, verdicts, tables and extra runs, worded from its design."""

import itertools
from typing import TYPE_CHECKING

from radaway_study.tables import (
    NO_SCORE,
    format_code,
    format_range,
    format_score,
    format_sentence,
    format_share,
    join_labels,
    render_table,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from radaway_study.decision import FormulaEvidence, PackageEvidence
    from radaway_study.files import PackageFacts
    from radaway_study.packages import StudyPackage
    from radaway_study.results import (
        Measure,
        PackageRun,
        RunResult,
        Sample,
        StudyDesign,
        StudyResults,
    )

BESIDE_NOTE = 'These packages do not decide.'


def describe_adjustment(controls: Sequence[Measure]) -> str:
    labels = tuple(control.label for control in controls)
    return f'adjusted for {join_labels(labels)}' if labels else 'not adjusted'


def describe_removed(controls: Sequence[Measure]) -> str:
    labels = tuple(control.label for control in controls)
    if not labels:
        return ''

    subject = format_sentence(join_labels(labels))
    if len(labels) > 1:
        return f'{subject} have no adjusted score because they are what is removed.'

    return f'{subject} has no adjusted score because it is what is removed.'


def render_beside(runs: Sequence[PackageRun], table: str) -> str:
    if not runs:
        return ''

    return f'\n\n### Beside packages\n\n{BESIDE_NOTE}\n\n{table}'


def render_headline(design: StudyDesign, formulas: Mapping[str, FormulaEvidence]) -> str:
    evidence = formulas[design.headline.label]
    return (
        f'# {design.title}\n\n'
        f'Headline: {design.headline.label} {evidence.verdict}, supported by '
        f'{evidence.supporting_packages} of {len(evidence.packages)} packages.'
    )


def render_verdict_row(label: str, evidence: FormulaEvidence) -> Sequence[str]:
    return (
        label,
        evidence.verdict,
        f'{evidence.supporting_packages} of {len(evidence.packages)}',
        format_range(evidence.combined),
        format_range(evidence.combined_lead),
    )


def render_verdicts(measures: Sequence[Measure], formulas: Mapping[str, FormulaEvidence]) -> str:
    labels = (measure.label for measure in measures)
    body = tuple(render_verdict_row(label, formulas[label]) for label in labels)
    header = ('Formula', 'Verdict', 'Supporting packages', 'Combined score', 'Combined lead')
    note = 'Ranges are 95% ranges of the average over the packages.'
    return f'## Verdicts\n\n{render_table(header, body)}\n\n{note}'


def render_support_row(label: str, name: str, package: PackageEvidence) -> Sequence[str]:
    verdict = 'yes' if package.supports_formula else 'no'
    return (
        label,
        name,
        format_score(package.formula_fixes),
        format_score(package.pack_fixes),
        format_score(package.lead),
        format_score(package.formula_churn),
        format_score(package.pack_churn),
        verdict,
    )


def render_support_rows(measures: Sequence[Measure], result: RunResult) -> Iterable[Sequence[str]]:
    for formula in measures:
        evidence = result.formulas[formula.label]
        for package_run, package in zip(result.packages, evidence.packages, strict=True):
            yield render_support_row(formula.label, package_run.sample.package.name, package)


def render_support(design: StudyDesign, result: RunResult) -> str:
    header = (
        'Formula',
        'Package',
        'Score',
        'Pack score',
        'Lead',
        'Churn score',
        'Pack churn score',
        'Supports',
    )
    note = f'Every score here is {describe_adjustment(design.controls)}.'
    table = render_table(header, render_support_rows(design.formulas, result))
    return f'## Formulas by package\n\n{note}\n\n{table}'


def render_correlation_rows(package_run: PackageRun) -> Iterable[Sequence[str]]:
    for label, scores in package_run.scores.items():
        yield (
            package_run.sample.package.name,
            label,
            str(package_run.sample.files),
            format_score(scores.fixes_plain),
            format_score(scores.fixes_adjusted),
            format_score(scores.churn_plain),
            format_score(scores.churn_adjusted),
        )


def render_correlation_table(packages: Sequence[PackageRun]) -> str:
    header = (
        'Package',
        'Measure',
        'Files',
        'Fixes plain',
        'Fixes adjusted',
        'Churn plain',
        'Churn adjusted',
    )
    body = itertools.chain.from_iterable(map(render_correlation_rows, packages))
    return render_table(header, body)


def render_correlations(controls: Sequence[Measure], result: RunResult) -> str:
    missing = f'A missing score prints as {NO_SCORE}.'
    removed = describe_removed(controls)
    note = ' '.join(filter(None, (removed, missing)))
    table = render_correlation_table(result.packages)
    beside = render_beside(result.beside, render_correlation_table(result.beside))
    return f'## Correlations\n\n{note}\n\n{table}{beside}'


def render_unreadable(unreadable: Sequence[str]) -> str:
    names = ', '.join(map(format_code, unreadable))
    return names or 'none'


def render_label_check(package: StudyPackage) -> str:
    counts = (
        f'{package.subjects_read} read',
        f'{package.not_a_fix} not a fix',
        f'{package.too_vague} too vague',
    )
    return ', '.join(counts)


def render_package_row(
    formulas: Sequence[Measure], facts: PackageFacts, sample: Sample
) -> Sequence[str]:
    package = facts.package
    distinct = (str(sample.count_distinct(formula)) for formula in formulas)
    return (
        package.name,
        format_code(package.folder.as_posix()),
        format_code(package.measured),
        format_code(package.counted_until),
        str(len(facts.files)),
        str(sample.files),
        str(sample.fixed_files),
        format_share(facts.deleted_files, len(facts.files)),
        *distinct,
        render_unreadable(facts.unreadable),
        render_label_check(package),
    )


def render_package_table(
    design: StudyDesign, facts: Mapping[str, PackageFacts], runs: Sequence[PackageRun]
) -> str:
    header = (
        'Package',
        'Import root',
        'Measured at',
        'Counted until',
        'Files',
        f'Files with {design.condition}',
        f'Files with {design.condition} and a later fix',
        'Deleted before the end commit',
        *(f'Distinct {formula.label}' for formula in design.formulas),
        'Unreadable files',
        'Fix label check',
    )
    body = tuple(
        render_package_row(design.formulas, facts[run.sample.package.name], run.sample)
        for run in runs
    )
    return render_table(header, body)


def render_packages(
    design: StudyDesign, facts: Mapping[str, PackageFacts], result: RunResult
) -> str:
    note = f'Distinct values count the files with {design.condition}.'
    table = render_package_table(design, facts, result.packages)
    beside_table = render_package_table(design, facts, result.beside)
    beside = render_beside(result.beside, beside_table)
    return f'## Packages\n\n{note}\n\n{table}{beside}'


def render_extra_rows(
    design: StudyDesign, packages: Sequence[PackageRun]
) -> Iterable[Sequence[str]]:
    scored = (*design.formulas, design.pack)
    for package_run in packages:
        yield (
            package_run.sample.package.name,
            str(package_run.sample.files),
            *(format_score(package_run.scores[measure.label].fixes_adjusted) for measure in scored),
        )


def render_extra(design: StudyDesign, result: RunResult) -> str:
    header = ('Package', 'Files', *(measure.label for measure in (*design.formulas, design.pack)))
    verdicts = ', '.join(
        f'{formula.label} {result.formulas[formula.label].verdict}' for formula in design.formulas
    )
    table = render_table(header, render_extra_rows(design, result.packages))
    return f'### {result.label}\n\n{table}\n\nThe rule would say: {verdicts}.'


def render_extras(design: StudyDesign, extras: Sequence[RunResult]) -> str:
    intro = (
        '## Extra runs\n\nThese runs do not decide. '
        f'Each shows the scores against later fixes, {describe_adjustment(design.controls)}.'
    )
    return '\n\n'.join((intro, *(render_extra(design, extra) for extra in extras)))


def render_study(design: StudyDesign, facts: Sequence[PackageFacts], results: StudyResults) -> str:
    by_name = {fact.package.name: fact for fact in facts}
    sections = (
        render_headline(design, results.main.formulas),
        render_verdicts(design.formulas, results.main.formulas),
        render_support(design, results.main),
        render_correlations(design.controls, results.main),
        render_packages(design, by_name, results.main),
        render_extras(design, results.extras),
    )
    return '\n\n'.join(sections)

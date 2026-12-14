"""The study as Markdown text: headline, verdicts, tables, the extra runs and the drift listing."""

import itertools
from typing import TYPE_CHECKING

from radaway_placement.results import FORMULAS, PACK_WEIGHT, PLAIN_DRIFT

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from radaway_study.packages import StudyPackage

    from radaway_placement.decision import FormulaEvidence, PackageEvidence
    from radaway_placement.listing import ListedModule, Listing
    from radaway_placement.results import PackageRun, RunResult, Sample, StudyResults
    from radaway_placement.rows import PackageRows
    from radaway_placement.scores import Combined, Score

NO_SCORE = 'no score'
SCORED = (*FORMULAS, PACK_WEIGHT)


def format_score(score: Score) -> str:
    return NO_SCORE if score is None else f'{score:z.3f}'


def format_range(combined: Combined | None) -> str:
    if combined is None:
        return NO_SCORE

    average = format_score(combined.average)
    return f'{average} ({format_score(combined.low)} to {format_score(combined.high)})'


def format_share(count: int, total: int) -> str:
    return f'{count / total:.1%}' if total else 'no files'


def format_code(text: str) -> str:
    return f'`{text}`'


def render_row(cells: Sequence[str]) -> str:
    return f'| {" | ".join(cells)} |'


def render_table(header: Sequence[str], body: Iterable[Sequence[str]]) -> str:
    divider = ['---'] * len(header)
    return '\n'.join(map(render_row, (header, divider, *body)))


def render_headline(formulas: Mapping[str, FormulaEvidence]) -> str:
    evidence = formulas[PLAIN_DRIFT.label]
    return (
        '# Placement drift study\n\n'
        f'Headline: plain drift {evidence.verdict}, supported by '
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


def render_verdicts(formulas: Mapping[str, FormulaEvidence]) -> str:
    body = tuple(render_verdict_row(formula.label, formulas[formula.label]) for formula in FORMULAS)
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


def render_support_rows(main: RunResult) -> Iterable[Sequence[str]]:
    for formula in FORMULAS:
        evidence = main.formulas[formula.label]
        for package_run, package in zip(main.packages, evidence.packages, strict=True):
            yield render_support_row(formula.label, package_run.sample.package.name, package)


def render_support(main: RunResult) -> str:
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
    note = 'Every score here is adjusted for code lines and importer count.'
    return f'## Formulas by package\n\n{note}\n\n{render_table(header, render_support_rows(main))}'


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


def render_correlations(packages: Sequence[PackageRun]) -> str:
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
    note = (
        'Code lines and importer count have no adjusted score because they are what is removed. '
        f'A missing score prints as {NO_SCORE}.'
    )
    return f'## Correlations\n\n{note}\n\n{render_table(header, body)}'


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


def render_package_row(package_rows: PackageRows, sample: Sample) -> Sequence[str]:
    package = package_rows.package
    distinct = (str(sample.count_distinct(formula)) for formula in FORMULAS)
    return (
        package.name,
        format_code(package.folder.as_posix()),
        format_code(package.measured),
        format_code(package.counted_until),
        str(len(package_rows.rows)),
        str(sample.files),
        str(sample.fixed_files),
        format_share(package_rows.deleted_files, len(package_rows.rows)),
        *distinct,
        render_unreadable(package_rows.unreadable),
        render_label_check(package),
    )


def render_packages(rows: Sequence[PackageRows], runs: Sequence[PackageRun]) -> str:
    header = (
        'Package',
        'Import root',
        'Measured at',
        'Counted until',
        'Files',
        'Files with an importer',
        'Files with an importer and a later fix',
        'Deleted before the end commit',
        *(f'Distinct {formula.label}' for formula in FORMULAS),
        'Unreadable files',
        'Fix label check',
    )
    samples = (run.sample for run in runs)
    body = map(render_package_row, rows, samples, strict=True)
    note = 'Distinct values count the files with an importer.'
    return f'## Packages\n\n{note}\n\n{render_table(header, body)}'


def render_extra_rows(packages: Sequence[PackageRun]) -> Iterable[Sequence[str]]:
    for package_run in packages:
        yield (
            package_run.sample.package.name,
            str(package_run.sample.files),
            *(format_score(package_run.scores[measure.label].fixes_adjusted) for measure in SCORED),
        )


def render_extra(result: RunResult) -> str:
    header = ('Package', 'Files', *(measure.label for measure in SCORED))
    verdicts = ', '.join(
        f'{formula.label} {result.formulas[formula.label].verdict}' for formula in FORMULAS
    )
    table = render_table(header, render_extra_rows(result.packages))
    return f'### {result.run.label}\n\n{table}\n\nThe rule would say: {verdicts}.'


def render_extras(extras: Sequence[RunResult]) -> str:
    intro = (
        '## Extra runs\n\nThese runs do not decide. '
        'Each shows the scores against later fixes, adjusted for code lines and importer count.'
    )
    return '\n\n'.join((intro, *map(render_extra, extras)))


def render_listed_module(module: ListedModule) -> Sequence[str]:
    folders = ', '.join(
        f'{format_code(folder)} ({count})' for folder, count in module.importer_folders.items()
    )
    return (
        format_code(module.path),
        str(module.drift),
        format_code(module.common_folder),
        folders,
    )


def render_listing(listing: Listing) -> str:
    header = ('Module', 'Drift', 'Deepest common folder of importers', 'Importer folders')
    table = render_table(header, map(render_listed_module, listing.modules))
    intro = (
        f'The {len(listing.modules)} modules of {listing.package.name} with the highest drift at '
        f'{format_code(listing.package.counted_until)}, ties broken by path.'
    )
    return f'## Listing\n\n{intro}\n\n{table}'


def render_report(rows: Sequence[PackageRows], results: StudyResults, listing: Listing) -> str:
    sections = (
        render_headline(results.main.formulas),
        render_verdicts(results.main.formulas),
        render_support(results.main),
        render_correlations(results.main.packages),
        render_packages(rows, results.main.packages),
        render_extras(results.extras),
        render_listing(listing),
    )
    return '\n\n'.join(sections) + '\n'

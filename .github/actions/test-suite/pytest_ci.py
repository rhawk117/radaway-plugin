"""Resolves pytest arguments for the pytest action, then summarizes its run."""

import argparse
import html
import os
import platform
import re
import secrets
import sys
from dataclasses import dataclass, field
from importlib.metadata import version
from io import StringIO
from itertools import chain
from operator import methodcaller
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from coverage import Coverage
from coverage.exceptions import NoDataError
from defusedxml import ElementTree

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from xml.etree.ElementTree import Element

type ProblemKind = Literal['failure', 'error']

PROBLEM_KINDS: tuple[ProblemKind, ...] = ('failure', 'error')
EXPECTED_FAILURE = 'pytest.xfail'
BACKTICK = '`'
BACKTICK_RUN = re.compile(r'`+')
SEED_BITS = 32


@dataclass(slots=True, kw_only=True, frozen=True)
class PytestRun:
    results_dir: Path
    workers: str
    random_seed: int
    markers: str
    extra_arguments: Sequence[str] = ()

    @property
    def junit_report(self) -> Path:
        return self.results_dir.joinpath('junit.xml')

    @property
    def coverage_html(self) -> Path:
        return self.results_dir.joinpath('htmlcov')

    @property
    def marker_arguments(self) -> Sequence[str]:
        if not self.markers:
            return ()
        return ('-m', self.markers)

    @property
    def arguments(self) -> Sequence[str]:
        return (
            '--numprocesses',
            self.workers,
            '--dist',
            'worksteal',
            '--randomly-seed',
            str(self.random_seed),
            '--junitxml',
            str(self.junit_report),
            '--cov-report',
            f'html:{self.coverage_html}',
            *self.marker_arguments,
            *self.extra_arguments,
        )


@dataclass(slots=True, kw_only=True, frozen=True)
class Problem:
    kind: ProblemKind
    test_id: str
    message: str
    details: str

    @property
    def headline(self) -> str:
        headline, _, _ = self.message.partition('\n')
        return headline


@dataclass(slots=True, kw_only=True, frozen=True)
class SuiteTotals:
    tests: int
    failures: int
    errors: int
    skipped: int
    expected_failures: int
    seconds: float

    @property
    def passed(self) -> int:
        return self.tests - self.failures - self.errors - self.skipped

    @property
    def plain_skips(self) -> int:
        return self.skipped - self.expected_failures

    @property
    def succeeded(self) -> bool:
        return self.failures + self.errors == 0


@dataclass(slots=True, kw_only=True, frozen=True)
class JunitReport:
    totals: SuiteTotals
    problems: Sequence[Problem] = ()


@dataclass(slots=True, kw_only=True, frozen=True)
class CoverageSummary:
    total: float = 0
    table: str = ''


@dataclass(slots=True, kw_only=True, frozen=True)
class SummaryContext:
    random_seed: int
    workers: str


@dataclass(slots=True, kw_only=True, frozen=True)
class SummaryLimits:
    detailed_problems: int = 20
    listed_problems: int = 100
    traceback_characters: int = 4_000
    minimum_fence_length: int = 3


def check_expected_failure(skip: Element) -> bool:
    return skip.get('type') == EXPECTED_FAILURE


def create_problem(kind: ProblemKind, test_id: str, outcome: Element) -> Problem:
    message = outcome.get('message', '')
    return Problem(kind=kind, test_id=test_id, message=message, details=outcome.text or '')


def read_case_problems(case: Element) -> Iterator[Problem]:
    test_id = '::'.join((case.get('classname', ''), case.get('name', '')))
    for kind in PROBLEM_KINDS:
        for outcome in case.findall(kind):
            yield create_problem(kind, test_id, outcome)


@dataclass(slots=True, kw_only=True, frozen=True)
class JunitDocument:
    root: Element

    @property
    def expected_failures(self) -> int:
        skips = self.root.iter('skipped')
        expected = tuple(filter(check_expected_failure, skips))
        return len(expected)

    @property
    def problems(self) -> Sequence[Problem]:
        cases = map(read_case_problems, self.root.iter('testcase'))
        return tuple(chain.from_iterable(cases))

    @property
    def totals(self) -> SuiteTotals:
        return SuiteTotals(
            tests=self.count_outcomes('tests'),
            failures=self.count_outcomes('failures'),
            errors=self.count_outcomes('errors'),
            skipped=self.count_outcomes('skipped'),
            expected_failures=self.expected_failures,
            seconds=self.sum_attribute('time'),
        )

    def sum_attribute(self, name: str) -> float:
        recorded = map(methodcaller('get', name), self.root.iter('testsuite'))
        numbers = map(float, filter(None, recorded))
        return sum(numbers)

    def count_outcomes(self, name: str) -> int:
        return int(self.sum_attribute(name))


def read_junit_report(path: Path) -> JunitReport:
    document = JunitDocument(root=ElementTree.parse(path).getroot())
    return JunitReport(totals=document.totals, problems=document.problems)


def read_coverage_summary() -> CoverageSummary:
    coverage = Coverage()
    coverage.load()
    table = StringIO()
    try:
        total = coverage.report(file=table, output_format='markdown')
    except NoDataError:
        return CoverageSummary()
    return CoverageSummary(total=total, table=table.getvalue())


def create_code_fence(text: str, minimum_length: int) -> str:
    runs = map(len, BACKTICK_RUN.findall(text))
    longest = max(runs, default=0)
    return BACKTICK * max(minimum_length, longest + 1)


@dataclass(slots=True, kw_only=True, frozen=True)
class OverviewSection:
    totals: SuiteTotals
    context: SummaryContext
    coverage: CoverageSummary

    @property
    def headline(self) -> str:
        totals = self.totals
        if totals.succeeded:
            return f'## :white_check_mark: pytest passed {totals.passed} tests'
        return f'## :x: pytest: {totals.failures} failed, {totals.errors} errored'

    @property
    def results_row(self) -> str:
        totals = self.totals
        duration = f'{totals.seconds:.2f}s'
        cells = (
            totals.passed,
            totals.failures,
            totals.errors,
            totals.plain_skips,
            totals.expected_failures,
            duration,
        )
        joined = ' | '.join(map(str, cells))
        return f'| {joined} |'

    @property
    def coverage_line(self) -> str:
        if not self.coverage.table:
            return '- **Coverage** no data recorded'
        return f'- **Coverage** {self.coverage.total:.1f}% total'

    def render(self) -> str:
        seed = self.context.random_seed
        pytest_version = version('pytest')
        return '\n'.join((
            self.headline,
            '',
            '| Passed | Failed | Errors | Skipped | Xfailed | Duration |',
            '| -----: | -----: | -----: | ------: | ------: | -------: |',
            self.results_row,
            '',
            f'- **Python** {platform.python_version()}, **pytest** {pytest_version}',
            f'- **Workers** {self.context.workers}',
            f'- **Random seed** {seed}, reproduce with `pytest --randomly-seed={seed}`',
            self.coverage_line,
        ))


@dataclass(slots=True, kw_only=True, frozen=True)
class ProblemsSection:
    problems: Sequence[Problem] = ()
    limits: SummaryLimits = field(default_factory=SummaryLimits)

    def render(self) -> str:
        if not self.problems:
            return ''
        detailed = self.problems[: self.limits.detailed_problems]
        unlisted = self.problems[self.limits.detailed_problems :]
        sections = ['### Failures and errors', *map(self.render_problem, detailed)]
        if unlisted:
            sections.append(self.render_unlisted(unlisted))
        return '\n\n'.join(sections)

    def render_problem(self, problem: Problem) -> str:
        details = self.truncate_traceback(problem.details)
        fence = create_code_fence(details, self.limits.minimum_fence_length)
        test_id = html.escape(problem.test_id)
        headline = html.escape(problem.headline)
        summary = f'<code>{test_id}</code> {problem.kind}: {headline}'
        return '\n'.join((
            f'<details><summary>{summary}</summary>',
            '',
            f'{fence}text',
            details,
            fence,
            '',
            '</details>',
        ))

    def render_unlisted(self, problems: Sequence[Problem]) -> str:
        shown = problems[: self.limits.listed_problems]
        hidden = len(problems) - len(shown)
        lines = [f'{len(problems)} more without tracebacks:', '']
        lines.extend(f'- `{problem.test_id}` {problem.kind}' for problem in shown)
        if hidden:
            lines.append(f'- and {hidden} more, see the job log')
        return '\n'.join(lines)

    def truncate_traceback(self, details: str) -> str:
        limit = self.limits.traceback_characters
        if len(details) <= limit:
            return details
        return f'(last {limit} of {len(details)} characters)\n{details[-limit:]}'


@dataclass(slots=True, kw_only=True, frozen=True)
class CoverageSection:
    coverage: CoverageSummary

    def render(self) -> str:
        if not self.coverage.table:
            return ''
        heading = '### Coverage\n\n<details><summary>Coverage by file</summary>'
        return f'{heading}\n\n{self.coverage.table}\n</details>'


def render_step_summary(
    report: JunitReport,
    coverage: CoverageSummary,
    context: SummaryContext,
) -> str:
    sections = (
        OverviewSection(totals=report.totals, context=context, coverage=coverage),
        ProblemsSection(problems=report.problems),
        CoverageSection(coverage=coverage),
    )
    rendered = (section.render() for section in sections)
    return '\n\n'.join(filter(None, rendered)) + '\n'


def parse_random_seed(value: str) -> int | None:
    if not value:
        return None
    return int(value)


def split_pytest_arguments(value: str) -> Sequence[str]:
    lines = map(str.strip, value.splitlines())
    return tuple(filter(None, lines))


def choose_random_seed(requested: int | None) -> int:
    if requested is None:
        return secrets.randbits(SEED_BITS)
    return requested


def write_step_outputs(outputs: Mapping[str, str]) -> None:
    output_file = os.getenv('GITHUB_OUTPUT', '')
    if not output_file:
        return
    with Path(output_file).open('a', encoding='utf-8') as step_outputs:
        step_outputs.writelines(f'{name}={value}\n' for name, value in outputs.items())


def resolve_pytest_run(arguments: argparse.Namespace) -> int:
    run = PytestRun(
        results_dir=arguments.results_dir,
        workers=arguments.workers,
        random_seed=choose_random_seed(arguments.random_seed),
        markers=arguments.markers,
        extra_arguments=arguments.pytest_args,
    )
    write_step_outputs({
        'random-seed': str(run.random_seed),
        'junit-report': str(run.junit_report),
        'coverage-html': str(run.coverage_html),
    })
    sys.stdout.write(''.join(f'{argument}\0' for argument in run.arguments))
    return 0


def summarize_pytest_run(arguments: argparse.Namespace) -> int:
    try:
        report = read_junit_report(arguments.junit_report)
    except FileNotFoundError:
        sys.stdout.write('## :x: pytest wrote no JUnit report, see the job log\n')
        return 1

    context = SummaryContext(
        random_seed=arguments.random_seed,
        workers=arguments.workers,
    )
    coverage = read_coverage_summary()
    sys.stdout.write(render_step_summary(report, coverage, context))
    return 0


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='pytest_ci',
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    verbs = parser.add_subparsers(dest='verb', required=True)

    resolve_parser = verbs.add_parser('resolve', help='print pytest arguments, NUL ended')
    resolve_parser.add_argument('--results-dir', type=Path, required=True)
    resolve_parser.add_argument('--workers', required=True)
    resolve_parser.add_argument('--markers', default='')
    resolve_parser.add_argument('--random-seed', type=parse_random_seed, default=None)
    resolve_parser.add_argument('--pytest-args', type=split_pytest_arguments, default='')

    summarize_parser = verbs.add_parser('summarize', help='print step summary Markdown')
    summarize_parser.add_argument('--junit-report', type=Path, required=True)
    summarize_parser.add_argument('--random-seed', type=int, required=True)
    summarize_parser.add_argument('--workers', required=True)

    return parser


def main() -> int:
    arguments = create_parser().parse_args()
    if arguments.verb == 'resolve':
        return resolve_pytest_run(arguments)

    return summarize_pytest_run(arguments)


if __name__ == '__main__':
    raise SystemExit(main())

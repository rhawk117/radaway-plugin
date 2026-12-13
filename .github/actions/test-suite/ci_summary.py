"""Renders the GitHub step summary of one pytest run as Markdown."""

import html
import platform
import re
from dataclasses import dataclass, field
from importlib.metadata import version
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ci_results import CoverageSummary, JunitReport, Problem, SuiteTotals

BACKTICK = '`'
BACKTICK_RUN = re.compile(r'`+')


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

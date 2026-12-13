"""Reads what a pytest run left behind: its JUnit report and its coverage data."""

from dataclasses import dataclass
from io import StringIO
from itertools import chain
from operator import methodcaller
from typing import TYPE_CHECKING, Literal

from coverage import Coverage
from coverage.exceptions import NoDataError
from defusedxml import ElementTree

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path
    from xml.etree.ElementTree import Element

type ProblemKind = Literal['failure', 'error']

PROBLEM_KINDS: tuple[ProblemKind, ...] = ('failure', 'error')
EXPECTED_FAILURE = 'pytest.xfail'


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

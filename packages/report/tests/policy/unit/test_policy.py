"""A report is signed off only when nothing is pending, empty, open, ungated or still firing."""

import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
from hypothesis import given
from hypothesis import strategies as st
from radaway_report.domain import FINAL_READING, ReportKind, Status
from radaway_report.errors import (
    EmptySectionError,
    MissingFinalReadingError,
    OpenCorrectnessRowError,
    PendingFindingError,
    StillFiringError,
    UngatedFixError,
)
from radaway_report.policy import list_open_rows, list_problems, split_cells
from radaway_testkit.reports import READING, create_finding, create_report

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_report.domain import Finding, Report

CORRECTNESS = '| function | edge case | covered by | verdict |\n|---|---|---|---|\n'
COVERED_ROW = '| load | empty file | test_load_empty | covered |'
OPEN_ROW = '| load | None | - | missing test |'
GATE = 'uv run pytest'
PENDING_ID = 'J1'
FIXED_ID = 'J2'
NO_GATE = ''


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportState:
    pending: bool
    section_filled: bool
    open_row: bool
    fixed: bool
    gated: bool
    read: bool
    still_firing: bool

    def list_findings(self) -> Sequence[Finding]:
        pending = (create_finding(PENDING_ID),) if self.pending else ()
        gate = GATE if self.gated else NO_GATE
        fixed = (create_finding(FIXED_ID, Status.FIXED, gate=gate),) if self.fixed else ()
        return tuple(itertools.chain(pending, fixed))

    def write_sections(self) -> dict[str, str]:
        if not self.section_filled:
            return {}
        row = OPEN_ROW if self.open_row else COVERED_ROW
        return {'correctness': CORRECTNESS + row}

    def build_report(self) -> Report:
        report = create_report(findings=self.list_findings(), sections=self.write_sections())
        readings = {FINAL_READING: READING} if self.read else {}
        residue = (FIXED_ID,) if self.still_firing else ()
        return msgspec.structs.replace(report, readings=readings, residue=residue)

    def expect_problems(self) -> set[type[Exception]]:
        expected: set[type[Exception]] = set()
        if self.pending:
            expected.add(PendingFindingError)

        if not self.section_filled:
            expected.add(EmptySectionError)

        if self.section_filled and self.open_row:
            expected.add(OpenCorrectnessRowError)

        if self.fixed and not self.gated:
            expected.add(UngatedFixError)

        if self.fixed and not self.read:
            expected.add(MissingFinalReadingError)

        if self.fixed and self.still_firing:
            expected.add(StillFiringError)

        return expected


STATES = st.builds(
    ReportState,
    pending=st.booleans(),
    section_filled=st.booleans(),
    open_row=st.booleans(),
    fixed=st.booleans(),
    gated=st.booleans(),
    read=st.booleans(),
    still_firing=st.booleans(),
)


def read_first_cell(row: str) -> str:
    first, *_ = split_cells(row)
    return first


class TestReportPolicy:
    @given(state=STATES)
    def test_exactly_the_unfinished_parts_are_named(self, state: ReportState) -> None:
        problems = list_problems(state.build_report())
        assert {type(problem) for problem in problems} == state.expect_problems()

    def test_a_custom_rule_needs_no_final_reading(self) -> None:
        fixed = create_finding('I1', Status.FIXED, gate='ruff check --show-settings ruff.toml')
        sections = {'correctness': CORRECTNESS + COVERED_ROW}
        report = create_report(ReportKind.RULE, findings=(fixed,), sections=sections)
        assert not tuple(list_problems(report))


def test_a_covered_row_is_not_open() -> None:
    table = (
        CORRECTNESS
        + '| a | x | t | covered |\n| b | y | - | missing test |\n| c | z | - | bug: off by one |'
    )
    functions = map(read_first_cell, list_open_rows(table))
    assert set(functions) == {'b', 'c'}

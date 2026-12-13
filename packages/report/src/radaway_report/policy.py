"""What a report still lacks before it may be signed off."""

import itertools
from typing import TYPE_CHECKING

from radaway_report.domain import FINAL_READING, Status
from radaway_report.errors import (
    EmptySectionError,
    MissingFinalReadingError,
    OpenCorrectnessRowError,
    PendingFindingError,
    StillFiringError,
    UngatedFixError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_report.domain import Finding, Report
    from radaway_report.errors import UnfinishedReportError

TABLE_BORDER = '|'
CORRECTNESS_SECTION = 'correctness'
NO_TABLE = ''
OPEN_VERDICTS = ('missing test', 'bug')


def split_cells(row: str) -> Sequence[str]:
    inner = row.strip(TABLE_BORDER)
    return tuple(cell.strip() for cell in inner.split(TABLE_BORDER))


def check_open_row(row: str) -> bool:
    *_, verdict = split_cells(row)
    return verdict.lower().startswith(OPEN_VERDICTS)


def list_open_rows(table: str) -> Sequence[str]:
    lines = (line.strip() for line in table.splitlines())
    rows = tuple(line for line in lines if line.startswith(TABLE_BORDER))
    return tuple(filter(check_open_row, rows))


def list_pending_problems(pending: Sequence[Finding]) -> Iterator[PendingFindingError]:
    return (PendingFindingError(identifier=finding.identifier) for finding in pending)


def list_section_problems(missing: Sequence[str]) -> Iterator[EmptySectionError]:
    return (EmptySectionError(name=name) for name in missing)


def list_correctness_problems(table: str) -> Iterator[OpenCorrectnessRowError]:
    return (OpenCorrectnessRowError(row=row) for row in list_open_rows(table))


def list_gate_problems(fixed: Sequence[Finding]) -> Iterator[UngatedFixError]:
    ungated = (finding for finding in fixed if not finding.decision.gate)
    return (UngatedFixError(identifier=finding.identifier) for finding in ungated)


def list_reading_problems(
    report: Report, fixed: Sequence[Finding]
) -> Sequence[MissingFinalReadingError]:
    unread = FINAL_READING not in report.readings
    if fixed and report.is_measured and unread:
        return (MissingFinalReadingError(),)
    return ()


def list_residue_problems(
    fixed: Sequence[Finding], residue: Sequence[str]
) -> Iterator[StillFiringError]:
    firing = (finding for finding in fixed if finding.identifier in residue)
    return (StillFiringError(identifier=finding.identifier) for finding in firing)


def list_problems(report: Report) -> Iterator[UnfinishedReportError]:
    fixed = report.list_with_status(Status.FIXED)
    pending = report.list_with_status(Status.PENDING)
    missing = report.list_missing_sections()
    correctness = report.sections.get(CORRECTNESS_SECTION, NO_TABLE)
    return itertools.chain(
        list_pending_problems(pending),
        list_section_problems(missing),
        list_correctness_problems(correctness),
        list_gate_problems(fixed),
        list_reading_problems(report, fixed),
        list_residue_problems(fixed, report.residue),
    )

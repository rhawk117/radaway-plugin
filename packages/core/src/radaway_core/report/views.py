"""The state of a report as the agent reads it after every command."""

from typing import TYPE_CHECKING

from radaway_core.report.domain import Status
from radaway_core.report.policy import list_problems
from radaway_core.report.schemas import ReportState
from radaway_core.util.encoding import format_json

MARKDOWN_SUFFIX = '.md'

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.report.domain import Report


def list_identifiers(report: Report, status: Status) -> Sequence[str]:
    return tuple(finding.identifier for finding in report.list_with_status(status))


def describe_state(report: Report, target: Path) -> ReportState:
    findings = {status.value: list_identifiers(report, status) for status in Status}
    found = list_problems(report)
    problems = tuple(map(str, found))
    markdown = target.with_suffix(MARKDOWN_SUFFIX)
    return ReportState(
        report=str(markdown),
        kind=report.kind,
        findings=findings,
        sections_missing=report.list_missing_sections(),
        problems=problems,
    )


def print_state(state: ReportState) -> None:
    print(format_json(state))

"""The report command line: reports in .radaway/ that refuse early sign-off."""

from typing import TYPE_CHECKING

from radaway_core.cli import Program, create_grouped_app, run_app

from radaway_report.commands import (
    DecideCommand,
    JudgeCommand,
    OpenCommand,
    RecordCommand,
    RereadCommand,
    ShowCommand,
    SurveyCommand,
    VerifyCommand,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = Program(
    name='radaway-report',
    help='Build, decide and verify radaway reports in .radaway/.',
)


def create_report_app() -> App:
    building = (JudgeCommand(), SurveyCommand(), OpenCommand())
    deciding = (DecideCommand(), RecordCommand(), RereadCommand())
    checking = (VerifyCommand(), ShowCommand())
    groups = {'Build a report': building, 'Decide and record': deciding, 'Check': checking}
    return create_grouped_app(PROGRAM, groups)


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM.name, create_report_app(), argv)

"""The radaway command line: check, query, instructions and the report steps under one command."""

from typing import TYPE_CHECKING

from radaway_cli.app import Program, create_app, run_app
from radaway_cli.commands.check import CheckCommand
from radaway_cli.commands.instructions import InstructionsCommand
from radaway_cli.commands.query import QueryCommand
from radaway_cli.commands.report import create_report_app

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = Program(
    name='radaway', help='Find structural debt in Python code, price it and prove it gone.'
)


def create_radaway_app() -> App:
    app = create_app(PROGRAM, (CheckCommand(), QueryCommand(), InstructionsCommand()))
    app.command(create_report_app())
    return app


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM.name, create_radaway_app(), argv)

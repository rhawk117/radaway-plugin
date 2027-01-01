"""The command line of one experiment: an app that is a single command."""

from typing import TYPE_CHECKING

from radaway_cli.app import Program

if TYPE_CHECKING:
    from cyclopts import App
    from radaway_cli.app import Command


def create_single_app(name: str, command: Command) -> App:
    program = Program(name=name, help=command.summary)
    app = program.build_app()
    app.default(command.run)
    return app

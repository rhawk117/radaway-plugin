"""Command-line scaffolding: exit codes, the command menu and the app runner."""

import itertools
import sys
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING, Annotated, Protocol, runtime_checkable

from cyclopts import App, CycloptsError, Parameter
from radaway_core.errors import RadawayError

from radaway_cli.errors import CommandChoiceError, MissingPathError, SubjectMissingError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

FLAG_PREFIX = '-'

type StrayTokens = Annotated[str, Parameter(show=False)]


class ExitCode(IntEnum):
    PASSED = 0
    FAILED = 1
    USAGE = 2


@runtime_checkable
class Command(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def summary(self) -> str: ...

    @property
    def run(self) -> Callable[..., int]: ...


@dataclass(slots=True, kw_only=True, frozen=True)
class CommandMenu:
    app: App

    @property
    def names(self) -> Sequence[str]:
        return tuple(itertools.filterfalse(check_flag, self.app))

    def build_choice_error(self, *tokens: StrayTokens) -> CommandChoiceError:
        return CommandChoiceError(tokens, self.names)


@dataclass(slots=True, kw_only=True, frozen=True)
class Program:
    name: str
    help: str

    def build_app(self) -> App:
        return App(
            name=self.name,
            help=self.help,
            exit_on_error=False,
            print_error=False,
            result_action='return_value',
        )

    def build_menu(self) -> App:
        app = self.build_app()
        app.default(CommandMenu(app=app).build_choice_error)
        return app


def check_flag(name: str) -> bool:
    return name.startswith(FLAG_PREFIX)


def create_app(program: Program, commands: Sequence[Command]) -> App:
    app = program.build_menu()
    for command in commands:
        app.command(command.run, name=command.name, help=command.summary)
    return app


def print_failure(program: str, error: Exception, code: ExitCode) -> ExitCode:
    print(f'{program}: {error}', file=sys.stderr)
    return code


def run_app(program: str, app: App, argv: Sequence[str] | None) -> int:
    try:
        outcome = app(argv)
    except (CycloptsError, MissingPathError, SubjectMissingError) as error:
        return print_failure(program, error, ExitCode.USAGE)
    except RadawayError as error:
        return print_failure(program, error, ExitCode.FAILED)

    if isinstance(outcome, CommandChoiceError):
        return print_failure(program, outcome, ExitCode.USAGE)

    return outcome if isinstance(outcome, int) else ExitCode.PASSED

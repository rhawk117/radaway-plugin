"""Shared command-line scaffolding: exit codes, the command menu and the app runner."""

import itertools
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Protocol, runtime_checkable

from cyclopts import App, CycloptsError, Group, Parameter

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

EXIT_OK = 0
NO_VERSION_FLAGS = ()
NO_NEGATIVE_FLAGS = ()
EXIT_FAILED = 1
EXIT_USAGE = 2

type StrayTokens = Annotated[str, Parameter(show=False)]


@runtime_checkable
class Command(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def summary(self) -> str: ...

    @property
    def run(self) -> Callable[..., int]: ...


def join_choices(names: Sequence[str]) -> str:
    *rest, last = names
    if not rest:
        return last
    return f'{", ".join(rest)} or {last}'


@dataclass(slots=True, kw_only=True, frozen=True)
class CommandMenu:
    program: str
    names: tuple[str, ...]

    def report_problem(self, *tokens: StrayTokens) -> int:
        problem = f'unknown command "{tokens[0]}"' if tokens else 'a command is required'
        print(f'{self.program}: {problem}; choose from {join_choices(self.names)}', file=sys.stderr)
        return EXIT_USAGE


@dataclass(slots=True, kw_only=True, frozen=True)
class Program:
    name: str
    help: str

    def build_app(self) -> App:
        return App(
            name=self.name,
            help=self.help,
            version_flags=NO_VERSION_FLAGS,
            default_parameter=Parameter(negative=NO_NEGATIVE_FLAGS),
            exit_on_error=False,
            print_error=False,
            result_action='return_value',
        )


@dataclass(slots=True, kw_only=True, frozen=True)
class CommandPanel:
    commands: Sequence[Command] = ()
    group: Group | None = None

    def mount(self, app: App) -> None:
        for command in self.commands:
            app.command(command.run, name=command.name, help=command.summary, group=self.group)


def create_paneled_app(program: Program, panels: Sequence[CommandPanel]) -> App:
    app = program.build_app()
    commands = itertools.chain.from_iterable(panel.commands for panel in panels)
    names = tuple(command.name for command in commands)
    app.default(CommandMenu(program=program.name, names=names).report_problem)
    for panel in panels:
        panel.mount(app)
    return app


def build_command_panel(order: int, title: str, commands: Sequence[Command]) -> CommandPanel:
    group = Group(title, sort_key=order)
    return CommandPanel(commands=commands, group=group)


def create_grouped_app(program: Program, groups: Mapping[str, Sequence[Command]]) -> App:
    ordered = enumerate(groups.items())
    panels = tuple(
        build_command_panel(order, title, commands) for order, (title, commands) in ordered
    )
    return create_paneled_app(program, panels)


def create_app(program: Program, commands: Sequence[Command]) -> App:
    return create_paneled_app(program, (CommandPanel(commands=commands),))


def create_single_app(name: str, command: Command) -> App:
    program = Program(name=name, help=command.summary)
    app = program.build_app()
    app.default(command.run)
    return app


def run_app(program: str, app: App, argv: Sequence[str] | None) -> int:
    try:
        code = app(argv)
    except CycloptsError as error:
        print(f'{program}: {error}', file=sys.stderr)
        return EXIT_USAGE
    except RadawayError as error:
        print(f'{program}: {error}', file=sys.stderr)
        return EXIT_FAILED
    return code if isinstance(code, int) else EXIT_OK

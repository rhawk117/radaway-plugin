"""The astgrep command line: apply the rule pack, or run a read-only ast-grep query."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import Program, create_app, run_app
from radaway_core.settings import load_configuration

from radaway_astgrep.query import run_query
from radaway_astgrep.scan import RuleScanner

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = Program(
    name='radaway-astgrep',
    help='The ast-grep that ships with radaway: the rule pack, and read-only queries.',
)

type PathArgument = Annotated[Path, Parameter(help='a file or directory to scan')]
type FilterOption = Annotated[str | None, Parameter(help='run only rules whose id matches')]
type QueryToken = Annotated[
    str, Parameter(help='the arguments ast-grep run or scan takes', allow_leading_hyphen=True)
]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class ScanArguments:
    rule_filter: FilterOption = None


@dataclass(slots=True, kw_only=True, frozen=True)
class ScanCommand:
    name: str = 'scan'
    summary: str = (
        'apply the rule pack to paths and print one JSON hit per line; '
        'exit 1 when a hit has error severity'
    )

    def run(self, *paths: PathArgument, arguments: ScanArguments | None = None) -> int:
        options = arguments or ScanArguments()
        configuration = load_configuration(Path.cwd())
        scanner = RuleScanner(configuration=configuration)
        return scanner.stream(paths, options.rule_filter)


@dataclass(slots=True, kw_only=True, frozen=True)
class QueryCommand:
    name: str = 'query'
    summary: str = (
        'run `ast-grep run` or `ast-grep scan --inline-rules` with these arguments; '
        'rewriting flags are refused'
    )

    def run(self, *tokens: QueryToken) -> int:
        return run_query(tokens)


def create_astgrep_app() -> App:
    return create_app(PROGRAM, (ScanCommand(), QueryCommand()))


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM.name, create_astgrep_app(), argv)

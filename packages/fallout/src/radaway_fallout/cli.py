"""The fallout command line: weigh each function with the tests and test support it drags along."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import EXIT_OK, create_single_app, run_app
from radaway_core.util import format_json

from radaway_fallout.weighing import weigh_package

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = 'radaway-fallout'

type TopOption = Annotated[int, Parameter(help='rows kept per list, 0 keeps all')]
type FilesOption = Annotated[
    tuple[Path, ...], Parameter(help='weigh only functions in these files', consume_multiple=True)
]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class FalloutArguments:
    top: TopOption = 20
    files: FilesOption = ()


@dataclass(slots=True, kw_only=True, frozen=True)
class FalloutCommand:
    name: str = 'fallout'
    summary: str = (
        'Weigh each function with the tests, fixtures and helpers it drags along, as JSON.'
    )

    def run(self, *roots: Path, arguments: FalloutArguments | None = None) -> int:
        options = arguments or FalloutArguments()
        weighed = weigh_package(roots, options.files).keep_top(options.top)
        print(format_json(weighed))
        return EXIT_OK


def create_fallout_app() -> App:
    return create_single_app(PROGRAM, FalloutCommand())


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM, create_fallout_app(), argv)

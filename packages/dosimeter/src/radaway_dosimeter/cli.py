"""The dosimeter command line: take a reading, save it, compare it to an earlier one."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_astgrep import RuleScanner
from radaway_core.cli import EXIT_OK, create_single_app, run_app
from radaway_core.settings import load_configuration

from radaway_dosimeter.scope import build_reading_scope, resolve_paths
from radaway_dosimeter.services import create_dosimeter
from radaway_dosimeter.store import load_reading, save_reading

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

    from radaway_dosimeter.domain import Reading

PROGRAM = 'radaway-dosimeter'

type TestsOption = Annotated[
    tuple[Path, ...], Parameter(help='test directories, judged with the package')
]
type FilesOption = Annotated[
    tuple[Path, ...], Parameter(help='count only these files', consume_multiple=True)
]
type SaveOption = Annotated[Path | None, Parameter(help='write the reading as JSON here')]
type CompareOption = Annotated[Path | None, Parameter(help='an earlier saved reading')]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class ReadingArguments:
    tests: TestsOption = ()
    files: FilesOption = ()
    save: SaveOption = None
    compare: CompareOption = None

    def take_reading(self, packages: Sequence[Path]) -> Reading:
        scope = build_reading_scope(packages=packages, tests=self.tests, files=self.files)
        configuration = load_configuration(Path.cwd())
        dosimeter = create_dosimeter(
            scanner=RuleScanner(configuration=configuration),
            scope=scope,
            packages=resolve_paths(packages),
        )
        return dosimeter.take_reading()

    def describe_reading(self, reading: Reading) -> Sequence[str]:
        lines = reading.describe_lines()
        if self.compare is None:
            return lines
        before = load_reading(self.compare)
        return (*lines, reading.describe_change(before))


@dataclass(slots=True, kw_only=True, frozen=True)
class ReadingCommand:
    name: str = 'read'
    summary: str = (
        'The dose a package absorbed per thousand code lines, graded as radiation sickness.'
    )

    def run(self, *packages: Path, arguments: ReadingArguments | None = None) -> int:
        options = arguments or ReadingArguments()
        reading = options.take_reading(packages)
        lines = options.describe_reading(reading)
        if options.save is not None:
            save_reading(reading, options.save)
        print('\n'.join(lines))
        return EXIT_OK


def create_dosimeter_app() -> App:
    return create_single_app(PROGRAM, ReadingCommand())


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM, create_dosimeter_app(), argv)

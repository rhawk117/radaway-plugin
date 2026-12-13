"""The detect command line: run the cross-file debt detectors over packages and their tests."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import EXIT_OK, create_single_app, run_app
from radaway_core.settings import load_configuration
from radaway_core.util import format_json

from radaway_radengine.corpus import load_corpus
from radaway_radengine.detectors import build_suite

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = 'radaway-detect'

type RootArgument = Annotated[Path, Parameter(help='a package or tests directory')]
type TopOption = Annotated[int, Parameter(help='rows kept per list, 0 keeps all')]
type OnlyOption = Annotated[
    tuple[str, ...], Parameter(help='run only these detectors', consume_multiple=True)
]
type ListFlag = Annotated[bool, Parameter(help='list the detectors and exit')]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class DetectArguments:
    top: TopOption = 20
    only: OnlyOption = ()
    list_detectors: ListFlag = False


def resolve_roots(roots: Sequence[Path]) -> Sequence[Path]:
    return tuple(root.resolve() for root in roots)


def print_json(value: object) -> None:
    print(format_json(value))


@dataclass(slots=True, kw_only=True, frozen=True)
class DetectCommand:
    name: str = 'detect'
    summary: str = 'Run the cross-file debt detectors over packages and their tests, as JSON.'

    def run(self, *roots: RootArgument, arguments: DetectArguments | None = None) -> int:
        options = arguments or DetectArguments()
        configuration = load_configuration(Path.cwd())
        settings = configuration.settings
        suite = build_suite(settings.limits).drop_detectors(settings.disable)
        suite = suite.select_detectors(options.only)
        if options.list_detectors:
            print('\n'.join(suite.detector_names))
            return EXIT_OK

        corpus = load_corpus(resolve_roots(roots), configuration)
        print_json(suite.build_report(corpus, options.top))
        return EXIT_OK


def create_detect_app() -> App:
    return create_single_app(PROGRAM, DetectCommand())


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM, create_detect_app(), argv)

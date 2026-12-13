"""The hotspots command line: rank churn and co-change coupling for one repository."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import EXIT_OK, create_single_app, run_app
from radaway_core.util import format_json

from radaway_history.domain import RankingOptions
from radaway_history.store import create_history_reader

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = 'radaway-hotspots'

type RepositoryArgument = Annotated[Path, Parameter(help='the git repository to read')]
type CommitsOption = Annotated[int, Parameter(help='how many commits back to read')]
type SuffixOption = Annotated[tuple[str, ...], Parameter(help='count only files with this suffix')]
type WidestOption = Annotated[int, Parameter(help='leave wider commits out of the pairs')]
type TopOption = Annotated[int, Parameter(help='rows kept per list')]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class HotspotArguments:
    commits: CommitsOption = 500
    suffix: SuffixOption = ()
    widest_commit: WidestOption = 12
    top: TopOption = 15


@dataclass(slots=True, kw_only=True, frozen=True)
class HotspotCommand:
    name: str = 'hotspots'
    summary: str = 'Churn hotspots and co-change coupling from git history, as JSON.'

    def run(
        self, repository: RepositoryArgument, /, arguments: HotspotArguments | None = None
    ) -> int:
        options = arguments or HotspotArguments()
        history = create_history_reader(repository, options.suffix).read_history(options.commits)
        ranking = RankingOptions(top=options.top, widest_commit=options.widest_commit)
        report = history.build_report(ranking)
        print(format_json(report))
        return EXIT_OK


def create_hotspots_app() -> App:
    return create_single_app(PROGRAM, HotspotCommand())


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM, create_hotspots_app(), argv)

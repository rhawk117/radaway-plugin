"""The placement study command line: read a folder of clones and print the whole report."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import EXIT_OK, create_single_app, run_app

from radaway_placement.listing import build_listing
from radaway_placement.report import render_report
from radaway_placement.results import compute_study
from radaway_placement.rows import build_package_rows
from radaway_placement.study import STUDY_PACKAGES

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

    from radaway_placement.study import StudyPackage

PROGRAM = 'radaway-placement'

type ClonesArgument = Annotated[
    Path, Parameter(help='the folder holding one full clone per package')
]


@dataclass(slots=True, kw_only=True, frozen=True)
class StudyCommand:
    name: str = 'study'
    summary: str = 'Print the placement drift study: tables, verdicts and the drift listing.'
    packages: Sequence[StudyPackage] = STUDY_PACKAGES

    def run(self, clones: ClonesArgument, /) -> int:
        base = clones.resolve()
        rows = tuple(build_package_rows(base, package) for package in self.packages)
        listing = build_listing(base, self.packages[0])
        results = compute_study(rows)
        print(render_report(rows, results, listing), end='')
        return EXIT_OK


def create_study_app(packages: Sequence[StudyPackage] = STUDY_PACKAGES) -> App:
    return create_single_app(PROGRAM, StudyCommand(packages=packages))


def main(
    argv: Sequence[str] | None = None, packages: Sequence[StudyPackage] = STUDY_PACKAGES
) -> int:
    return run_app(PROGRAM, create_study_app(packages), argv)

"""The placement study command line: read a folder of clones and print the whole report."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_cli.app import ExitCode, run_app

from radaway_study.app import create_single_app
from radaway_study.files import read_package_facts
from radaway_study.placement.listing import build_listing
from radaway_study.placement.report import render_report
from radaway_study.placement.results import compute_placement
from radaway_study.placement.rows import build_package_rows
from radaway_study.placement.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

    from radaway_study.placement.study import Study

PROGRAM = 'radaway-placement'

type ClonesArgument = Annotated[
    Path, Parameter(help='the folder holding one full clone per package')
]


@dataclass(slots=True, kw_only=True, frozen=True)
class StudyCommand:
    name: str = 'study'
    summary: str = 'Print the placement drift study: tables, verdicts and the drift listing.'
    study: Study = STUDY

    def run(self, clones: ClonesArgument, /) -> int:
        base = clones.resolve()
        facts = tuple(read_package_facts(base, package) for package in self.study.packages)
        rows = tuple(map(build_package_rows, facts))
        listing = build_listing(base, self.study.listed)
        results = compute_placement(rows)
        print(render_report(facts, results, listing), end='')
        return ExitCode.PASSED


def create_study_app(study: Study = STUDY) -> App:
    return create_single_app(PROGRAM, StudyCommand(study=study))


def main(argv: Sequence[str] | None = None, study: Study = STUDY) -> int:
    return run_app(PROGRAM, create_study_app(study), argv)

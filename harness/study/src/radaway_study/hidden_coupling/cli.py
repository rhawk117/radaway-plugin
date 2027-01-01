"""The hidden coupling command line: read a folder of clones and print the whole report."""

import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_cli.app import ExitCode, run_app

from radaway_study.app import create_single_app
from radaway_study.hidden_coupling.listing import build_pair_listing
from radaway_study.hidden_coupling.report import render_report
from radaway_study.hidden_coupling.rows import build_coupling_rows
from radaway_study.hidden_coupling.runs import compute_coupling_study
from radaway_study.hidden_coupling.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

    from radaway_study.hidden_coupling.study import CouplingStudy

PROGRAM = 'radaway-hidden-coupling'

type ClonesArgument = Annotated[
    Path, Parameter(help='the folder holding one full clone per package')
]


@dataclass(slots=True, kw_only=True, frozen=True)
class StudyCommand:
    name: str = 'study'
    summary: str = 'Print the hidden coupling study: tables, verdicts and the hidden pairs.'
    study: CouplingStudy = STUDY

    def run(self, clones: ClonesArgument, /) -> int:
        base = clones.resolve()
        deciding = tuple(build_coupling_rows(base, package) for package in self.study.deciding)
        beside = tuple(build_coupling_rows(base, package) for package in self.study.beside)
        results = compute_coupling_study(deciding, beside)
        facts = tuple(rows.facts for rows in itertools.chain(deciding, beside))
        listings = tuple(map(build_pair_listing, deciding))
        print(render_report(facts, results, listings), end='')
        return ExitCode.PASSED


def create_study_app(study: CouplingStudy = STUDY) -> App:
    return create_single_app(PROGRAM, StudyCommand(study=study))


def main(argv: Sequence[str] | None = None, study: CouplingStudy = STUDY) -> int:
    return run_app(PROGRAM, create_study_app(study), argv)

"""The test burden command line: read a folder of clones and print the report or the counts."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_cli.app import ExitCode, run_app

from radaway_study.app import create_single_app
from radaway_study.errors import CloneUnreadableError
from radaway_study.test_burden.report import render_counts, render_report
from radaway_study.test_burden.runs import StudyReader, count_study, run_study
from radaway_study.test_burden.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

    from radaway_study.test_burden.study import BurdenStudy

PROGRAM = 'radaway-test-burden'

type ClonesArgument = Annotated[
    Path, Parameter(help='the folder holding one full clone per package')
]
type CountsOption = Annotated[
    bool, Parameter(help='print only the judged and fixed function counts of each package')
]


@dataclass(slots=True, kw_only=True, frozen=True)
class StudyCommand:
    name: str = 'study'
    summary: str = 'Print the test burden study: the verdict, every score and the extra runs.'
    study: BurdenStudy = STUDY

    def render_text(self, base: Path, *, counts: bool) -> str:
        reader = StudyReader(clones=base, study=self.study)
        if counts:
            return render_counts(count_study(reader))

        return render_report(run_study(reader))

    def run(self, clones: ClonesArgument, /, *, counts: CountsOption = False) -> int:
        base = clones.resolve()
        try:
            text = self.render_text(base, counts=counts)
        except CloneUnreadableError as error:
            folder = error.clone.relative_to(base).as_posix()
            message = f'cannot read the clone of {error.package} at {folder}'
            print(f'{PROGRAM}: {message}', file=sys.stderr)
            return ExitCode.FAILED

        print(text, end='')
        return ExitCode.PASSED


def create_study_app(study: BurdenStudy = STUDY) -> App:
    return create_single_app(PROGRAM, StudyCommand(study=study))


def main(argv: Sequence[str] | None = None, study: BurdenStudy = STUDY) -> int:
    return run_app(PROGRAM, create_study_app(study), argv)

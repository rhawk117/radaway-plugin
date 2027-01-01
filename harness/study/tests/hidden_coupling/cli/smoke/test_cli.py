"""The study command line over scratch clones: the report on stdout, a failure on stderr."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_cli.app import ExitCode
from radaway_study.hidden_coupling import main
from radaway_study.hidden_coupling.study import CouplingPackage, CouplingStudy
from radaway_study.packages import StudyPackage
from radaway_testkit.repositories import make_clone_folder

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.repositories import ScratchRepository

DEMO_NAME = 'Demo App'
EDITS = 3
FIRST = 'src/demo/a.py'
SECOND = 'src/demo/b.py'
SEED = MappingProxyType({
    'src/demo/__init__.py': '',
    FIRST: 'value = "seed"\n',
    SECOND: 'other = "seed"\n',
})


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoClones:
    clones: Path
    study: CouplingStudy


def commit_edit_together(repository: ScratchRepository, number: int) -> None:
    repository.commit_files({FIRST: f'value = {number}\n', SECOND: f'other = {number}\n'})


@pytest.fixture
def demo_clones(tmp_path: Path) -> DemoClones:
    repository = make_clone_folder(clones=tmp_path, name=DEMO_NAME)
    repository.create(SEED)
    first = repository.read_head()
    for number in range(EDITS):
        commit_edit_together(repository, number)

    head = repository.read_head()
    package = StudyPackage(
        name=DEMO_NAME, folder=PurePosixPath('src/demo'), measured=head, counted_until=head
    )
    study = CouplingStudy(deciding=(CouplingPackage(package=package, first_commit=first),))
    return DemoClones(clones=tmp_path, study=study)


@dataclass(frozen=True, slots=True, kw_only=True)
class Printed:
    code: int
    out: str
    err: str


def run_command(clones: Path, study: CouplingStudy, capsys: pytest.CaptureFixture[str]) -> Printed:
    code = main((str(clones),), study)
    captured = capsys.readouterr()
    return Printed(code=code, out=captured.out, err=captured.err)


class TestStudyCommand:
    def test_the_report_alone_goes_to_stdout(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        printed = run_command(demo_clones.clones, demo_clones.study, capsys)

        assert printed.code == ExitCode.PASSED
        assert printed.out.startswith('# Hidden coupling study\n\nHeadline: hidden partners ')
        assert not printed.err

    def test_the_report_ends_with_the_hidden_pairs(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        printed = run_command(demo_clones.clones, demo_clones.study, capsys)
        _, _, pairs = printed.out.partition('## Hidden pairs')

        assert '### Demo App' in pairs
        assert f'| `{FIRST}` | `{SECOND}` | {EDITS} | no |' in pairs

    def test_a_second_run_repeats_the_first(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        first = run_command(demo_clones.clones, demo_clones.study, capsys)
        second = run_command(demo_clones.clones, demo_clones.study, capsys)

        assert second == first

    def test_a_folder_without_the_clone_stops_the_run_naming_the_package(
        self, demo_clones: DemoClones, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        empty = tmp_path.joinpath('empty')
        empty.mkdir()
        printed = run_command(empty, demo_clones.study, capsys)

        assert printed.code == ExitCode.FAILED
        assert 'cannot read the clone of Demo App' in printed.err
        assert not printed.out

"""The study command over a scratch clone: report or counts on stdout, failure on stderr."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_cli.app import ExitCode
from radaway_study.packages import StudyPackage
from radaway_study.test_burden.cli import main
from radaway_study.test_burden.study import BurdenStudy
from radaway_testkit.clones import ALPHA_FIXED, BASE, MODULE, create_demo_repository

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoClones:
    clones: Path
    study: BurdenStudy


@dataclass(frozen=True, slots=True, kw_only=True)
class Printed:
    code: int
    out: str
    err: str


@pytest.fixture
def demo_clones(tmp_path: Path) -> DemoClones:
    repository = create_demo_repository(tmp_path, 'demo', BASE)
    measured = repository.read_head()
    repository.write_files({MODULE: ALPHA_FIXED})
    repository.commit_all('fix: wrong step')
    package = StudyPackage(
        name='demo',
        folder=PurePosixPath('src/demo'),
        measured=measured,
        counted_until=repository.read_head(),
    )
    return DemoClones(clones=tmp_path, study=BurdenStudy(deciding=(package,)))


def run_command(
    argv: Sequence[str], study: BurdenStudy, capsys: pytest.CaptureFixture[str]
) -> Printed:
    code = main(argv, study)
    captured = capsys.readouterr()
    return Printed(code=code, out=captured.out, err=captured.err)


class TestStudyCommand:
    def test_the_report_alone_goes_to_stdout(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = (str(demo_clones.clones),)
        printed = run_command(argv, demo_clones.study, capsys)

        assert printed.code == ExitCode.PASSED
        assert printed.out.startswith('# Test burden study\n\nHeadline: inputs cannot be told')
        assert not printed.err

    def test_a_second_run_repeats_the_first(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = (str(demo_clones.clones),)
        first = run_command(argv, demo_clones.study, capsys)
        second = run_command(argv, demo_clones.study, capsys)

        assert second == first

    def test_the_report_holds_no_machine_path(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = (str(demo_clones.clones),)
        printed = run_command(argv, demo_clones.study, capsys)

        assert str(demo_clones.clones) not in printed.out

    def test_counts_only_prints_the_function_counts_without_a_score(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = (str(demo_clones.clones), '--counts')
        printed = run_command(argv, demo_clones.study, capsys)

        assert printed.code == ExitCode.PASSED
        assert '| demo | 2 | 1 |' in printed.out
        assert 'score' not in printed.out.lower()

    def test_a_folder_without_the_clone_stops_the_run_naming_the_package(
        self, demo_clones: DemoClones, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        empty = tmp_path.joinpath('empty')
        empty.mkdir()
        printed = run_command((str(empty),), demo_clones.study, capsys)

        assert printed.code == ExitCode.FAILED
        assert printed.err == 'radaway-test-burden: cannot read the clone of demo at demo\n'
        assert not printed.out

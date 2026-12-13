"""The study command line over a scratch clone: the report on stdout, a failure on stderr."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_placement import main
from radaway_placement.study import StudyPackage
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

DEMO_NAME = 'Demo App'


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoClones:
    clones: Path
    package: StudyPackage


@pytest.fixture
def demo_clones(tmp_path: Path) -> DemoClones:
    root = tmp_path.joinpath(DEMO_NAME)
    root.mkdir()
    repository = ScratchRepository(root=root)
    repository.create({
        'src/demo/__init__.py': '',
        'src/demo/a.py': 'from demo.sub.b import helper\n\nkey = helper(1)\n',
        'src/demo/sub/__init__.py': '',
        'src/demo/sub/b.py': 'def helper(value):\n    return value\n',
    })
    head = repository.runner.run('git', 'rev-parse', 'HEAD').out.strip()
    package = StudyPackage(
        name=DEMO_NAME, folder=PurePosixPath('src/demo'), measured=head, counted_until=head
    )
    return DemoClones(clones=tmp_path, package=package)


class TestStudyCommand:
    def test_the_report_alone_goes_to_stdout(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main((str(demo_clones.clones),), (demo_clones.package,))
        captured = capsys.readouterr()

        assert code == EXIT_OK
        assert captured.out.startswith('# Placement drift study\n\nHeadline: plain drift ')
        assert not captured.err

    def test_two_runs_print_the_same_bytes(
        self, demo_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main((str(demo_clones.clones),), (demo_clones.package,))
        first = capsys.readouterr().out
        main((str(demo_clones.clones),), (demo_clones.package,))

        assert capsys.readouterr().out == first

    def test_a_missing_clone_ends_with_the_message_on_stderr(
        self, demo_clones: DemoClones, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        empty = tmp_path.joinpath('empty')
        empty.mkdir()
        code = main((str(empty),), (demo_clones.package,))
        captured = capsys.readouterr()

        assert code == EXIT_FAILED
        assert 'cannot read the clone of Demo App' in captured.err
        assert not captured.out

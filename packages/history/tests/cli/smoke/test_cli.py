"""The hotspots command line over a real repository, and its refusals."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_history import main
from radaway_history.domain import HistoryReport

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.repositories import ScratchRepository


class TestHotspotsCommand:
    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({'a.py': 'one\n', 'b.md': 'hi\n'})
        scratch_repository.commit_files({'a.py': 'one\ntwo\n'})
        return scratch_repository.root

    @pytest.fixture
    def unborn(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.runner.run('git', 'init', '-q')
        return scratch_repository.root

    def expect_refusal(
        self, repository: Path, reason: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main((str(repository),))
        printed = capsys.readouterr()
        [line] = printed.err.splitlines()
        assert code == EXIT_FAILED
        assert reason in line

    def test_hotspots_print_as_json(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main((str(repository), '--suffix', '.py', '--top', '1'))
        printed = capsys.readouterr()
        report = msgspec.json.decode(printed.out, type=HistoryReport)
        [hotspot] = report.hotspots
        assert code == EXIT_OK
        assert report.commits_read == 2
        assert hotspot.file == 'a.py'

    def test_outside_git_the_command_exits_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.expect_refusal(tmp_path, 'cannot read the history', capsys)

    def test_a_repository_without_commits_exits_one(
        self, unborn: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.expect_refusal(unborn, 'has no commits yet', capsys)

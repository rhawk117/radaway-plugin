"""The history section of a check over a real repository, and its refusals."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_cli.commands.check import CheckReport

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.repositories import ScratchRepository


class TestHistorySection:
    @pytest.fixture
    def package(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({'pkg/a.py': 'one = 1\n', 'b.md': 'hi\n'})
        scratch_repository.commit_files({'pkg/a.py': 'one = 1\ntwo = 2\n'})
        return scratch_repository.root.joinpath('pkg')

    @pytest.fixture
    def unborn(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.runner.run('git', 'init', '-q')
        return scratch_repository.root

    def expect_refusal(self, path: Path, reason: str, capsys: pytest.CaptureFixture[str]) -> None:
        code = main(('check', str(path), '--history', '500'))
        printed = capsys.readouterr()
        [line] = printed.err.splitlines()
        assert code == ExitCode.FAILED
        assert reason in line

    def test_the_repository_around_the_package_is_ranked(
        self, package: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('check', str(package), '--history', '500', '--json'))
        printed = capsys.readouterr()
        history = msgspec.json.decode(printed.out, type=CheckReport).history
        assert code == ExitCode.PASSED
        assert history
        assert history.commits_read == 2
        assert {hotspot.file for hotspot in history.hotspots} == {'pkg/a.py'}

    def test_outside_git_the_command_exits_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.expect_refusal(tmp_path, 'cannot read the history', capsys)

    def test_a_repository_without_commits_exits_one(
        self, unborn: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.expect_refusal(unborn, 'has no commits yet', capsys)

    def test_no_commits_at_all_is_a_usage_error(self, package: Path) -> None:
        assert main(('check', str(package), '--history', '0')) == ExitCode.USAGE

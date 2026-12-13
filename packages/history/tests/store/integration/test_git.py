"""History read from a real git repository, and the refusal outside one."""

from typing import TYPE_CHECKING

import pytest
from radaway_history.domain import RankingOptions
from radaway_history.errors import GitLogError
from radaway_history.store import create_history_reader
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path


class TestGitHistory:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> Path:
        repository = ScratchRepository(root=tmp_path).create({'a.py': 'one\n'})
        repository.commit_files({'a.py': 'one\ntwo\n'})
        repository.commit_files({'notes.md': 'hi\n'})
        return tmp_path

    def test_hotspots_come_from_the_commits(self, repository: Path) -> None:
        history = create_history_reader(repository, ['.py']).read_history(50)
        top, *_ = history.build_report(RankingOptions()).hotspots
        assert top.file == 'a.py'
        assert top.commits == 2
        assert top.lines_changed == 2

    def test_a_directory_outside_git_is_refused(self, tmp_path: Path) -> None:
        outside = tmp_path.joinpath('plain')
        outside.mkdir()
        with pytest.raises(GitLogError):
            create_history_reader(outside, ['.py']).read_history(50)

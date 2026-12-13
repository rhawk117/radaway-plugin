"""git log --numstat output becomes commits of the files that match the suffixes."""

from pathlib import Path

import pytest
from radaway_history.store import HistoryReader, count_changed_lines, split_commits

LOG = '@@commit\n3\t1\tsrc/a.py\n-\t-\tlogo.png\n\n@@commit\n2\t2\tREADME.md\n'


class TestReadCommit:
    @pytest.fixture
    def python_only(self) -> HistoryReader:
        return HistoryReader(git='git', repository=Path(), suffixes=('.py',))

    @pytest.fixture
    def every_file(self) -> HistoryReader:
        return HistoryReader(git='git', repository=Path(), suffixes=())

    def test_the_log_splits_into_commits(self) -> None:
        first, second = split_commits(LOG)
        assert len(first) == 2
        assert len(second) == 1

    def test_binary_rows_count_no_lines(self) -> None:
        assert count_changed_lines('-', '-') == 0

    def test_suffixes_filter_the_files(self, python_only: HistoryReader) -> None:
        commit = python_only.read_commit(next(split_commits(LOG)))
        [file] = commit.files
        assert file == 'src/a.py'
        assert commit.lines[file] == 4

    def test_no_suffixes_keeps_every_file(self, every_file: HistoryReader) -> None:
        commit = every_file.read_commit(next(split_commits(LOG)))
        assert set(commit.files) == {'logo.png', 'src/a.py'}

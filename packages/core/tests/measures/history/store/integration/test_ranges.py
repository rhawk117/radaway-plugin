"""History reads a span of commits in order, and refuses a span it cannot find."""

import os
from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

import pytest
from radaway_core.measures.history.domain import WHOLE_HISTORY, CommitRange, ReadOptions
from radaway_core.measures.history.errors import HistoryUnreadableError
from radaway_core.measures.history.store import create_history_reader
from radaway_testkit.children import ChildRunner
from radaway_testkit.repositories import IDENTITY

if TYPE_CHECKING:
    from collections.abc import Mapping

    from radaway_core.measures.history.store import HistoryReader
    from radaway_testkit.repositories import ScratchRepository

ABSENT_COMMIT = '1' * 40
MALFORMED_COMMIT = 'not-a-commit'


@dataclass(frozen=True, slots=True, kw_only=True)
class CommitIds:
    second: str
    fourth: str


def commit_at(repository: ScratchRepository, files: Mapping[str, str], stamp: str) -> None:
    dated = ChildRunner(cwd=repository.root, env={**os.environ, 'GIT_COMMITTER_DATE': stamp})
    repository.write_files(files)
    repository.runner.run('git', 'add', '-A')
    dated.run('git', *IDENTITY, 'commit', '-qm', 'dated')


@pytest.fixture
def commit_ids(scratch_repository: ScratchRepository) -> CommitIds:
    first = scratch_repository.create({'a.py': 'one\n'}).read_head()
    scratch_repository.commit_files({'b.py': 'one\n'})
    second = scratch_repository.read_head()
    scratch_repository.commit_files({'c.py': 'one\n'})
    scratch_repository.commit_files({'d.py': 'one\n'})
    fourth = scratch_repository.read_head()
    scratch_repository.runner.run('git', 'checkout', '-q', first)
    return CommitIds(second=second, fourth=fourth)


class TestRange:
    @pytest.fixture
    def span_reader(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> HistoryReader:
        span = CommitRange(base=commit_ids.second, tip=commit_ids.fourth)
        return create_history_reader(scratch_repository.root, (), ReadOptions(span=span))

    def test_only_commits_between_the_ends_are_read(self, span_reader: HistoryReader) -> None:
        read = span_reader.read_history(WHOLE_HISTORY).commits
        assert {commit.files for commit in read} == {('d.py',), ('c.py',)}

    def test_a_commit_comes_before_its_parent(self, span_reader: HistoryReader) -> None:
        newest, oldest = span_reader.read_history(WHOLE_HISTORY).commits
        assert set(newest.files) == {'d.py'}
        assert set(oldest.files) == {'c.py'}


class TestRefusedRange:
    def create_reader(self, repository: ScratchRepository, span: CommitRange) -> HistoryReader:
        return create_history_reader(repository.root, (), ReadOptions(span=span))

    def test_a_malformed_base_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=MALFORMED_COMMIT, tip=commit_ids.fourth)
        with pytest.raises(HistoryUnreadableError, match=MALFORMED_COMMIT):
            self.create_reader(scratch_repository, span).read_history(WHOLE_HISTORY)

    def test_a_malformed_tip_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=commit_ids.second, tip=MALFORMED_COMMIT)
        with pytest.raises(HistoryUnreadableError, match=MALFORMED_COMMIT):
            self.create_reader(scratch_repository, span).read_history(WHOLE_HISTORY)

    def test_an_absent_base_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=ABSENT_COMMIT, tip=commit_ids.fourth)
        with pytest.raises(HistoryUnreadableError, match=ABSENT_COMMIT):
            self.create_reader(scratch_repository, span).read_history(WHOLE_HISTORY)

    def test_an_absent_tip_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=commit_ids.second, tip=ABSENT_COMMIT)
        with pytest.raises(HistoryUnreadableError, match=ABSENT_COMMIT):
            self.create_reader(scratch_repository, span).read_history(WHOLE_HISTORY)


class TestMergedOrder:
    children = ('main.py', 'side.py')
    shared = 'shared.py'

    @pytest.fixture
    def reader(self, scratch_repository: ScratchRepository) -> HistoryReader:
        git = scratch_repository.runner
        base = scratch_repository.create({'a.py': 'one\n'}).read_head()
        commit_at(scratch_repository, {'shared.py': 'one\n'}, '2099-01-01T00:00:00')
        git.run('git', 'branch', 'side')
        commit_at(scratch_repository, {'main.py': 'one\n'}, '2020-01-02T00:00:00')
        git.run('git', 'switch', '-q', 'side')
        commit_at(scratch_repository, {'side.py': 'one\n'}, '2020-01-01T00:00:00')
        git.run('git', *IDENTITY, 'merge', '-q', '--no-edit', 'main')
        span = CommitRange(base=base, tip=scratch_repository.read_head())
        return create_history_reader(scratch_repository.root, (), ReadOptions(span=span))

    def test_every_commit_comes_before_its_parents(self, reader: HistoryReader) -> None:
        commits = reader.read_history(WHOLE_HISTORY).commits
        files = chain.from_iterable(commit.files for commit in commits)
        places = {name: place for place, name in enumerate(files)}
        late = {name for name in self.children if places[name] > places[self.shared]}
        assert not late

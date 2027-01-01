"""Which lines a change covers in each file it touches."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.report.spans import LineSpan

if TYPE_CHECKING:
    from radaway_core.report.repository import Repository
    from radaway_testkit.repositories import ScratchRepository


class TestHunks:
    numbered = 'one\ntwo\nthree\nfour\nfive\n'

    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({
            'edited.py': self.numbered,
            'trimmed.py': self.numbered,
            'before.py': self.numbered,
        })
        scratch_repository.runner.run('git', 'mv', 'before.py', 'after.py')
        scratch_repository.write_files({
            'edited.py': 'one\n2\n3\nfour\nfive\nsix\n',
            'trimmed.py': 'one\ntwo\nfive\n',
            'after.py': self.numbered + 'six\n',
            'untracked.py': 'one\ntwo\n',
        })
        return scratch_repository

    def read_only_span(self, repository: Repository, file: str) -> LineSpan:
        hunks = repository.read_hunks('HEAD', (file,))
        [span] = hunks[file]
        return span

    def test_each_run_of_changed_lines_is_one_span(self, opened_repository: Repository) -> None:
        hunks = opened_repository.read_hunks('HEAD', ('edited.py',))
        first, second = hunks['edited.py']
        assert first.start == 2
        assert first.end == 3
        assert second.start == 6
        assert second.end == 6

    @pytest.mark.regression
    def test_the_users_diff_prefixes_do_not_hide_a_change(
        self, opened_repository: Repository, changed_repository: ScratchRepository
    ) -> None:
        changed_repository.runner.run('git', 'config', 'diff.mnemonicPrefix', 'true')
        assert opened_repository.read_hunks('HEAD', ('edited.py',))

    def test_removed_lines_mark_the_line_before_them(self, opened_repository: Repository) -> None:
        span = self.read_only_span(opened_repository, 'trimmed.py')
        assert span == LineSpan(start=2, end=2)

    def test_a_renamed_file_covers_only_its_edited_lines(
        self, opened_repository: Repository
    ) -> None:
        hunks = opened_repository.read_hunks('HEAD', ('before.py', 'after.py'))
        [span] = hunks['after.py']
        assert span.start == 6
        assert span.end == 6

    def test_an_untracked_file_is_covered_whole(self, opened_repository: Repository) -> None:
        span = self.read_only_span(opened_repository, 'untracked.py')
        assert span == LineSpan(start=1, end=2)

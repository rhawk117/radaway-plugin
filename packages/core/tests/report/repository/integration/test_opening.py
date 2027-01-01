"""Opening a repository, naming its revisions and keeping the reports out of its status."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.report.errors import BareRepositoryError, RepositoryUnreadableError
from radaway_core.report.repository import open_repository

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_core.report.repository import Repository
    from radaway_testkit.repositories import ScratchRepository


class TestRevisions:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.runner.run('git', 'tag', 'first')
        scratch_repository.commit_files({'a.py': 'two\n'})
        return scratch_repository

    @pytest.fixture
    def detached_repository(self, changed_repository: ScratchRepository) -> Repository:
        changed_repository.runner.run('git', 'checkout', '-q', '--detach')
        return open_repository(changed_repository.root)

    def test_a_tag_names_the_same_base_as_its_commit(self, opened_repository: Repository) -> None:
        tagged = opened_repository.read_revision('first')
        assert tagged.base == opened_repository.read_revision('HEAD~1').base
        assert tagged.base != tagged.head

    def test_the_checked_out_branch_is_named(self, opened_repository: Repository) -> None:
        assert opened_repository.read_revision('HEAD').branch == 'main'

    def test_a_detached_head_has_no_branch(self, detached_repository: Repository) -> None:
        assert detached_repository.read_revision('HEAD').branch == 'detached'


class TestRefusals:
    @pytest.fixture
    def bare_root(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.runner.run('git', 'init', '-q', '--bare')
        return scratch_repository.root

    def test_a_folder_outside_git_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(RepositoryUnreadableError):
            open_repository(tmp_path)

    def test_a_repository_without_a_worktree_is_refused(self, bare_root: Path) -> None:
        with pytest.raises(BareRepositoryError):
            open_repository(bare_root)


class TestExclusion:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({'a.py': 'one\n'})
        return scratch_repository

    @pytest.fixture
    def linked_repository(self, changed_repository: ScratchRepository) -> Repository:
        changed_repository.runner.run('git', 'worktree', 'add', '-q', '--detach', 'linked')
        return open_repository(changed_repository.root.joinpath('linked'))

    @pytest.fixture
    def exclude(self, changed_repository: ScratchRepository) -> Path:
        return changed_repository.root.joinpath('.git', 'info', 'exclude')

    def test_a_linked_worktree_excludes_reports_in_the_shared_file(
        self, linked_repository: Repository, exclude: Path
    ) -> None:
        linked_repository.register_exclusion()
        assert '.radaway/' in exclude.read_text(encoding='utf-8')

    def test_registering_twice_changes_nothing(
        self, opened_repository: Repository, exclude: Path
    ) -> None:
        opened_repository.register_exclusion()
        before = exclude.read_bytes()
        opened_repository.register_exclusion()
        assert exclude.read_bytes() == before

"""Which files a change touches, whatever their names and wherever the repository was opened."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.report.errors import UnknownRevisionError
from radaway_core.report.repository import open_repository

if TYPE_CHECKING:
    from radaway_core.report.repository import Repository
    from radaway_testkit.repositories import ScratchRepository

PACKAGE = ('pkg',)
EVERYTHING = ('.',)


class TestChangedFiles:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({
            '.gitignore': 'ignored.py\n',
            'pkg/edited.py': 'one\n',
            'pkg/staged.py': 'one\n',
            'pkg/deleted.py': 'one\n',
            'pkg/same.py': 'one\n',
        })
        scratch_repository.write_files({'pkg/staged.py': 'two\n'})
        scratch_repository.runner.run('git', 'add', 'pkg/staged.py')
        scratch_repository.write_files({
            'pkg/edited.py': 'two\n',
            'pkg/untracked.py': 'one\n',
            'pkg/ignored.py': 'one\n',
            'pkg/notes.md': 'one\n',
            'other/untracked.py': 'one\n',
        })
        scratch_repository.root.joinpath('pkg', 'deleted.py').unlink()
        return scratch_repository

    def test_a_folder_scope_lists_its_changed_python_files(
        self, opened_repository: Repository
    ) -> None:
        changed = opened_repository.list_changed('HEAD', PACKAGE)
        assert set(changed) == {'pkg/edited.py', 'pkg/staged.py', 'pkg/untracked.py'}

    def test_a_file_scope_lists_that_file_alone(self, opened_repository: Repository) -> None:
        [changed] = opened_repository.list_changed('HEAD', ('pkg/edited.py',))
        assert changed == 'pkg/edited.py'

    def test_the_root_scope_reaches_every_folder(self, opened_repository: Repository) -> None:
        assert 'other/untracked.py' in opened_repository.list_changed('HEAD', EVERYTHING)

    def test_an_unknown_base_is_refused(self, opened_repository: Repository) -> None:
        with pytest.raises(UnknownRevisionError, match='nosuch'):
            opened_repository.list_changed('nosuch', PACKAGE)

    def test_a_base_that_names_a_file_is_refused(self, opened_repository: Repository) -> None:
        with pytest.raises(UnknownRevisionError):
            opened_repository.list_changed('HEAD:pkg/same.py', PACKAGE)


class TestUnusualNames:
    spaced = 'pkg/unit prices.py'
    quoted = 'pkg/say"hi".py'
    accented = 'pkg/café.py'

    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({self.spaced: 'one\n', self.quoted: 'one\n'})
        scratch_repository.write_files({
            self.spaced: 'one\ntwo\n',
            self.quoted: 'one\ntwo\n',
            self.accented: 'one\n',
        })
        return scratch_repository

    @pytest.mark.regression
    def test_a_changed_file_is_listed_whatever_its_name(
        self, opened_repository: Repository
    ) -> None:
        changed = opened_repository.list_changed('HEAD', PACKAGE)
        assert set(changed) == {self.spaced, self.quoted, self.accented}

    @pytest.mark.regression
    def test_hunks_are_keyed_by_the_name_on_disk(self, opened_repository: Repository) -> None:
        hunks = opened_repository.read_hunks('HEAD', (self.spaced, self.quoted, self.accented))
        assert set(hunks) == {self.spaced, self.quoted, self.accented}


class TestLiteralScopes:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({'pkg/part[1].py': 'one\n', 'pkg/part1.py': 'one\n'})
        scratch_repository.write_files({'pkg/part[1].py': 'two\n', 'pkg/part1.py': 'two\n'})
        return scratch_repository

    @pytest.mark.regression
    def test_a_scope_holding_glob_characters_names_one_file(
        self, opened_repository: Repository
    ) -> None:
        [changed] = opened_repository.list_changed('HEAD', ('pkg/part[1].py',))
        assert changed == 'pkg/part[1].py'


class TestOpenedSubfolder:
    @pytest.fixture
    def opened_repository(self, scratch_repository: ScratchRepository) -> Repository:
        scratch_repository.create({'inner/pkg/a.py': 'one\n', 'pkg/a.py': 'one\n'})
        scratch_repository.write_files({'inner/pkg/a.py': 'one\ntwo\n', 'pkg/a.py': 'two\n'})
        return open_repository(scratch_repository.root.joinpath('inner'))

    @pytest.mark.regression
    def test_files_are_named_from_the_opened_folder(self, opened_repository: Repository) -> None:
        [changed] = opened_repository.list_changed('HEAD', PACKAGE)
        assert changed == 'pkg/a.py'

    @pytest.mark.regression
    def test_hunks_are_keyed_from_the_opened_folder(self, opened_repository: Repository) -> None:
        [file] = opened_repository.read_hunks('HEAD', ('pkg/a.py',))
        assert file == 'pkg/a.py'


class TestRepositoryWithoutCommits:
    @pytest.fixture
    def empty_repository(self, scratch_repository: ScratchRepository) -> Repository:
        scratch_repository.runner.run('git', 'init', '-q', '-b', 'main')
        return open_repository(scratch_repository.root)

    def test_reading_its_revision_is_refused(self, empty_repository: Repository) -> None:
        with pytest.raises(UnknownRevisionError):
            empty_repository.read_revision('HEAD')

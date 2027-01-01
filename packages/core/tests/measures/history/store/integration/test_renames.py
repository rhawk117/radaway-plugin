"""History follows renames, whatever the repository or the machine configures."""

from typing import TYPE_CHECKING

import pygit2
import pytest
from pygit2.enums import ConfigLevel
from radaway_core.measures.history.domain import WHOLE_HISTORY, ReadOptions, Rename
from radaway_core.measures.history.store import create_history_reader

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from radaway_core.measures.history.store import HistoryReader
    from radaway_testkit.repositories import ScratchRepository

EDITED_LINES = 2
SIX_LINES = 'one\ntwo\nthree\nfour\nfive\nsix\n'


@pytest.fixture
def renames_reader(repository: Path) -> HistoryReader:
    return create_history_reader(repository, (), ReadOptions(follow_renames=True))


def read_newest_rename(reader: HistoryReader) -> Rename:
    newest, _ = reader.read_history(WHOLE_HISTORY).commits
    [rename] = newest.renames
    return rename


class TestRenames:
    original = 'old/name.py'
    renamed = 'new/name.py'

    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({self.original: SIX_LINES})
        scratch_repository.write_files({self.renamed: SIX_LINES})
        scratch_repository.runner.run('git', 'rm', '-q', self.original)
        scratch_repository.commit_all()
        return scratch_repository.root

    @pytest.fixture
    def plain_reader(self, repository: Path) -> HistoryReader:
        return create_history_reader(repository, ())

    def test_a_followed_rename_reports_both_names(self, renames_reader: HistoryReader) -> None:
        newest, _ = renames_reader.read_history(WHOLE_HISTORY).commits
        assert set(newest.renames) == {Rename(old=self.original, new=self.renamed)}

    def test_a_pure_rename_counts_no_lines(self, renames_reader: HistoryReader) -> None:
        assert read_newest_rename(renames_reader).lines == 0

    def test_files_keep_both_names_whether_or_not_renames_are_followed(
        self, renames_reader: HistoryReader, plain_reader: HistoryReader
    ) -> None:
        renames_newest, _ = renames_reader.read_history(WHOLE_HISTORY).commits
        plain_newest, _ = plain_reader.read_history(WHOLE_HISTORY).commits
        assert set(plain_newest.files) == {self.original, self.renamed}
        assert set(renames_newest.files) == set(plain_newest.files)
        assert renames_newest.lines == plain_newest.lines

    def test_renames_are_not_detected_by_default(self, plain_reader: HistoryReader) -> None:
        newest, _ = plain_reader.read_history(WHOLE_HISTORY).commits
        assert not newest.renames


class TestRenamesWithOtherSuffix:
    suffixes = ('.py',)

    @pytest.fixture
    def python_only_reader(self, scratch_repository: ScratchRepository) -> HistoryReader:
        scratch_repository.create({'old.py': SIX_LINES})
        scratch_repository.write_files({'new.md': SIX_LINES})
        scratch_repository.runner.run('git', 'rm', '-q', 'old.py')
        scratch_repository.commit_all()
        options = ReadOptions(follow_renames=True)
        return create_history_reader(scratch_repository.root, self.suffixes, options)

    def test_a_rename_to_another_suffix_is_not_reported(
        self, python_only_reader: HistoryReader
    ) -> None:
        newest, _ = python_only_reader.read_history(WHOLE_HISTORY).commits
        assert not newest.renames


class TestRenamesWithGitConfig:
    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({'old.py': SIX_LINES})
        scratch_repository.runner.run('git', 'config', 'diff.renames', 'false')
        scratch_repository.write_files({'new.py': SIX_LINES})
        scratch_repository.runner.run('git', 'rm', '-q', 'old.py')
        scratch_repository.commit_all()
        return scratch_repository.root

    @pytest.mark.regression
    def test_renames_are_followed_when_the_repository_turns_them_off(
        self, renames_reader: HistoryReader
    ) -> None:
        assert read_newest_rename(renames_reader) == Rename(old='old.py', new='new.py')


class TestRenamesWithMachineConfig:
    @pytest.fixture
    def machine_config(self, tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
        home = tmp_path_factory.mktemp('machine')
        home.joinpath('.gitconfig').write_text('[diff]\n\trenames = false\n', encoding='utf-8')
        saved = pygit2.settings.search_path[ConfigLevel.GLOBAL]
        pygit2.settings.search_path[ConfigLevel.GLOBAL] = str(home)
        try:
            yield
        finally:
            pygit2.settings.search_path[ConfigLevel.GLOBAL] = saved

    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({'old.py': SIX_LINES})
        scratch_repository.write_files({'new.py': SIX_LINES})
        scratch_repository.runner.run('git', 'rm', '-q', 'old.py')
        scratch_repository.commit_all()
        return scratch_repository.root

    @pytest.mark.regression
    @pytest.mark.usefixtures('machine_config')
    def test_renames_are_followed_when_the_machine_turns_them_off(
        self, renames_reader: HistoryReader
    ) -> None:
        assert read_newest_rename(renames_reader) == Rename(old='old.py', new='new.py')


class TestRenameWithEdits:
    original = 'old.py'
    renamed = 'new.py'

    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        body = f'{SIX_LINES}seven\neight\n'
        scratch_repository.create({self.original: body})
        scratch_repository.write_files({self.renamed: body.replace('eight', 'ate')})
        scratch_repository.runner.run('git', 'rm', '-q', self.original)
        scratch_repository.commit_all()
        return scratch_repository.root

    def test_a_rename_counts_the_lines_the_edit_changed(
        self, renames_reader: HistoryReader
    ) -> None:
        assert read_newest_rename(renames_reader).lines == EDITED_LINES

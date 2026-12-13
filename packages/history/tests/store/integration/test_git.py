"""History read from a real git repository, and the refusals where there is none to read."""

import os
from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

import pygit2
import pytest
from pygit2.enums import ConfigLevel
from radaway_history.domain import CommitRange, RankingOptions, ReadOptions, Rename
from radaway_history.errors import EmptyHistoryError, HistoryUnreadableError
from radaway_history.store import create_history_reader
from radaway_testkit.children import ChildRunner
from radaway_testkit.repositories import IDENTITY

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

    from radaway_history.domain import History
    from radaway_history.store import HistoryReader
    from radaway_testkit.repositories import ScratchRepository

COMMITS = 50
EDITED_LINES = 2
PYTHON_ONLY = ('.py',)
SIX_LINES = 'one\ntwo\nthree\nfour\nfive\nsix\n'
ABSENT_COMMIT = '1' * 40
MALFORMED_COMMIT = 'not-a-commit'


@dataclass(frozen=True, slots=True, kw_only=True)
class CommitIds:
    second: str
    fourth: str


class TestHotspots:
    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.commit_files({'a.py': 'one\ntwo\n'})
        scratch_repository.commit_files({'notes.md': 'hi\n'})
        reader = create_history_reader(scratch_repository.root, PYTHON_ONLY)
        return reader.read_history(COMMITS)

    def test_hotspots_come_from_the_commits(self, history: History) -> None:
        report = history.build_report(RankingOptions())
        top, *_ = report.hotspots
        assert top.file == 'a.py'
        assert top.commits == 2
        assert top.lines_changed == 2


class TestCommits:
    @pytest.fixture
    def repository(self, scratch_repository: ScratchRepository) -> Path:
        scratch_repository.create({'src/a.py': 'old\n'})
        scratch_repository.commit_files({'src/a.py': 'one\ntwo\nthree\n', 'logo.png': '\0\n'})
        scratch_repository.commit_files({'README.md': 'hi\n'})
        return scratch_repository.root

    @pytest.fixture
    def every_file(self, repository: Path) -> HistoryReader:
        return create_history_reader(repository, ())

    @pytest.fixture
    def python_only(self, repository: Path) -> HistoryReader:
        return create_history_reader(repository, PYTHON_ONLY)

    def test_no_suffixes_keeps_every_file(self, every_file: HistoryReader) -> None:
        newest, middle, first = every_file.read_history(COMMITS).commits
        assert set(newest.files) == {'README.md'}
        assert set(middle.files) == {'logo.png', 'src/a.py'}
        assert set(first.files) == {'src/a.py'}

    def test_a_binary_file_counts_no_lines(self, every_file: HistoryReader) -> None:
        _, middle, _ = every_file.read_history(COMMITS).commits
        assert 'logo.png' in middle.files
        assert middle.lines['logo.png'] == 0

    def test_suffixes_filter_the_files(self, python_only: HistoryReader) -> None:
        _, middle, _ = python_only.read_history(COMMITS).commits
        [file] = middle.files
        assert file == 'src/a.py'
        assert middle.lines[file] == 4

    def test_the_limit_keeps_the_newest_commits(self, every_file: HistoryReader) -> None:
        [newest] = every_file.read_history(1).commits
        assert set(newest.files) == {'README.md'}


def commit_at(repository: ScratchRepository, files: Mapping[str, str], stamp: str) -> None:
    dated = ChildRunner(cwd=repository.root, env={**os.environ, 'GIT_COMMITTER_DATE': stamp})
    repository.write_files(files)
    repository.runner.run('git', 'add', '-A')
    dated.run('git', *IDENTITY, 'commit', '-qm', 'dated')


@pytest.fixture
def renames_reader(repository: Path) -> HistoryReader:
    return create_history_reader(repository, PYTHON_ONLY, ReadOptions(follow_renames=True))


def read_newest_rename(reader: HistoryReader) -> Rename:
    newest, _ = reader.read_history(COMMITS).commits
    [rename] = newest.renames
    return rename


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


class TestSubjects:
    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.write_files({'a.py': 'one\ntwo\n'})
        scratch_repository.runner.run('git', 'add', '-A')
        scratch_repository.runner.run('git', *IDENTITY, 'commit', '-qm', 'second', '-m', 'body')
        return create_history_reader(scratch_repository.root, ()).read_history(COMMITS)

    def test_each_commit_gives_its_subject_line(self, history: History) -> None:
        newest, first = history.commits
        assert newest.subject == 'second'
        assert first.subject == 'base'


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
        return create_history_reader(repository, PYTHON_ONLY)

    def test_a_followed_rename_reports_both_names(self, renames_reader: HistoryReader) -> None:
        newest, _ = renames_reader.read_history(COMMITS).commits
        assert set(newest.renames) == {Rename(old=self.original, new=self.renamed)}

    def test_a_pure_rename_counts_no_lines(self, renames_reader: HistoryReader) -> None:
        assert read_newest_rename(renames_reader).lines == 0

    def test_files_keep_both_names_whether_or_not_renames_are_followed(
        self, renames_reader: HistoryReader, plain_reader: HistoryReader
    ) -> None:
        renames_newest, _ = renames_reader.read_history(COMMITS).commits
        plain_newest, _ = plain_reader.read_history(COMMITS).commits
        assert set(plain_newest.files) == {self.original, self.renamed}
        assert set(renames_newest.files) == set(plain_newest.files)
        assert renames_newest.lines == plain_newest.lines

    def test_renames_are_not_detected_by_default(self, plain_reader: HistoryReader) -> None:
        newest, _ = plain_reader.read_history(COMMITS).commits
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


class TestRange:
    @pytest.fixture
    def span_reader(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> HistoryReader:
        span = CommitRange(base=commit_ids.second, tip=commit_ids.fourth)
        return create_history_reader(scratch_repository.root, (), ReadOptions(span=span))

    def test_only_commits_between_the_ends_are_read(self, span_reader: HistoryReader) -> None:
        read = span_reader.read_history(COMMITS).commits
        assert {commit.files for commit in read} == {('d.py',), ('c.py',)}

    def test_a_commit_comes_before_its_parent(self, span_reader: HistoryReader) -> None:
        newest, oldest = span_reader.read_history(COMMITS).commits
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
            self.create_reader(scratch_repository, span).read_history(COMMITS)

    def test_a_malformed_tip_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=commit_ids.second, tip=MALFORMED_COMMIT)
        with pytest.raises(HistoryUnreadableError, match=MALFORMED_COMMIT):
            self.create_reader(scratch_repository, span).read_history(COMMITS)

    def test_an_absent_base_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=ABSENT_COMMIT, tip=commit_ids.fourth)
        with pytest.raises(HistoryUnreadableError, match=ABSENT_COMMIT):
            self.create_reader(scratch_repository, span).read_history(COMMITS)

    def test_an_absent_tip_is_named_in_the_refusal(
        self, scratch_repository: ScratchRepository, commit_ids: CommitIds
    ) -> None:
        span = CommitRange(base=commit_ids.second, tip=ABSENT_COMMIT)
        with pytest.raises(HistoryUnreadableError, match=ABSENT_COMMIT):
            self.create_reader(scratch_repository, span).read_history(COMMITS)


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
        commits = reader.read_history(COMMITS).commits
        files = chain.from_iterable(commit.files for commit in commits)
        places = {name: place for place, name in enumerate(files)}
        late = {name for name in self.children if places[name] > places[self.shared]}
        assert not late


class TestMergedHistory:
    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.runner.run('git', 'branch', 'side')
        scratch_repository.commit_files({'main.py': 'one\n'})
        scratch_repository.runner.run('git', 'switch', '-q', 'side')
        scratch_repository.commit_files({'side.py': 'one\n'})
        scratch_repository.runner.run('git', *IDENTITY, 'merge', '-q', '--no-edit', '-')
        reader = create_history_reader(scratch_repository.root, ())
        return reader.read_history(COMMITS)

    def test_both_sides_count_without_the_merge_itself(self, history: History) -> None:
        assert len(history.commits) == 3
        assert history.count_touches() == {'a.py': 1, 'side.py': 1, 'main.py': 1}


class TestUnusualNames:
    accented = 'pkg/café.py'
    quoted = 'pkg/say"hi".py'

    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({self.accented: 'one\n', self.quoted: 'one\n'})
        reader = create_history_reader(scratch_repository.root, PYTHON_ONLY)
        return reader.read_history(COMMITS)

    @pytest.mark.regression
    def test_suffixes_match_names_git_would_quote(self, history: History) -> None:
        assert history.count_touches() == {self.accented: 1, self.quoted: 1}


class TestRefusals:
    @pytest.fixture
    def unborn(self, scratch_repository: ScratchRepository) -> HistoryReader:
        scratch_repository.runner.run('git', 'init', '-q')
        return create_history_reader(scratch_repository.root, PYTHON_ONLY)

    @pytest.fixture
    def outside(self, tmp_path: Path) -> HistoryReader:
        return create_history_reader(tmp_path, PYTHON_ONLY)

    def test_a_directory_outside_git_is_refused(self, outside: HistoryReader) -> None:
        with pytest.raises(HistoryUnreadableError):
            outside.read_history(COMMITS)

    def test_a_branch_without_commits_is_refused(self, unborn: HistoryReader) -> None:
        with pytest.raises(EmptyHistoryError):
            unborn.read_history(COMMITS)

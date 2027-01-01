"""History read from a real git repository, and the refusals where there is none to read."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.measures.history.domain import WHOLE_HISTORY, RankingOptions
from radaway_core.measures.history.errors import EmptyHistoryError, HistoryUnreadableError
from radaway_core.measures.history.store import create_history_reader
from radaway_testkit.repositories import IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_core.measures.history.domain import History
    from radaway_core.measures.history.store import HistoryReader
    from radaway_testkit.repositories import ScratchRepository

PYTHON_ONLY = ('.py',)


class TestHotspots:
    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.commit_files({'a.py': 'one\ntwo\n'})
        scratch_repository.commit_files({'notes.md': 'hi\n'})
        reader = create_history_reader(scratch_repository.root, PYTHON_ONLY)
        return reader.read_history(WHOLE_HISTORY)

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
        newest, middle, first = every_file.read_history(WHOLE_HISTORY).commits
        assert set(newest.files) == {'README.md'}
        assert set(middle.files) == {'logo.png', 'src/a.py'}
        assert set(first.files) == {'src/a.py'}

    def test_a_binary_file_counts_no_lines(self, every_file: HistoryReader) -> None:
        _, middle, _ = every_file.read_history(WHOLE_HISTORY).commits
        assert 'logo.png' in middle.files
        assert middle.lines['logo.png'] == 0

    def test_suffixes_filter_the_files(self, python_only: HistoryReader) -> None:
        _, middle, _ = python_only.read_history(WHOLE_HISTORY).commits
        [file] = middle.files
        assert file == 'src/a.py'
        assert middle.lines[file] == 4

    def test_the_limit_keeps_the_newest_commits(self, every_file: HistoryReader) -> None:
        [newest] = every_file.read_history(1).commits
        assert set(newest.files) == {'README.md'}


class TestSubjects:
    @pytest.fixture
    def history(self, scratch_repository: ScratchRepository) -> History:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.write_files({'a.py': 'one\ntwo\n'})
        scratch_repository.runner.run('git', 'add', '-A')
        scratch_repository.runner.run('git', *IDENTITY, 'commit', '-qm', 'second', '-m', 'body')
        return create_history_reader(scratch_repository.root, ()).read_history(WHOLE_HISTORY)

    def test_each_commit_gives_its_subject_line(self, history: History) -> None:
        newest, first = history.commits
        assert newest.subject == 'second'
        assert first.subject == 'base'


class TestSubjectEncodings:
    @pytest.fixture
    def unknown_encoding(self, scratch_repository: ScratchRepository) -> HistoryReader:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.write_files({'a.py': 'one\ntwo\n'})
        scratch_repository.runner.run('git', 'add', '-A')
        scratch_repository.runner.run(
            'git', *IDENTITY, '-c', 'i18n.commitEncoding=no-such-charset', 'commit', '-qm', 'fix'
        )
        return create_history_reader(scratch_repository.root, ())

    @pytest.fixture
    def misfit_bytes(self, scratch_repository: ScratchRepository, tmp_path: Path) -> HistoryReader:
        scratch_repository.create({'a.py': 'one\n'})
        scratch_repository.write_files({'a.py': 'one\ntwo\n'})
        scratch_repository.runner.run('git', 'add', '-A')
        message = tmp_path.joinpath('message.txt')
        message.write_bytes(b'fix caf\xe9\n')
        scratch_repository.runner.run(
            'git', *IDENTITY, '-c', 'i18n.commitEncoding=ascii', 'commit', '-q', '-F', str(message)
        )
        return create_history_reader(scratch_repository.root, ())

    @pytest.mark.regression
    def test_an_unknown_declared_encoding_still_gives_a_subject(
        self, unknown_encoding: HistoryReader
    ) -> None:
        newest, _ = unknown_encoding.read_history(WHOLE_HISTORY).commits
        assert newest.subject == 'fix'

    @pytest.mark.regression
    def test_bytes_that_miss_the_declared_encoding_still_give_a_subject(
        self, misfit_bytes: HistoryReader
    ) -> None:
        newest, _ = misfit_bytes.read_history(WHOLE_HISTORY).commits
        assert newest.subject.startswith('fix caf')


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
        return reader.read_history(WHOLE_HISTORY)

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
        return reader.read_history(WHOLE_HISTORY)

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
            outside.read_history(WHOLE_HISTORY)

    def test_a_branch_without_commits_is_refused(self, unborn: HistoryReader) -> None:
        with pytest.raises(EmptyHistoryError):
            unborn.read_history(WHOLE_HISTORY)

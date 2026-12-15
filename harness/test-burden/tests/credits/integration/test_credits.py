"""A later fix is credited to the measured functions it changed, read from real git."""

import os
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.packages import StudyPackage
from radaway_test_burden.credits import check_source_path, list_fix_credits
from radaway_test_burden.functions import measure_source
from radaway_testkit.children import ChildRunner
from radaway_testkit.repositories import IDENTITY, make_clone_folder

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from radaway_test_burden.credits import FixCredit
    from radaway_test_burden.functions import FunctionMeasure
    from radaway_testkit.repositories import ScratchRepository

MODULE = 'src/demo/mod.py'
FOLDER = PurePosixPath('src/demo')
BASE = """
def alpha(value):
    first = value + 1
    second = first + 1
    return second


def beta(value):
    return value
"""
ALPHA_FIXED = BASE.replace('first + 1', 'first + 2')
BETA_GROWN = BASE.replace('    return value\n', '    value += 1\n    return value\n')
BOTH_CHANGED = ALPHA_FIXED.replace('    return value\n', '    value += 1\n    return value\n')
ALPHA_ANNOTATED = BASE.replace('def alpha(value):', 'def alpha(value: int) -> int:')
ALPHA_ANNOTATION_ADDED = BASE.replace('    first = value + 1', '    first: int = value + 1')
OUTSIDE_FUNCTIONS = BASE + 'LIMIT = 1\n'
NESTED = """
def outer(value):
    def inner(step):
        return step + 1

    return inner(value)
"""
INNER_FIXED = NESTED.replace('step + 1', 'step + 2')
TEST_MODULE = 'src/demo/tests/test_mod.py'
TEST_BODY = 'def test_one():\n    assert 1\n\n\ndef test_two():\n    assert 2\n'
OLDER = '2001-01-01T00:00:00+00:00'
NEWER = '2002-01-01T00:00:00+00:00'
TEST_NAMES = st.sampled_from(('test_a.py', 'a_test.py', 'conftest.py'))
FOLDERS = st.lists(st.sampled_from(('src', 'demo', 'testing')), max_size=3).map(tuple)
TEST_FOLDERS = st.lists(st.sampled_from(('tests', 'test')), min_size=1, max_size=2).map(tuple)


def read_measures(repository: ScratchRepository) -> Sequence[FunctionMeasure]:
    return measure_source(repository.root.joinpath(MODULE).read_text(), MODULE)


def build_package(measured: str, counted_until: str) -> StudyPackage:
    return StudyPackage(name='demo', folder=FOLDER, measured=measured, counted_until=counted_until)


@pytest.fixture
def demo_repository(tmp_path: Path) -> ScratchRepository:
    repository = make_clone_folder(clones=tmp_path, name='demo')
    return repository.create({MODULE: BASE})


@pytest.fixture
def nested_repository(tmp_path: Path) -> ScratchRepository:
    repository = make_clone_folder(clones=tmp_path, name='nested')
    return repository.create({MODULE: NESTED})


def commit_dated(repository: ScratchRepository, subject: str, stamp: str) -> str:
    env = {**os.environ, 'GIT_COMMITTER_DATE': stamp}
    runner = ChildRunner(cwd=repository.root, env=env)
    runner.run('git', 'add', '-A')
    runner.run('git', *IDENTITY, 'commit', '-qm', subject)
    return repository.read_head()


def list_credits_for(
    repository: ScratchRepository, files: Mapping[str, str], subject: str
) -> Sequence[FixCredit]:
    measured = repository.read_head()
    measures = read_measures(repository)
    repository.write_files(files)
    repository.commit_all(subject)
    package = build_package(measured, repository.read_head())
    return list_fix_credits(repository.root, package, measures)


class TestListFixCredits:
    def list_credits_after(
        self, repository: ScratchRepository, text: str, subject: str
    ) -> Sequence[FixCredit]:
        return list_credits_for(repository, {MODULE: text}, subject)

    def test_a_changed_line_is_credited_by_blame(self, demo_repository: ScratchRepository) -> None:
        [credit] = self.list_credits_after(demo_repository, ALPHA_FIXED, 'fix: wrong step')
        assert credit.name == 'alpha'
        assert credit.how == 'blame'
        assert credit.path == MODULE
        assert credit.share == 1.0

    def test_an_added_line_is_credited_by_name(self, demo_repository: ScratchRepository) -> None:
        [credit] = self.list_credits_after(demo_repository, BETA_GROWN, 'fix: beta drops a step')
        assert credit.name == 'beta'
        assert credit.how == 'name'
        assert credit.share == 1.0

    def test_a_commit_that_is_not_a_fix_credits_nothing(
        self, demo_repository: ScratchRepository
    ) -> None:
        assert not self.list_credits_after(demo_repository, ALPHA_FIXED, 'chore: tidy alpha')

    def test_an_annotation_only_change_credits_nothing(
        self, demo_repository: ScratchRepository
    ) -> None:
        assert not self.list_credits_after(demo_repository, ALPHA_ANNOTATED, 'fix: annotate alpha')

    def test_an_added_annotation_credits_nothing(self, demo_repository: ScratchRepository) -> None:
        assert not self.list_credits_after(
            demo_repository, ALPHA_ANNOTATION_ADDED, 'fix: annotate first'
        )

    def test_a_line_outside_any_function_credits_nothing(
        self, demo_repository: ScratchRepository
    ) -> None:
        assert not self.list_credits_after(demo_repository, OUTSIDE_FUNCTIONS, 'fix: add a limit')

    def test_the_share_counts_the_whole_commit(self, demo_repository: ScratchRepository) -> None:
        found = self.list_credits_after(demo_repository, BOTH_CHANGED, 'fix: both')
        shares = {credit.name: credit.share for credit in found}
        assert shares == {'alpha': 2 / 3, 'beta': 1 / 3}


class TestCreditEdges:
    def test_a_nested_function_is_credited_instead_of_its_outer_function(
        self, nested_repository: ScratchRepository
    ) -> None:
        [credit] = list_credits_for(nested_repository, {MODULE: INNER_FIXED}, 'fix: wrong step')
        assert credit.name == 'outer.inner'
        assert credit.how == 'blame'

    def test_a_removed_line_added_after_the_measured_commit_is_credited_by_name(
        self, demo_repository: ScratchRepository
    ) -> None:
        measured = demo_repository.read_head()
        measures = read_measures(demo_repository)
        demo_repository.write_files({MODULE: BETA_GROWN})
        demo_repository.commit_all('chore: grow beta')
        demo_repository.write_files({MODULE: BASE})
        demo_repository.commit_all('fix: beta drops a step')
        package = build_package(measured, demo_repository.read_head())
        [credit] = list_fix_credits(demo_repository.root, package, measures)
        assert credit.name == 'beta'
        assert credit.how == 'name'

    def test_test_file_lines_stay_out_of_the_share(
        self, demo_repository: ScratchRepository
    ) -> None:
        files = {MODULE: ALPHA_FIXED, TEST_MODULE: TEST_BODY}
        [credit] = list_credits_for(demo_repository, files, 'fix: wrong step')
        assert credit.name == 'alpha'
        assert credit.share == 1.0


@dataclass(slots=True, kw_only=True, frozen=True)
class Siblings:
    measured: str
    side: str
    main: str


class TestRepeatedPatches:
    def commit_siblings(
        self, repository: ScratchRepository, side_stamp: str, main_stamp: str
    ) -> Siblings:
        measured = repository.read_head()
        runner = repository.runner
        runner.run('git', 'checkout', '-qb', 'side')
        repository.write_files({MODULE: ALPHA_FIXED})
        side = commit_dated(repository, 'fix: on the side', side_stamp)
        runner.run('git', 'checkout', '-q', 'main')
        repository.write_files({MODULE: ALPHA_FIXED})
        main = commit_dated(repository, 'fix: on main', main_stamp)
        runner.run('git', *IDENTITY, 'merge', '-q', '--no-edit', 'side')
        return Siblings(measured=measured, side=side, main=main)

    def test_two_commits_with_one_patch_credit_a_function_once(
        self, demo_repository: ScratchRepository
    ) -> None:
        measures = read_measures(demo_repository)
        siblings = self.commit_siblings(demo_repository, OLDER, NEWER)
        package = build_package(siblings.measured, demo_repository.read_head())
        found = list_fix_credits(demo_repository.root, package, measures)
        assert len(found) == 1

    def test_the_older_side_commit_is_kept(self, demo_repository: ScratchRepository) -> None:
        measures = read_measures(demo_repository)
        siblings = self.commit_siblings(demo_repository, OLDER, NEWER)
        package = build_package(siblings.measured, demo_repository.read_head())
        [credit] = list_fix_credits(demo_repository.root, package, measures)
        assert credit.commit == siblings.side

    def test_the_older_main_commit_is_kept(self, demo_repository: ScratchRepository) -> None:
        measures = read_measures(demo_repository)
        siblings = self.commit_siblings(demo_repository, NEWER, OLDER)
        package = build_package(siblings.measured, demo_repository.read_head())
        [credit] = list_fix_credits(demo_repository.root, package, measures)
        assert credit.commit == siblings.main

    def test_the_smaller_hex_is_kept_when_both_commits_share_a_time(
        self, demo_repository: ScratchRepository
    ) -> None:
        measures = read_measures(demo_repository)
        siblings = self.commit_siblings(demo_repository, OLDER, OLDER)
        package = build_package(siblings.measured, demo_repository.read_head())
        [credit] = list_fix_credits(demo_repository.root, package, measures)
        assert credit.commit == min(siblings.side, siblings.main)


class TestCheckSourcePath:
    @given(parts=FOLDERS, name=TEST_NAMES)
    @example(parts=('src',), name='conftest.py')
    def test_test_files_are_not_source(self, parts: Sequence[str], name: str) -> None:
        assert not check_source_path('/'.join((*parts, name)))

    @given(parts=TEST_FOLDERS)
    @example(parts=('tests',))
    def test_a_test_folder_is_not_source(self, parts: Sequence[str]) -> None:
        assert not check_source_path('/'.join(('src', *parts, 'mod.py')))

    @given(parts=FOLDERS)
    @example(parts=('src',))
    def test_a_plain_module_is_source(self, parts: Sequence[str]) -> None:
        assert check_source_path('/'.join((*parts, 'mod.py')))

    def test_a_non_python_file_is_not_source(self) -> None:
        assert not check_source_path('src/demo/data.txt')

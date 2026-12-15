"""A later fix is credited to the measured functions it changed, read from real git."""

from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.packages import StudyPackage
from radaway_test_burden.credits import check_source_path, list_fix_credits
from radaway_test_burden.functions import measure_source
from radaway_testkit.repositories import IDENTITY, make_clone_folder

if TYPE_CHECKING:
    from collections.abc import Sequence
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


class TestListFixCredits:
    def list_credits_after(
        self, repository: ScratchRepository, text: str, subject: str
    ) -> Sequence[FixCredit]:
        measured = repository.read_head()
        measures = read_measures(repository)
        repository.write_files({MODULE: text})
        repository.commit_all(subject)
        package = build_package(measured, repository.read_head())
        return list_fix_credits(repository.root, package, measures)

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


class TestRepeatedPatches:
    def test_two_commits_with_one_patch_credit_a_function_once(
        self, demo_repository: ScratchRepository
    ) -> None:
        measured = demo_repository.read_head()
        measures = read_measures(demo_repository)
        runner = demo_repository.runner
        runner.run('git', 'checkout', '-qb', 'side')
        demo_repository.write_files({MODULE: ALPHA_FIXED})
        demo_repository.commit_all('fix: on the side')
        runner.run('git', 'checkout', '-q', 'main')
        demo_repository.write_files({MODULE: ALPHA_FIXED})
        demo_repository.commit_all('fix: on main')
        runner.run('git', *IDENTITY, 'merge', '-q', '--no-edit', 'side')
        package = build_package(measured, demo_repository.read_head())
        found = list_fix_credits(demo_repository.root, package, measures)
        assert len(found) == 1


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

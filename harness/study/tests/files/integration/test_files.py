"""Each non-test file of a package gets its facts, and a file the parser cannot read is named."""

import itertools
from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_study.files import read_package_facts
from radaway_study.packages import StudyPackage
from radaway_testkit.repositories import IDENTITY, ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_study.files import FileFacts, PackageFacts

DEMO_NAME = 'Demo App'
HELPER = 'src/demo/sub/b.py'
CALLER = 'src/demo/a.py'
GUARDED_CALLER = 'src/demo/pkg/c.py'
MOVED_CALLER = 'src/other/a.py'
GONE = 'src/demo/gone.py'
BROKEN = 'src/demo/broken.py'
TEST_FILE = 'src/demo/tests/test_a.py'
HELPER_CHURN = 4
DEMO_FILES = MappingProxyType({
    'src/demo/__init__.py': '',
    CALLER: 'from demo.sub.b import helper\n\nkey = lambda value: helper(value)\n',
    'src/demo/sub/__init__.py': '',
    'src/demo/pkg/__init__.py': '',
    GUARDED_CALLER: (
        'from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from demo.sub.b import helper\n'
    ),
    HELPER: '# a comment\n\ndef helper(value):\n    return value\n',
    GONE: 'ANSWER = 1\n',
    BROKEN: 'def (\n',
    TEST_FILE: 'def test_a():\n    assert True\n',
})


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoStudy:
    clones: Path
    package: StudyPackage


def commit_as(repository: ScratchRepository, subject: str) -> None:
    repository.runner.run('git', 'add', '-A')
    repository.runner.run('git', *IDENTITY, 'commit', '-qm', subject)


def commit_helper_fix(repository: ScratchRepository) -> None:
    repository.write_files({HELPER: 'def helper(value):\n    return value + 1\n'})
    commit_as(repository, 'fix helper bug')


def commit_move_with_deletion(repository: ScratchRepository) -> None:
    repository.root.joinpath(MOVED_CALLER).parent.mkdir()
    repository.runner.run('git', 'mv', CALLER, MOVED_CALLER)
    repository.runner.run('git', 'rm', '-q', GONE)
    commit_as(repository, 'move the caller away and drop gone')


@pytest.fixture
def demo_study(tmp_path: Path) -> DemoStudy:
    root = tmp_path.joinpath(DEMO_NAME)
    root.mkdir()
    repository = ScratchRepository(root=root)
    repository.create(DEMO_FILES)
    measured = repository.read_head()
    commit_helper_fix(repository)
    commit_move_with_deletion(repository)
    package = StudyPackage(
        name=DEMO_NAME,
        folder=PurePosixPath('src/demo'),
        measured=measured,
        counted_until=repository.read_head(),
    )
    return DemoStudy(clones=tmp_path, package=package)


@pytest.fixture
def demo_facts(demo_study: DemoStudy) -> PackageFacts:
    return read_package_facts(demo_study.clones, demo_study.package)


@pytest.fixture
def helper_facts(demo_facts: PackageFacts) -> FileFacts:
    return next(file for file in demo_facts.files if file.path == HELPER)


class TestFacts:
    def test_every_non_test_file_has_facts(self, demo_facts: PackageFacts) -> None:
        paths = {file.path for file in demo_facts.files}

        assert paths == {
            'src/demo/__init__.py',
            'src/demo/sub/__init__.py',
            'src/demo/pkg/__init__.py',
            GUARDED_CALLER,
            CALLER,
            HELPER,
            GONE,
        }

    def test_the_files_are_ordered_by_path(self, demo_facts: PackageFacts) -> None:
        paths = [file.path for file in demo_facts.files]
        misordered = {
            (first, second) for first, second in itertools.pairwise(paths) if first > second
        }

        assert not misordered

    def test_a_file_without_a_finding_weighs_zero(self, demo_facts: PackageFacts) -> None:
        weights = {file.path: file.pack_weight for file in demo_facts.files}

        assert weights[CALLER] > 0
        assert weights[GONE] == 0

    def test_code_lines_count_only_code(self, helper_facts: FileFacts) -> None:
        assert helper_facts.code_lines == 2

    def test_the_module_is_the_dotted_name_the_corpus_uses(self, demo_facts: PackageFacts) -> None:
        corpus_modules = {source.module for source in demo_facts.corpus.code_files}

        assert {file.module for file in demo_facts.files} == corpus_modules

    def test_an_unreadable_file_is_named_instead_of_given_facts(
        self, demo_facts: PackageFacts
    ) -> None:
        assert set(demo_facts.unreadable) == {BROKEN}
        assert BROKEN not in {file.path for file in demo_facts.files}


class TestOutcomes:
    def test_a_later_fix_counts_against_the_file_it_touched(self, demo_facts: PackageFacts) -> None:
        fixes = {file.path: file.outcome.fixes for file in demo_facts.files}

        assert fixes[HELPER] == 1
        assert fixes[GONE] == 0

    def test_later_churn_is_the_lines_changed_by_the_later_commits(
        self, helper_facts: FileFacts
    ) -> None:
        assert helper_facts.outcome.churn == HELPER_CHURN

    def test_a_moved_file_is_followed_to_its_last_name(self, demo_facts: PackageFacts) -> None:
        moved = next(file for file in demo_facts.files if file.path == CALLER)

        assert moved.outcome.last_name == MOVED_CALLER
        assert not moved.deleted

    def test_a_file_missing_at_the_end_is_deleted(self, demo_facts: PackageFacts) -> None:
        deleted = {file.path for file in demo_facts.files if file.deleted}

        assert deleted == {GONE}

    def test_the_deleted_files_are_counted(self, demo_facts: PackageFacts) -> None:
        assert demo_facts.deleted_files == 1

    def test_the_result_names_the_package_it_was_read_from(
        self, demo_study: DemoStudy, demo_facts: PackageFacts
    ) -> None:
        assert demo_facts.package == demo_study.package

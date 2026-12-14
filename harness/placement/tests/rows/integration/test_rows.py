"""Each non-test file of a package gets one row, and a file the parser cannot read is named."""

import itertools
from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_placement.formulas import ModulePlacement
from radaway_placement.rows import build_package_rows
from radaway_placement.study import StudyPackage
from radaway_testkit.repositories import IDENTITY, ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_placement.rows import FileRow, PackageRows

DEMO_NAME = 'Demo App'
HELPER = 'src/demo/sub/b.py'
CALLER = 'src/demo/a.py'
GUARDED_CALLER = 'src/demo/pkg/c.py'
MOVED_CALLER = 'src/other/a.py'
GONE = 'src/demo/gone.py'
BROKEN = 'src/demo/broken.py'
TEST_FILE = 'src/demo/tests/test_a.py'
HELPER_CHURN = 4
UNGUARDED_HELPER = ModulePlacement(importers=1, drift=1, move_gain=1.0, outside_share=1.0)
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
def demo_rows(demo_study: DemoStudy) -> PackageRows:
    return build_package_rows(demo_study.clones, demo_study.package)


@pytest.fixture
def helper_row(demo_rows: PackageRows) -> FileRow:
    return next(row for row in demo_rows.rows if row.file.path == HELPER)


class TestRows:
    def test_every_non_test_file_has_a_row(self, demo_rows: PackageRows) -> None:
        paths = {row.file.path for row in demo_rows.rows}

        assert paths == {
            'src/demo/__init__.py',
            'src/demo/sub/__init__.py',
            'src/demo/pkg/__init__.py',
            GUARDED_CALLER,
            CALLER,
            HELPER,
            GONE,
        }

    def test_the_rows_are_ordered_by_path(self, demo_rows: PackageRows) -> None:
        paths = [row.file.path for row in demo_rows.rows]
        misordered = {
            (first, second) for first, second in itertools.pairwise(paths) if first > second
        }

        assert not misordered

    def test_a_file_without_a_finding_weighs_zero(self, demo_rows: PackageRows) -> None:
        weights = {row.file.path: row.file.pack_weight for row in demo_rows.rows}

        assert weights[CALLER] > 0
        assert weights[GONE] == 0

    def test_code_lines_count_only_code(self, demo_rows: PackageRows) -> None:
        lines = {row.file.path: row.file.code_lines for row in demo_rows.rows}

        assert lines[HELPER] == 2

    def test_the_importer_count_comes_from_the_links(self, demo_rows: PackageRows) -> None:
        importers = {row.file.path: row.file.placement.importers for row in demo_rows.rows}

        assert importers[HELPER] == 2
        assert importers[CALLER] == 0

    def test_the_drift_is_the_distance_to_the_folder_all_importers_share(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.file.placement.drift == 1

    def test_the_move_gain_compares_the_folder_with_the_best_folder(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.file.placement.move_gain == pytest.approx(1.0)

    def test_the_outside_share_counts_the_links_to_other_folders(self, helper_row: FileRow) -> None:
        assert helper_row.file.placement.outside_share == pytest.approx(1.0)

    def test_the_unguarded_placement_leaves_out_a_type_checking_import(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.file.unguarded == UNGUARDED_HELPER

    def test_an_unreadable_file_is_named_instead_of_given_a_row(
        self, demo_rows: PackageRows
    ) -> None:
        assert set(demo_rows.unreadable) == {BROKEN}
        assert BROKEN not in {row.file.path for row in demo_rows.rows}


class TestOutcomes:
    def test_a_later_fix_counts_against_the_file_it_touched(self, demo_rows: PackageRows) -> None:
        fixes = {row.file.path: row.outcome.fixes for row in demo_rows.rows}

        assert fixes[HELPER] == 1
        assert fixes[GONE] == 0

    def test_later_churn_is_the_lines_changed_by_the_later_commits(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.outcome.churn == HELPER_CHURN

    def test_a_moved_file_is_followed_to_its_last_name(self, demo_rows: PackageRows) -> None:
        moved = next(row for row in demo_rows.rows if row.file.path == CALLER)

        assert moved.outcome.last_name == MOVED_CALLER
        assert not moved.deleted

    def test_a_file_missing_at_the_end_is_deleted(self, demo_rows: PackageRows) -> None:
        deleted = {row.file.path for row in demo_rows.rows if row.deleted}

        assert deleted == {GONE}

    def test_the_result_names_the_package_it_was_read_from(
        self, demo_study: DemoStudy, demo_rows: PackageRows
    ) -> None:
        assert demo_rows.package == demo_study.package

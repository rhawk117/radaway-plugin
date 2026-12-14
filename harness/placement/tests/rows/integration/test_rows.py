"""Each non-test file of a package gets one row, and a file the parser cannot read is named."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_placement.formulas import ModulePlacement
from radaway_placement.rows import build_package_rows
from radaway_study.files import read_package_facts
from radaway_study.packages import StudyPackage
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_placement.rows import FileRow, PackageRows

DEMO_NAME = 'Demo App'
HELPER = 'src/demo/sub/b.py'
CALLER = 'src/demo/a.py'
GUARDED_CALLER = 'src/demo/pkg/c.py'
GONE = 'src/demo/gone.py'
BROKEN = 'src/demo/broken.py'
TEST_FILE = 'src/demo/tests/test_a.py'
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


@pytest.fixture
def demo_study(tmp_path: Path) -> DemoStudy:
    root = tmp_path.joinpath(DEMO_NAME)
    root.mkdir()
    repository = ScratchRepository(root=root)
    repository.create(DEMO_FILES)
    head = repository.read_head()
    package = StudyPackage(
        name=DEMO_NAME,
        folder=PurePosixPath('src/demo'),
        measured=head,
        counted_until=head,
    )
    return DemoStudy(clones=tmp_path, package=package)


@pytest.fixture
def demo_rows(demo_study: DemoStudy) -> PackageRows:
    facts = read_package_facts(demo_study.clones, demo_study.package)
    return build_package_rows(facts)


@pytest.fixture
def helper_row(demo_rows: PackageRows) -> FileRow:
    return next(row for row in demo_rows.rows if row.facts.path == HELPER)


class TestRows:
    def test_every_non_test_file_has_a_row(self, demo_rows: PackageRows) -> None:
        paths = {row.facts.path for row in demo_rows.rows}

        assert paths == {
            'src/demo/__init__.py',
            'src/demo/sub/__init__.py',
            'src/demo/pkg/__init__.py',
            GUARDED_CALLER,
            CALLER,
            HELPER,
            GONE,
        }

    def test_the_importer_count_comes_from_the_links(self, demo_rows: PackageRows) -> None:
        importers = {row.facts.path: row.placement.importers for row in demo_rows.rows}

        assert importers[HELPER] == 2
        assert importers[CALLER] == 0

    def test_the_drift_is_the_distance_to_the_folder_all_importers_share(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.placement.drift == 1

    def test_the_move_gain_compares_the_folder_with_the_best_folder(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.placement.move_gain == pytest.approx(1.0)

    def test_the_outside_share_counts_the_links_to_other_folders(self, helper_row: FileRow) -> None:
        assert helper_row.placement.outside_share == pytest.approx(1.0)

    def test_the_unguarded_placement_leaves_out_a_type_checking_import(
        self, helper_row: FileRow
    ) -> None:
        assert helper_row.unguarded == UNGUARDED_HELPER

    def test_an_unreadable_file_is_named_instead_of_given_a_row(
        self, demo_rows: PackageRows
    ) -> None:
        assert set(demo_rows.unreadable) == {BROKEN}
        assert BROKEN not in {row.facts.path for row in demo_rows.rows}

    def test_the_facts_come_from_the_shared_package(
        self, demo_study: DemoStudy, demo_rows: PackageRows
    ) -> None:
        facts = read_package_facts(demo_study.clones, demo_study.package)

        assert {row.facts for row in demo_rows.rows} == set(facts.files)
        assert set(demo_rows.unreadable) == set(facts.unreadable)
        assert demo_rows.deleted_files == facts.deleted_files

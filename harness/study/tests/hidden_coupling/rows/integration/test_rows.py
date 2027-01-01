"""Each non-test module of a package gets a row with its hidden coupling, read from real git."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_study.files import read_package_facts
from radaway_study.hidden_coupling.rows import build_coupling_rows
from radaway_study.hidden_coupling.study import CouplingPackage
from radaway_study.packages import StudyPackage
from radaway_testkit.repositories import make_clone_folder

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_study.hidden_coupling.rows import CouplingRow, CouplingRows
    from radaway_testkit.repositories import ScratchRepository

DEMO_NAME = 'Demo App'
FIRST = 'src/demo/a.py'
GUARDED = 'src/demo/b.py'
RUNTIME = 'src/demo/d.py'
EDITS = 3
DEMO_FILES = MappingProxyType({
    'src/demo/__init__.py': '',
    FIRST: 'value = "seed"\n',
    GUARDED: (
        'from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from demo.a import value\n'
    ),
    RUNTIME: 'from demo.a import value\n',
})


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoStudy:
    clones: Path
    package: CouplingPackage


def commit_edit_together(repository: ScratchRepository, number: int) -> None:
    repository.commit_files({
        FIRST: f'value = {number}\n',
        GUARDED: DEMO_FILES[GUARDED] + f'# {number}\n',
        RUNTIME: DEMO_FILES[RUNTIME] + f'# {number}\n',
    })


@pytest.fixture
def demo_study(tmp_path: Path) -> DemoStudy:
    repository = make_clone_folder(clones=tmp_path, name=DEMO_NAME)
    repository.create(DEMO_FILES)
    first = repository.read_head()
    for number in range(EDITS):
        commit_edit_together(repository, number)

    head = repository.read_head()
    package = StudyPackage(
        name=DEMO_NAME, folder=PurePosixPath('src/demo'), measured=head, counted_until=head
    )
    return DemoStudy(clones=tmp_path, package=CouplingPackage(package=package, first_commit=first))


@pytest.fixture
def demo_rows(demo_study: DemoStudy) -> CouplingRows:
    return build_coupling_rows(demo_study.clones, demo_study.package)


def find_row(rows: CouplingRows, path: str) -> CouplingRow:
    return next(row for row in rows.rows if row.facts.path == path)


class TestCouplingRows:
    def test_every_non_test_module_has_a_row(self, demo_rows: CouplingRows) -> None:
        paths = {row.facts.path for row in demo_rows.rows}

        assert paths == {'src/demo/__init__.py', FIRST, GUARDED, RUNTIME}

    def test_the_past_commits_leave_out_the_first_commit(self, demo_rows: CouplingRows) -> None:
        assert find_row(demo_rows, FIRST).coupling.past_commits == EDITS

    def test_a_module_that_imports_under_type_checking_still_counts_as_visible(
        self, demo_rows: CouplingRows
    ) -> None:
        coupling = find_row(demo_rows, FIRST).coupling

        assert coupling.hidden_partners == 0
        assert coupling.visible_partners == 2

    def test_the_unguarded_coupling_leaves_out_the_type_checking_import(
        self, demo_rows: CouplingRows
    ) -> None:
        coupling = find_row(demo_rows, FIRST).unguarded

        assert coupling.hidden_partners == 1
        assert coupling.visible_partners == 1

    def test_partners_that_import_nothing_between_them_are_hidden(
        self, demo_rows: CouplingRows
    ) -> None:
        assert find_row(demo_rows, GUARDED).coupling.hidden_partners == 1

    def test_the_facts_come_from_the_shared_package(
        self, demo_study: DemoStudy, demo_rows: CouplingRows
    ) -> None:
        facts = read_package_facts(demo_study.clones, demo_study.package.package)

        assert {row.facts for row in demo_rows.rows} == set(facts.files)

"""The three formulas follow the README: drift, move gain and outside share."""

from typing import TYPE_CHECKING

import pytest
from radaway_placement.formulas import measure_placements
from radaway_placement.links import Link
from radaway_testkit.corpora import build_corpus

if TYPE_CHECKING:
    from collections.abc import Collection

    from radaway_placement.formulas import ModulePlacement

DEEP = 'a.b.c.deep'
DEEP_PATH = 'a/b/c/deep.py'
TOP = 'top'
TOP_PATH = 'top.py'
PAIR_PATHS = ('pkg/one.py', 'pkg/two.py')
PAIR_LINK = Link(importer='pkg.two', imported='pkg.one')


def make_link(importer: str, imported: str) -> Link:
    return Link(importer=importer, imported=imported)


def find_placements(paths: Collection[str], links: Collection[Link]) -> dict[str, ModulePlacement]:
    corpus = build_corpus(dict.fromkeys(paths, ''))
    return measure_placements(corpus.code_files, links)


def find_placement(paths: Collection[str], links: Collection[Link], module: str) -> ModulePlacement:
    placed = find_placements(paths, links)
    return placed[module]


@pytest.fixture(scope='class')
def deep_imported_from_top() -> dict[str, ModulePlacement]:
    return find_placements((DEEP_PATH, TOP_PATH), {make_link(TOP, DEEP)})


@pytest.fixture(scope='class')
def deep_importing_top() -> dict[str, ModulePlacement]:
    return find_placements((DEEP_PATH, TOP_PATH), {make_link(DEEP, TOP)})


@pytest.fixture(scope='class')
def pair_in_one_folder() -> dict[str, ModulePlacement]:
    return find_placements(PAIR_PATHS, {PAIR_LINK})


class TestPlainDrift:
    def test_a_file_three_folders_deep_imported_from_the_top_has_a_drift_of_three(
        self, deep_imported_from_top: dict[str, ModulePlacement]
    ) -> None:
        assert deep_imported_from_top[DEEP].drift == 3

    def test_a_module_with_no_importer_has_no_drift(
        self, deep_importing_top: dict[str, ModulePlacement]
    ) -> None:
        assert deep_importing_top[DEEP].drift is None

    def test_a_module_with_importers_in_its_own_folder_scores_zero_not_none(
        self, pair_in_one_folder: dict[str, ModulePlacement]
    ) -> None:
        assert pair_in_one_folder['pkg.one'].drift == 0

    init_paths = ('pkg/__init__.py', TOP_PATH)
    init_links = frozenset({make_link(TOP, 'pkg')})
    spread_paths = ('a/b/x/used.py', 'a/b/y/one.py', 'a/b/z/two.py')
    spread_links = frozenset({
        make_link('a.b.y.one', 'a.b.x.used'),
        make_link('a.b.z.two', 'a.b.x.used'),
    })

    def test_the_package_init_sits_in_its_package_folder(self) -> None:
        assert find_placement(self.init_paths, self.init_links, 'pkg').drift == 1

    def test_the_drift_reaches_the_deepest_common_folder_of_the_importers(self) -> None:
        placed = find_placement(self.spread_paths, self.spread_links, 'a.b.x.used')
        assert placed.drift == 1


class TestMoveGain:
    def test_one_importer_gives_the_plain_drift(
        self, deep_imported_from_top: dict[str, ModulePlacement]
    ) -> None:
        placed = deep_imported_from_top[DEEP]
        assert placed.move_gain == placed.drift

    def test_a_module_with_no_importer_has_no_move_gain(
        self, deep_importing_top: dict[str, ModulePlacement]
    ) -> None:
        assert deep_importing_top[DEEP].move_gain is None

    def test_a_module_already_in_the_best_folder_gains_nothing(
        self, pair_in_one_folder: dict[str, ModulePlacement]
    ) -> None:
        assert pair_in_one_folder['pkg.one'].move_gain == 0

    nested_paths = ('pkg/a/x/used.py', 'pkg/b/y/one.py', 'pkg/b/z/two.py')
    nested_links = frozenset({
        make_link('pkg.b.y.one', 'pkg.a.x.used'),
        make_link('pkg.b.z.two', 'pkg.a.x.used'),
    })

    def test_a_folder_that_only_holds_folders_is_a_candidate(self) -> None:
        placed = find_placement(self.nested_paths, self.nested_links, 'pkg.a.x.used')
        assert placed.move_gain == 3


class TestOutsideShare:
    home_paths = (*PAIR_PATHS, 'pkg/three.py')
    home_links = frozenset({PAIR_LINK, make_link('pkg.one', 'pkg.three')})
    no_links = frozenset[Link]()
    split_paths = (*PAIR_PATHS, 'other/three.py')
    split_links = frozenset({PAIR_LINK, make_link('pkg.one', 'other.three')})

    def test_links_that_all_stay_in_the_folder_share_nothing_outside(self) -> None:
        assert find_placement(self.home_paths, self.home_links, 'pkg.one').outside_share == 0

    def test_a_module_with_no_link_has_no_outside_share(self) -> None:
        assert find_placement(PAIR_PATHS, self.no_links, 'pkg.one').outside_share is None

    def test_links_in_either_direction_count(self) -> None:
        placed = find_placement(self.split_paths, self.split_links, 'pkg.one')
        assert placed.outside_share == 0.5


class TestCounting:
    trio_paths = (*PAIR_PATHS, 'pkg/three.py')
    trio_links = frozenset({PAIR_LINK, make_link('pkg.three', 'pkg.one')})
    tested_paths = ('pkg/one.py', 'tests/test_one.py')
    tested_links = frozenset({make_link('tests.test_one', 'pkg.one')})
    no_paths = ()
    no_links = frozenset[Link]()

    def test_importers_are_distinct_modules(self) -> None:
        assert find_placement(self.trio_paths, self.trio_links, 'pkg.one').importers == 2

    def test_test_modules_are_not_placed_nor_counted_as_importers(self) -> None:
        placed = find_placements(self.tested_paths, self.tested_links)
        assert set(placed) == {'pkg.one'}
        assert placed['pkg.one'].importers == 0

    def test_an_empty_corpus_places_nothing(self) -> None:
        assert find_placements(self.no_paths, self.no_links) == {}

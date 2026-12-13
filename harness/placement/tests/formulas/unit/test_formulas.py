"""The three formulas follow the README: drift, move gain and outside share."""

import ast

from radaway_placement.formulas import measure_placements
from radaway_placement.links import Link
from radaway_radengine.corpus.domain import Corpus, SourceFile

DEEP = 'a.b.c.deep'
DEEP_PATH = 'a/b/c/deep.py'
TOP = 'top'


def build_module(path: str) -> str:
    stem = path.removesuffix('.py').split('/')
    return '.'.join(stem[:-1] if stem[-1] == '__init__' else stem)


def build_source(path: str) -> SourceFile:
    return SourceFile(
        path=path,
        module=build_module(path),
        tree=ast.parse(''),
        text='',
        is_test=path.startswith('tests/'),
    )


def build_corpus(*paths: str) -> Corpus:
    sources = map(build_source, paths)
    return Corpus(files=tuple(sources))


def make_link(importer: str, imported: str) -> Link:
    return Link(importer=importer, imported=imported)


class TestPlainDrift:
    def test_a_file_three_folders_deep_imported_from_the_top_has_a_drift_of_three(self) -> None:
        corpus = build_corpus(DEEP_PATH, 'top.py')
        placed = measure_placements(corpus.code_files, {make_link(TOP, DEEP)})
        assert placed[DEEP].drift == 3

    def test_a_module_with_no_importer_has_no_drift(self) -> None:
        corpus = build_corpus(DEEP_PATH, 'top.py')
        placed = measure_placements(corpus.code_files, {make_link(DEEP, TOP)})
        assert placed[DEEP].drift is None

    def test_a_module_with_importers_in_its_own_folder_scores_zero_not_none(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py')
        placed = measure_placements(corpus.code_files, {make_link('pkg.two', 'pkg.one')})
        assert placed['pkg.one'].drift == 0

    def test_the_package_init_sits_in_its_package_folder(self) -> None:
        corpus = build_corpus('pkg/__init__.py', 'top.py')
        placed = measure_placements(corpus.code_files, {make_link(TOP, 'pkg')})
        assert placed['pkg'].drift == 1

    def test_the_drift_reaches_the_deepest_common_folder_of_the_importers(self) -> None:
        corpus = build_corpus('a/b/x/used.py', 'a/b/y/one.py', 'a/b/z/two.py')
        links = {make_link('a.b.y.one', 'a.b.x.used'), make_link('a.b.z.two', 'a.b.x.used')}
        placed = measure_placements(corpus.code_files, links)
        assert placed['a.b.x.used'].drift == 1


class TestMoveGain:
    def test_one_importer_gives_the_plain_drift(self) -> None:
        corpus = build_corpus(DEEP_PATH, 'top.py')
        placed = measure_placements(corpus.code_files, {make_link(TOP, DEEP)})
        assert placed[DEEP].move_gain == placed[DEEP].drift

    def test_a_module_with_no_importer_has_no_move_gain(self) -> None:
        corpus = build_corpus(DEEP_PATH, 'top.py')
        placed = measure_placements(corpus.code_files, {make_link(DEEP, TOP)})
        assert placed[DEEP].move_gain is None

    def test_a_module_already_in_the_best_folder_gains_nothing(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py')
        placed = measure_placements(corpus.code_files, {make_link('pkg.two', 'pkg.one')})
        assert placed['pkg.one'].move_gain == 0

    def test_a_folder_that_only_holds_folders_is_a_candidate(self) -> None:
        corpus = build_corpus('pkg/a/x/used.py', 'pkg/b/y/one.py', 'pkg/b/z/two.py')
        links = {make_link('pkg.b.y.one', 'pkg.a.x.used'), make_link('pkg.b.z.two', 'pkg.a.x.used')}
        placed = measure_placements(corpus.code_files, links)
        assert placed['pkg.a.x.used'].move_gain == 3


class TestOutsideShare:
    def test_links_that_all_stay_in_the_folder_share_nothing_outside(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py', 'pkg/three.py')
        links = {make_link('pkg.two', 'pkg.one'), make_link('pkg.one', 'pkg.three')}
        placed = measure_placements(corpus.code_files, links)
        assert placed['pkg.one'].outside_share == 0

    def test_a_module_with_no_link_has_no_outside_share(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py')
        placed = measure_placements(corpus.code_files, set())
        assert placed['pkg.one'].outside_share is None

    def test_links_in_either_direction_count(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py', 'other/three.py')
        links = {make_link('pkg.two', 'pkg.one'), make_link('pkg.one', 'other.three')}
        placed = measure_placements(corpus.code_files, links)
        assert placed['pkg.one'].outside_share == 0.5


class TestCounting:
    def test_importers_are_distinct_modules(self) -> None:
        corpus = build_corpus('pkg/one.py', 'pkg/two.py', 'pkg/three.py')
        links = {make_link('pkg.two', 'pkg.one'), make_link('pkg.three', 'pkg.one')}
        placed = measure_placements(corpus.code_files, links)
        assert placed['pkg.one'].importers == 2

    def test_test_modules_are_not_placed_nor_counted_as_importers(self) -> None:
        corpus = build_corpus('pkg/one.py', 'tests/test_one.py')
        placed = measure_placements(corpus.code_files, {make_link('tests.test_one', 'pkg.one')})
        assert set(placed) == {'pkg.one'}
        assert placed['pkg.one'].importers == 0

    def test_an_empty_corpus_places_nothing(self) -> None:
        assert measure_placements(build_corpus().code_files, set()) == {}

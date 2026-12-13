"""Import links follow the README defaults: submodules, re-exports, tests and type checking."""

import ast
import textwrap
from types import MappingProxyType
from typing import TYPE_CHECKING

from radaway_placement.links import Link, read_links
from radaway_radengine.corpus.domain import Corpus, SourceFile

if TYPE_CHECKING:
    from collections.abc import Mapping

TESTS_FOLDER = 'tests/'
USER = 'pkg.user'
PACKAGE_FILES = MappingProxyType({
    'pkg/__init__.py': 'from pkg.sub import helper\n',
    'pkg/sub.py': 'def helper() -> int:\n    return 1\n',
    'pkg/other.py': 'def other() -> int:\n    return 2\n',
})


def build_module(path: str) -> str:
    stem = path.removesuffix('.py').split('/')
    return '.'.join(stem[:-1] if stem[-1] == '__init__' else stem)


def build_source(path: str, text: str) -> SourceFile:
    code = textwrap.dedent(text)
    return SourceFile(
        path=path,
        module=build_module(path),
        tree=ast.parse(code),
        text=code,
        is_test=path.startswith(TESTS_FOLDER),
    )


def build_corpus(files: Mapping[str, str]) -> Corpus:
    merged = {**PACKAGE_FILES, **files}
    sources = (build_source(path, text) for path, text in merged.items())
    return Corpus(files=tuple(sources))


def make_link(importer: str, imported: str) -> Link:
    return Link(importer=importer, imported=imported)


class TestSubmoduleImports:
    def test_importing_a_submodule_from_its_package_links_the_submodule_only(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'from pkg import sub\n'})
        assert read_links(corpus) >= {make_link(USER, 'pkg.sub')}
        assert make_link(USER, 'pkg') not in read_links(corpus)

    def test_importing_a_submodule_with_a_name_links_both(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'from pkg import sub, thing\n'})
        assert {make_link(USER, 'pkg.sub'), make_link(USER, 'pkg')} <= read_links(corpus)

    def test_importing_a_reexported_name_links_the_init_file(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'from pkg import helper\n'})
        assert make_link(USER, 'pkg') in read_links(corpus)

    def test_a_relative_submodule_import_links_the_submodule_only(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'from . import other\n'})
        assert make_link(USER, 'pkg.other') in read_links(corpus)
        assert make_link(USER, 'pkg') not in read_links(corpus)

    def test_a_star_import_links_the_package(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'from pkg import *\n'})
        assert make_link(USER, 'pkg') in read_links(corpus)

    def test_an_import_inside_a_function_counts(self) -> None:
        corpus = build_corpus({'pkg/user.py': 'def f():\n    import pkg.other\n'})
        assert make_link(USER, 'pkg.other') in read_links(corpus)

    def test_a_repeated_import_is_one_link(self) -> None:
        text = 'import pkg.other\nimport pkg.other\n'
        corpus = build_corpus({'pkg/user.py': text})
        users = {found for found in read_links(corpus) if found.importer == USER}
        assert users == {make_link(USER, 'pkg.other')}


class TestTestFiles:
    def test_a_test_file_never_imports(self) -> None:
        corpus = build_corpus({'tests/test_sub.py': 'from pkg import sub\nimport pkg.other\n'})
        importers = {found.importer for found in read_links(corpus)}
        assert 'tests.test_sub' not in importers

    def test_a_link_to_a_test_file_is_dropped(self) -> None:
        corpus = build_corpus({
            'tests/helpers.py': 'VALUE = 1\n',
            'pkg/user.py': 'import tests.helpers\n',
        })
        imported = {found.imported for found in read_links(corpus)}
        assert 'tests.helpers' not in imported


class TestTypeChecking:
    guarded = """
        from typing import TYPE_CHECKING

        if TYPE_CHECKING:
            from pkg import other
        """

    def test_guarded_links_are_kept_by_default(self) -> None:
        corpus = build_corpus({'pkg/user.py': self.guarded})
        assert make_link(USER, 'pkg.other') in read_links(corpus)

    def test_leaving_guarded_links_out_drops_those_that_exist_only_there(self) -> None:
        corpus = build_corpus({'pkg/user.py': self.guarded})
        assert make_link(USER, 'pkg.other') not in read_links(corpus, keep_guarded=False)

    def test_leaving_guarded_links_out_keeps_the_rest(self) -> None:
        corpus = build_corpus({'pkg/user.py': self.guarded + 'import pkg.sub\n'})
        assert make_link(USER, 'pkg.sub') in read_links(corpus, keep_guarded=False)

    def test_a_link_seen_guarded_then_unguarded_counts_as_unguarded(self) -> None:
        corpus = build_corpus({'pkg/user.py': self.guarded + 'import pkg.other\n'})
        assert make_link(USER, 'pkg.other') in read_links(corpus, keep_guarded=False)

    def test_leaving_guarded_links_out_removes_nothing_else(self) -> None:
        corpus = build_corpus({'pkg/user.py': self.guarded})
        removed = read_links(corpus) - read_links(corpus, keep_guarded=False)
        assert removed == {make_link(USER, 'pkg.other')}


def test_the_default_keeps_the_package_links_of_the_scratch_package() -> None:
    assert read_links(build_corpus({})) == {make_link('pkg', 'pkg.sub')}

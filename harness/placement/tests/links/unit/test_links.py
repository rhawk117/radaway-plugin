"""Import links follow the README defaults: submodules, re-exports, tests and type checking."""

from types import MappingProxyType
from typing import TYPE_CHECKING

from radaway_placement.links import Link, read_links
from radaway_testkit.corpora import build_corpus

if TYPE_CHECKING:
    from collections.abc import Mapping

    from radaway_radengine.corpus.domain import Corpus

USER = 'pkg.user'
USER_PATH = 'pkg/user.py'
PACKAGE_FILES = MappingProxyType({
    'pkg/__init__.py': 'from pkg.sub import helper\n',
    'pkg/sub.py': 'def helper() -> int:\n    return 1\n',
    'pkg/other.py': 'def other() -> int:\n    return 2\n',
})


def make_link(importer: str, imported: str) -> Link:
    return Link(importer=importer, imported=imported)


def build_demo_corpus(files: Mapping[str, str]) -> Corpus:
    return build_corpus({**PACKAGE_FILES, **files})


def find_links(files: Mapping[str, str], *, keep_guarded: bool = True) -> frozenset[Link]:
    return read_links(build_demo_corpus(files), keep_guarded=keep_guarded)


def find_user_links(text: str, *, keep_guarded: bool = True) -> frozenset[Link]:
    return find_links({USER_PATH: text}, keep_guarded=keep_guarded)


class TestSubmoduleImports:
    def test_importing_a_submodule_from_its_package_links_the_submodule(self) -> None:
        assert make_link(USER, 'pkg.sub') in find_user_links('from pkg import sub\n')

    def test_importing_a_submodule_from_its_package_does_not_link_the_package(self) -> None:
        assert make_link(USER, 'pkg') not in find_user_links('from pkg import sub\n')

    def test_importing_a_submodule_with_a_name_links_both(self) -> None:
        links = find_user_links('from pkg import sub, thing\n')
        assert {make_link(USER, 'pkg.sub'), make_link(USER, 'pkg')} <= links

    def test_importing_a_reexported_name_links_the_init_file(self) -> None:
        assert make_link(USER, 'pkg') in find_user_links('from pkg import helper\n')

    def test_a_relative_submodule_import_links_the_submodule(self) -> None:
        assert make_link(USER, 'pkg.other') in find_user_links('from . import other\n')

    def test_a_relative_submodule_import_does_not_link_the_package(self) -> None:
        assert make_link(USER, 'pkg') not in find_user_links('from . import other\n')

    def test_a_star_import_links_the_package(self) -> None:
        assert make_link(USER, 'pkg') in find_user_links('from pkg import *\n')

    def test_an_import_inside_a_function_counts(self) -> None:
        assert make_link(USER, 'pkg.other') in find_user_links('def f():\n    import pkg.other\n')

    def test_a_repeated_import_is_one_link(self) -> None:
        links = find_user_links('import pkg.other\nimport pkg.other\n')
        users = {found for found in links if found.importer == USER}
        assert users == {make_link(USER, 'pkg.other')}


class TestTestFiles:
    def test_a_test_file_never_imports(self) -> None:
        links = find_links({'tests/test_sub.py': 'from pkg import sub\nimport pkg.other\n'})
        importers = {found.importer for found in links}
        assert 'tests.test_sub' not in importers

    def test_a_link_to_a_test_file_is_dropped(self) -> None:
        links = find_links({'tests/helpers.py': 'VALUE = 1\n', USER_PATH: 'import tests.helpers\n'})
        imported = {found.imported for found in links}
        assert 'tests.helpers' not in imported


class TestTypeChecking:
    guarded = """
        from typing import TYPE_CHECKING

        if TYPE_CHECKING:
            from pkg import other
        """

    def test_guarded_links_are_kept_by_default(self) -> None:
        assert make_link(USER, 'pkg.other') in find_user_links(self.guarded)

    def test_leaving_guarded_links_out_drops_those_that_exist_only_there(self) -> None:
        links = find_user_links(self.guarded, keep_guarded=False)
        assert make_link(USER, 'pkg.other') not in links

    def test_leaving_guarded_links_out_keeps_the_rest(self) -> None:
        links = find_user_links(self.guarded + 'import pkg.sub\n', keep_guarded=False)
        assert make_link(USER, 'pkg.sub') in links

    def test_a_link_seen_guarded_then_unguarded_counts_as_unguarded(self) -> None:
        links = find_user_links(self.guarded + 'import pkg.other\n', keep_guarded=False)
        assert make_link(USER, 'pkg.other') in links

    def test_leaving_guarded_links_out_removes_nothing_else(self) -> None:
        kept = find_user_links(self.guarded)
        removed = kept - find_user_links(self.guarded, keep_guarded=False)
        assert removed == {make_link(USER, 'pkg.other')}


def test_the_default_keeps_the_package_links_of_the_scratch_package() -> None:
    assert find_links({}) == {make_link('pkg', 'pkg.sub')}

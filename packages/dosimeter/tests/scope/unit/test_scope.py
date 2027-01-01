"""A scope counts every file, or only the named ones, and finds the first counted site."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from radaway_dosimeter.scope import Scope, build_reading_scope
from radaway_radengine.corpus import Site

if TYPE_CHECKING:
    from collections.abc import Mapping


class TestScope:
    root = Path('/repo/pkg')
    first_file = root.joinpath('a.py')
    second_file = root.joinpath('b.py')

    @pytest.fixture
    def sites(self) -> Mapping[str, Path]:
        return {'pkg/a.py': self.first_file, 'pkg/b.py': self.second_file}

    @pytest.fixture
    def whole(self, sites: Mapping[str, Path]) -> Scope:
        return Scope(roots=(self.root,), sites=sites)

    @pytest.fixture
    def narrowed(self, sites: Mapping[str, Path]) -> Scope:
        return Scope(roots=(self.root,), files=frozenset({self.second_file}), sites=sites)

    def test_an_empty_file_list_counts_everything(self, whole: Scope) -> None:
        assert whole.check_counted(self.first_file)

    def test_a_file_list_counts_only_its_files(self, narrowed: Scope) -> None:
        assert not narrowed.check_counted(self.first_file)

    def test_the_first_counted_site_is_picked(self, narrowed: Scope) -> None:
        uncounted = Site(file='pkg/a.py', line=1)
        counted = Site(file='pkg/b.py', line=7)
        assert narrowed.pick_counted_site((uncounted, counted)) == counted

    def test_a_site_outside_the_package_is_never_counted(self, whole: Scope) -> None:
        outside = Site(file='elsewhere/x.py', line=1)
        assert whole.pick_counted_site((outside,)) is None

    @pytest.mark.regression
    def test_a_folder_inside_another_root_is_not_read_again(self) -> None:
        nested = self.root.joinpath('tests')
        [root] = build_reading_scope(packages=(self.root,), tests=(nested, self.root)).roots
        assert root == self.root

    def test_folders_side_by_side_are_both_read(self) -> None:
        beside = self.root.with_name('tests')
        scope = build_reading_scope(packages=(self.root,), tests=(beside,))
        assert set(scope.roots) == {self.root, beside}

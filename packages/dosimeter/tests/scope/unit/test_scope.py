"""A scope counts every file, or only the named ones, and finds the first counted site."""

from pathlib import Path

import pytest
from radaway_dosimeter.scope import Scope
from radaway_radengine.corpus import Site

ROOT = Path('/repo/pkg')
SITES = {'pkg/a.py': ROOT.joinpath('a.py'), 'pkg/b.py': ROOT.joinpath('b.py')}


class TestScope:
    @pytest.fixture
    def whole(self) -> Scope:
        return Scope(roots=[ROOT], files=frozenset(), sites=SITES)

    @pytest.fixture
    def narrowed(self) -> Scope:
        return Scope(roots=[ROOT], files=frozenset({ROOT.joinpath('b.py')}), sites=SITES)

    def test_an_empty_file_list_counts_everything(self, whole: Scope) -> None:
        assert whole.check_counted(ROOT.joinpath('a.py'))

    def test_a_file_list_counts_only_its_files(self, narrowed: Scope) -> None:
        assert not narrowed.check_counted(ROOT.joinpath('a.py'))

    def test_the_first_counted_site_is_picked(self, narrowed: Scope) -> None:
        sites = [Site(file='pkg/a.py', line=1), Site(file='pkg/b.py', line=7)]
        assert narrowed.pick_counted_site(sites) == sites[1]

    def test_a_site_outside_the_package_is_never_counted(self, whole: Scope) -> None:
        assert whole.pick_counted_site([Site(file='elsewhere/x.py', line=1)]) is None

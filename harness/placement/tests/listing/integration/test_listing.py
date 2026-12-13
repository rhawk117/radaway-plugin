"""The listing of the highest-drift modules, read from a real scratch repository."""

import itertools
from operator import attrgetter
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_placement.listing import LISTING_SIZE, build_listing
from radaway_placement.study import StudyPackage
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_placement.listing import Listing

DEMO_NAME = 'Demo App'
DEEP = ('src/demo/deep/er/alpha.py', 'src/demo/deep/er/zeta.py')
LIBRARY = 'src/demo/alib/util.py'
SPREAD = 9
MODULE_SOURCE = 'value = 1\n'
SPREAD_MODULE = 'src/demo/f{n}/m{n}.py'
SPREAD_PACKAGE = 'src/demo/f{n}/__init__.py'
SPREAD_IMPORT = 'from demo.f{n}.m{n} import value as value{n}'
DEEP_IMPORTS = (
    'from demo.deep.er.alpha import value as alpha',
    'from demo.deep.er.zeta import value as zeta',
)


def build_base_files() -> dict[str, str]:
    return {
        'src/demo/__init__.py': '',
        'src/demo/deep/__init__.py': '',
        'src/demo/deep/er/__init__.py': '',
        'src/demo/alib/__init__.py': '',
        'src/demo/x/one.py': 'from demo.alib.util import value\n',
        'src/demo/x/two.py': 'from demo.alib.util import value\n',
        'src/demo/y/three.py': 'from demo.alib.util import value\n',
        LIBRARY: MODULE_SOURCE,
        'src/demo/tests/test_main.py': 'from demo.f00.m00 import value\n',
        **dict.fromkeys(DEEP, MODULE_SOURCE),
    }


def format_number(index: int) -> str:
    return f'{index:02d}'


def build_spread_files(index: int) -> dict[str, str]:
    return {
        SPREAD_MODULE.format(n=format_number(index)): MODULE_SOURCE,
        SPREAD_PACKAGE.format(n=format_number(index)): '',
    }


def build_main() -> dict[str, str]:
    spread = [SPREAD_IMPORT.format(n=format_number(index)) for index in range(SPREAD)]
    return {'src/demo/main.py': '\n'.join(itertools.chain(DEEP_IMPORTS, spread, ['']))}


def build_files() -> dict[str, str]:
    files = build_base_files()
    for index in range(SPREAD):
        files.update(build_spread_files(index))
    return files


@pytest.fixture
def demo_listing(tmp_path: Path) -> Listing:
    root = tmp_path.joinpath(DEMO_NAME)
    root.mkdir()
    repository = ScratchRepository(root=root)
    repository.create(build_files())
    measured = repository.runner.run('git', 'rev-parse', 'HEAD').out.strip()
    repository.commit_files(build_main())
    counted_until = repository.runner.run('git', 'rev-parse', 'HEAD').out.strip()
    package = StudyPackage(
        name=DEMO_NAME,
        folder=PurePosixPath('src/demo'),
        measured=measured,
        counted_until=counted_until,
    )
    return build_listing(tmp_path, package)


class TestListing:
    def test_the_listing_holds_the_ten_highest_modules(self, demo_listing: Listing) -> None:
        assert len(demo_listing.modules) == LISTING_SIZE

    def test_the_deepest_drift_comes_first(self, demo_listing: Listing) -> None:
        first, second, *_ = demo_listing.modules

        assert {first.path, second.path} == set(DEEP)
        assert first.drift == second.drift == 2

    def test_ties_are_broken_by_path(self, demo_listing: Listing) -> None:
        keys = [(-module.drift, module.path) for module in demo_listing.modules]
        misordered = {(a, b) for a, b in itertools.pairwise(keys) if a > b}

        assert not misordered

    def test_the_first_tie_after_the_deep_modules_is_the_lowest_path(
        self, demo_listing: Listing
    ) -> None:
        third = demo_listing.modules[2]

        assert third.path == LIBRARY

    def test_a_test_file_is_not_an_importer(self, demo_listing: Listing) -> None:
        folders = map(attrgetter('importer_folders'), demo_listing.modules)
        listed = set(itertools.chain.from_iterable(folders))

        assert 'src/demo/tests' not in listed

    def test_the_importer_folders_come_with_their_counts(self, demo_listing: Listing) -> None:
        library = demo_listing.modules[2]

        assert dict(library.importer_folders) == {'src/demo/x': 2, 'src/demo/y': 1}

    def test_the_common_folder_is_the_deepest_one_holding_every_importer(
        self, demo_listing: Listing
    ) -> None:
        library = demo_listing.modules[2]

        assert library.common_folder == 'src/demo'

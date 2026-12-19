"""Where the rule pack, its fixtures and radaway's own code sit in this repository."""

import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


@dataclass(slots=True, kw_only=True, frozen=True)
class PackPaths:
    root: Path

    @property
    def pack(self) -> Path:
        return self.root.joinpath('packages', 'astgrep', 'src', 'radaway_astgrep', 'assets', 'pack')

    @property
    def config(self) -> Path:
        return self.pack.joinpath('sgconfig.yml')

    @property
    def fixtures(self) -> Path:
        return self.root.joinpath('harness', 'testkit', 'fixtures', 'pack')

    @property
    def source_roots(self) -> Sequence[Path]:
        return (
            *self.root.joinpath('packages').glob('*/src/radaway_*'),
            self.root.joinpath('hooks'),
            self.root.joinpath('harness', 'testkit', 'src', 'radaway_testkit'),
            self.root.joinpath('harness', 'study', 'src', 'radaway_study'),
            self.root.joinpath('harness', 'placement', 'src', 'radaway_placement'),
            self.root.joinpath('harness', 'hidden-coupling', 'src', 'radaway_hidden_coupling'),
            self.root.joinpath('harness', 'test-burden', 'src', 'radaway_test_burden'),
            self.root.joinpath('.claude', 'hooks'),
            self.root.joinpath('.github', 'actions', 'test-suite'),
        )

    @property
    def test_roots(self) -> Sequence[Path]:
        package_tests = itertools.chain(
            self.root.joinpath('packages').glob('*/tests'),
            self.root.joinpath('harness').glob('*/tests'),
        )
        return (
            *package_tests,
            self.root.joinpath('tests'),
            self.root.joinpath('conftest.py'),
        )

    @property
    def every_root(self) -> Sequence[Path]:
        return tuple(itertools.chain(self.source_roots, self.test_roots))

    def locate_fixture(self, name: str) -> Path:
        return self.fixtures.joinpath(name)

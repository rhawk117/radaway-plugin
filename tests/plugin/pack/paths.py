"""Where the rule pack, its fixtures and radaway's own code sit in this repository."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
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
    def source_roots(self) -> list[Path]:
        packages = sorted(self.root.joinpath('packages').glob('*/src/radaway_*'))
        return [
            *packages,
            self.root.joinpath('hooks'),
            self.root.joinpath('harness', 'testkit', 'src', 'radaway_testkit'),
            self.root.joinpath('.claude', 'hooks'),
            self.root.joinpath('.github', 'actions', 'test-suite'),
        ]

    @property
    def test_roots(self) -> list[Path]:
        packages = sorted(self.root.joinpath('packages').glob('*/tests'))
        return [*packages, self.root.joinpath('tests')]

    def locate_fixture(self, name: str) -> Path:
        return self.fixtures.joinpath(name)

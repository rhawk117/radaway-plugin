"""Runtime import cycles, and imports deferred into a function to dodge one."""

from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.imports import ImportCycles
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from pathlib import Path

PACKAGE = {
    'pkg/__init__.py': '',
    'pkg/alpha.py': 'import pkg.beta\n',
    'pkg/beta.py': 'from pkg import gamma\n',
    'pkg/gamma.py': 'import pkg.alpha\n',
    'pkg/delta.py': 'import pkg.alpha\n',
    'pkg/late.py': 'def load():\n    import pkg.delta\n',
    'pkg/typed.py': (
        'from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import pkg.guarded\n'
    ),
    'pkg/guarded.py': 'import pkg.typed\n',
}
CYCLE = 'runtime import cycle: pkg.alpha -> pkg.beta -> pkg.gamma'
DEFERRED = 'pkg.late imports pkg.delta inside a function: a cycle being dodged?'


class TestImportCycles:
    @pytest.fixture
    def summaries(self, tmp_path: Path) -> tuple[str, ...]:
        corpus = SourceTree(root=tmp_path).load(PACKAGE)
        found = ImportCycles(limits=Limits()).find_problems(corpus)
        return tuple(finding.summary for finding in found)

    def test_one_cycle_and_one_deferred_import_are_reported(
        self, summaries: tuple[str, ...]
    ) -> None:
        assert len(summaries) == 2
        assert set(summaries) == {CYCLE, DEFERRED}

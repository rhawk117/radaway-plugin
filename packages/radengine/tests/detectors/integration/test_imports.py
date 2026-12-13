"""Runtime import cycles, and imports deferred into a function to dodge one."""

from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.imports import ImportCycles

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_radengine.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

PACKAGE = MappingProxyType({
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
})
CYCLE = 'runtime import cycle: pkg.alpha -> pkg.beta -> pkg.gamma'
DEFERRED = 'pkg.late imports pkg.delta inside a function: a cycle being dodged?'


class TestImportCycles:
    @pytest.fixture
    def detector(self) -> Detector:
        return ImportCycles(limits=Limits())

    @pytest.fixture
    def summaries(self, source_tree: SourceTree, detector: Detector) -> Sequence[str]:
        found = detector.find_problems(source_tree.load(PACKAGE))
        return tuple(finding.summary for finding in found)

    def test_the_cycle_is_reported_once(self, summaries: Sequence[str]) -> None:
        assert summaries.count(CYCLE) == 1

    def test_the_deferred_import_is_reported_once(self, summaries: Sequence[str]) -> None:
        assert summaries.count(DEFERRED) == 1

    def test_no_other_import_is_reported(self, summaries: Sequence[str]) -> None:
        assert not set(summaries).difference((CYCLE, DEFERRED))

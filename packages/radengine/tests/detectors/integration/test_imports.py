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
GUARD_HEAD = (
    'import typing\nfrom typing import TYPE_CHECKING\n\n'
    'OTHER = True\nNOT_TYPE_CHECKING_YET = False\n\n'
)
GUARD_PACKAGE = MappingProxyType({
    'pkg/__init__.py': '',
    'pkg/else_arm.py': GUARD_HEAD
    + 'if TYPE_CHECKING:\n    pass\nelse:\n    import pkg.else_arm_back\n',
    'pkg/elif_arm.py': (
        GUARD_HEAD + 'if TYPE_CHECKING:\n    pass\nelif OTHER:\n    import pkg.elif_arm_back\n'
    ),
    'pkg/not_body.py': GUARD_HEAD + 'if not TYPE_CHECKING:\n    import pkg.not_body_back\n',
    'pkg/not_else.py': (
        GUARD_HEAD + 'if not TYPE_CHECKING:\n    pass\nelse:\n    import pkg.not_else_back\n'
    ),
    'pkg/plain_body.py': GUARD_HEAD + 'if TYPE_CHECKING:\n    import pkg.plain_body_back\n',
    'pkg/dotted_body.py': GUARD_HEAD
    + 'if typing.TYPE_CHECKING:\n    import pkg.dotted_body_back\n',
    'pkg/and_body.py': GUARD_HEAD + 'if TYPE_CHECKING and OTHER:\n    import pkg.and_body_back\n',
    'pkg/or_body.py': GUARD_HEAD + 'if TYPE_CHECKING or OTHER:\n    import pkg.or_body_back\n',
    'pkg/lookalike.py': GUARD_HEAD + 'if NOT_TYPE_CHECKING_YET:\n    import pkg.lookalike_back\n',
    'pkg/else_arm_back.py': 'import pkg.else_arm\n',
    'pkg/elif_arm_back.py': 'import pkg.elif_arm\n',
    'pkg/not_body_back.py': 'import pkg.not_body\n',
    'pkg/not_else_back.py': 'import pkg.not_else\n',
    'pkg/plain_body_back.py': 'import pkg.plain_body\n',
    'pkg/dotted_body_back.py': 'import pkg.dotted_body\n',
    'pkg/and_body_back.py': 'import pkg.and_body\n',
    'pkg/or_body_back.py': 'import pkg.or_body\n',
    'pkg/lookalike_back.py': 'import pkg.lookalike\n',
})
GUARD_CYCLES = frozenset({
    'runtime import cycle: pkg.else_arm -> pkg.else_arm_back',
    'runtime import cycle: pkg.elif_arm -> pkg.elif_arm_back',
    'runtime import cycle: pkg.not_body -> pkg.not_body_back',
    'runtime import cycle: pkg.or_body -> pkg.or_body_back',
    'runtime import cycle: pkg.lookalike -> pkg.lookalike_back',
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


class TestTypeCheckingGuard:
    @pytest.fixture
    def detector(self) -> Detector:
        return ImportCycles(limits=Limits())

    @pytest.fixture
    def cycles(self, source_tree: SourceTree, detector: Detector) -> frozenset[str]:
        found = detector.find_problems(source_tree.load(GUARD_PACKAGE))
        return frozenset(finding.summary for finding in found)

    @pytest.mark.regression
    def test_only_the_branch_a_type_checker_reads_is_guarded(self, cycles: frozenset[str]) -> None:
        assert cycles == GUARD_CYCLES

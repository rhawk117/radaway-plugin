"""Runtime import cycles, and imports deferred into a function with or without one to dodge."""

from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors.domain import Limits
from radaway_core.checks.detectors.imports import HiddenImports, ImportCycles

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

PACKAGE = MappingProxyType({
    'pkg/__init__.py': '',
    'pkg/alpha.py': 'import pkg.beta\n',
    'pkg/beta.py': 'from pkg import gamma\n',
    'pkg/gamma.py': 'import pkg.alpha\n',
    'pkg/delta.py': 'import pkg.alpha\n',
    'pkg/late.py': 'def load():\n    import pkg.delta\n',
    'pkg/base.py': 'def load():\n    from pkg import upper\n',
    'pkg/upper.py': 'import pkg.base\n',
    'pkg/typed.py': (
        'from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import pkg.guarded\n'
    ),
    'pkg/guarded.py': 'import pkg.typed\n',
})
NESTED_PACKAGE = MappingProxyType({
    'pkg/__init__.py': '',
    'pkg/store.py': 'def load():\n    import pkg.tools.box\n',
    'pkg/tools/__init__.py': 'import pkg.store\n',
    'pkg/tools/box.py': '',
})
SIBLING_PACKAGE = MappingProxyType({
    'pkg/__init__.py': '',
    'pkg/tools/__init__.py': 'from pkg.tools import box\n',
    'pkg/tools/box.py': 'from pkg.tools import lid\n',
    'pkg/tools/lid.py': '',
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
DODGED = (
    'pkg.base imports pkg.upper inside a function: at the top of the module it would close a cycle'
)
DODGED_THROUGH_A_PACKAGE = (
    'pkg.store imports pkg.tools.box inside a function: '
    'at the top of the module it would close a cycle'
)
HIDDEN = 'pkg.late imports pkg.delta inside a function, with no import cycle to avoid'


@pytest.fixture
def cycle_detector() -> Detector:
    return ImportCycles(limits=Limits())


class TestImportCycles:
    @pytest.fixture
    def summaries(self, source_tree: SourceTree, cycle_detector: Detector) -> Sequence[str]:
        found = cycle_detector.find_problems(source_tree.load(PACKAGE))
        return tuple(finding.summary for finding in found)

    def test_the_cycle_is_reported_once(self, summaries: Sequence[str]) -> None:
        assert summaries.count(CYCLE) == 1

    def test_the_import_that_dodges_a_cycle_is_reported_once(
        self, summaries: Sequence[str]
    ) -> None:
        assert summaries.count(DODGED) == 1

    @pytest.mark.regression
    def test_no_other_import_is_reported(self, summaries: Sequence[str]) -> None:
        assert not set(summaries).difference((CYCLE, DODGED))

    def test_a_cycle_through_the_package_of_the_target_is_seen(
        self, source_tree: SourceTree, cycle_detector: Detector
    ) -> None:
        [finding] = cycle_detector.find_problems(source_tree.load(NESTED_PACKAGE))
        assert finding.summary == DODGED_THROUGH_A_PACKAGE

    @pytest.mark.regression
    def test_importing_a_sibling_by_way_of_the_package_is_no_cycle(
        self, source_tree: SourceTree, cycle_detector: Detector
    ) -> None:
        found = cycle_detector.find_problems(source_tree.load(SIBLING_PACKAGE))
        assert not {finding.summary for finding in found}


class TestHiddenImports:
    @pytest.fixture
    def detector(self) -> Detector:
        return HiddenImports(limits=Limits())

    def test_only_the_import_no_cycle_explains_is_reported(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        [finding] = detector.find_problems(source_tree.load(PACKAGE))
        assert finding.summary == HIDDEN


class TestTypeCheckingGuard:
    @pytest.fixture
    def cycles(self, source_tree: SourceTree, cycle_detector: Detector) -> frozenset[str]:
        found = cycle_detector.find_problems(source_tree.load(GUARD_PACKAGE))
        return frozenset(finding.summary for finding in found)

    @pytest.mark.regression
    def test_only_the_branch_a_type_checker_reads_is_guarded(self, cycles: frozenset[str]) -> None:
        assert cycles == GUARD_CYCLES

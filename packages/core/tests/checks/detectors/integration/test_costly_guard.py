"""A guard that calls code is costly only where a cheaper later guard could really move above it."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors.density import CostlyGuardFirst
from radaway_core.checks.detectors.domain import Limits

if TYPE_CHECKING:
    from radaway_core.checks.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

INDEPENDENT = """
    def read_order(path, total):
        if not fetch_order(path):
            return None

        if total > 10:
            return None

        return total
    """

DEPENDENT = """
    def read_order(path):
        if not (order := fetch_order(path)):
            return None

        if order.total > 10:
            return None

        return order


    def read_total(path):
        if not check_order(path):
            return None

        total = path.name
        if total == 'draft':
            return None

        return total


    def read_rows(path, rows):
        if not check_order(path):
            return None

        rows.append(path)
        if rows:
            return None

        return path
    """


class TestCostlyGuardFirst:
    @pytest.fixture
    def detector(self) -> Detector:
        return CostlyGuardFirst(limits=Limits())

    def list_summaries(self, detector: Detector, tree: SourceTree, code: str) -> set[str]:
        found = detector.find_problems(tree.load({'pkg/code.py': code}))
        return {finding.summary for finding in found}

    def test_a_cheap_guard_below_a_costly_one_is_reported(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        assert self.list_summaries(detector, source_tree, INDEPENDENT)

    @pytest.mark.regression
    def test_a_guard_on_a_value_set_after_the_costly_one_stays_below(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        assert not self.list_summaries(detector, source_tree, DEPENDENT)

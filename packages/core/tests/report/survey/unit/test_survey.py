"""A survey puts the heaviest findings first, and the cheapest to change among equals."""

import itertools
from typing import TYPE_CHECKING

import msgspec
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.report.domain import Enclosure
from radaway_core.report.services.survey import SurveyOrder, create_survey_order
from radaway_testkit.reports import create_finding

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.report.domain import Finding


def build_finding(weight: int, fallout: int) -> Finding:
    enclosure = Enclosure(weight=fallout)
    return msgspec.structs.replace(create_finding('E1'), weight=weight, enclosure=enclosure)


class TestSurveyOrder:
    typical = 12
    order = SurveyOrder(typical_fallout=typical)
    fallouts = st.integers(min_value=0, max_value=3_000)
    findings = st.lists(st.builds(build_finding, st.integers(min_value=1, max_value=5), fallouts))

    def count_fallout(self, finding: Finding) -> int:
        return finding.enclosure.weight or self.typical

    @pytest.mark.regression
    @given(findings=findings)
    @example(findings=(build_finding(1, 0), build_finding(5, 12))).via(
        'code outside a function counted a fallout of 1'
    )
    def test_no_finding_comes_before_a_heavier_one(self, findings: Sequence[Finding]) -> None:
        ranked = sorted(findings, key=self.order.rank_finding)
        rising = {
            (first.weight, second.weight)
            for first, second in itertools.pairwise(ranked)
            if first.weight < second.weight
        }
        assert not rising

    @given(findings=findings)
    def test_the_cheapest_to_change_comes_first_among_equals(
        self, findings: Sequence[Finding]
    ) -> None:
        ranked = sorted(findings, key=self.order.rank_finding)
        falling = {
            (first.enclosure, second.enclosure)
            for first, second in itertools.pairwise(ranked)
            if first.weight == second.weight
            and self.count_fallout(first) > self.count_fallout(second)
        }
        assert not falling


class TestTypicalFallout:
    fallouts = st.lists(st.integers(min_value=0, max_value=3_000), min_size=1)

    @given(fallouts=fallouts)
    def test_at_most_half_the_functions_lie_on_either_side(self, fallouts: Sequence[int]) -> None:
        typical = create_survey_order(fallouts).typical_fallout
        lighter = sum(fallout < typical for fallout in fallouts)
        heavier = sum(fallout > typical for fallout in fallouts)
        assert lighter <= len(fallouts) - lighter
        assert heavier <= len(fallouts) - heavier

    def test_a_package_without_functions_has_none(self) -> None:
        assert not create_survey_order(()).typical_fallout

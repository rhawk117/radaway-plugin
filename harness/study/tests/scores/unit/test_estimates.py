"""Estimates carry a score with its jackknife error, and packages merge into one range."""

import math
from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_study.scores import (
    MIN_FILES,
    Estimate,
    build_jackknife,
    compute_adjusted_score,
    estimate_lead,
    estimate_score,
    merge_estimates,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

ESTIMATE = st.builds(
    Estimate,
    value=st.floats(min_value=-1, max_value=1),
    error=st.floats(min_value=0, max_value=1),
)


class TestEstimates:
    measure = (3.0, 1.0, 4.0, 1.5, 9.0, 2.6, 5.3, 8.9, 7.0, 6.0)
    other = (1.0, 3.0, 2.0, 8.0, 5.0, 9.0, 4.0, 7.0, 6.0, 2.2)
    outcome = (2.0, 7.0, 1.0, 8.2, 2.8, 1.8, 4.5, 9.0, 3.0, 5.0)
    flat = (2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0)
    lines = (10.0, 40.0, 20.0, 30.0, 90.0, 15.0, 60.0, 70.0, 5.0, 8.0)
    importers = (1.0, 5.0, 2.0, 9.0, 3.0, 4.0, 8.0, 7.0, 6.0, 10.0)
    controls = (lines, importers)
    held_out = (1.0, 2.0, 3.0, 4.0)
    held_out_error = math.sqrt(3.75)

    def test_the_jackknife_error_follows_the_formula(self) -> None:
        estimate = build_jackknife(0.5, self.held_out)
        assert estimate is not None
        assert estimate.error == pytest.approx(self.held_out_error)

    def test_a_missing_leave_one_out_score_gives_no_estimate(self) -> None:
        assert build_jackknife(0.5, (0.1, None, 0.3)) is None

    def test_the_same_rows_give_the_same_estimate(self) -> None:
        first = estimate_score(self.measure, self.outcome, self.controls)
        assert first == estimate_score(self.measure, self.outcome, self.controls)

    def test_the_estimate_value_is_the_full_sample_score(self) -> None:
        estimate = estimate_score(self.measure, self.outcome, self.controls)
        assert estimate is not None
        assert estimate.value == compute_adjusted_score(self.measure, self.outcome, self.controls)

    def test_a_lead_is_the_difference_of_two_scores(self) -> None:
        lead = estimate_lead((self.measure, self.other), self.outcome, self.controls)
        first = compute_adjusted_score(self.measure, self.outcome, self.controls)
        second = compute_adjusted_score(self.other, self.outcome, self.controls)
        assert lead is not None
        assert first is not None
        assert second is not None
        assert lead.value == pytest.approx(first - second)

    def test_a_constant_measure_has_no_estimate(self) -> None:
        assert estimate_score(self.flat, self.outcome, self.controls) is None

    def estimate_first(self, count: int) -> Estimate | None:
        kept = slice(count)
        controls = (self.lines[kept], self.importers[kept])
        return estimate_score(self.measure[kept], self.outcome[kept], controls)

    def test_no_rows_give_no_estimate(self) -> None:
        assert self.estimate_first(0) is None

    def test_too_few_rows_give_no_estimate(self) -> None:
        assert self.estimate_first(MIN_FILES - 1) is None


class TestMergedEstimates:
    first = Estimate(value=0.2, error=0.3)
    second = Estimate(value=0.4, error=0.4)
    average = 0.3
    margin = 0.49

    def test_the_range_is_the_average_plus_or_minus_1_96_errors(self) -> None:
        merged = merge_estimates((self.first, self.second))
        assert merged is not None
        assert merged.average == pytest.approx(self.average)
        assert merged.high == pytest.approx(self.average + self.margin)
        assert merged.low == pytest.approx(self.average - self.margin)

    def test_a_package_without_an_estimate_gives_no_combination(self) -> None:
        assert merge_estimates((self.first, None)) is None

    def test_no_packages_give_no_combination(self) -> None:
        assert merge_estimates(()) is None

    @given(estimates=st.lists(ESTIMATE, min_size=1, max_size=6).map(tuple))
    def test_the_average_lies_inside_the_range(self, estimates: Sequence[Estimate]) -> None:
        merged = merge_estimates(estimates)
        assert merged is not None
        assert merged.low <= merged.average <= merged.high

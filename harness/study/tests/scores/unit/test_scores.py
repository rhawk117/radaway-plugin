"""Scores rank a measure against an outcome with file length and importers removed."""

import math
from dataclasses import dataclass
from functools import reduce
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.scores import (
    MIN_FILES,
    Estimate,
    build_jackknife,
    compute_adjusted_score,
    compute_rank_correlation,
    compute_ranks,
    estimate_lead,
    estimate_score,
    merge_estimates,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.scores import Controls, Score, Series

ORACLE_TOLERANCE = 1e-9
SIZE_RANGE = st.integers(min_value=6, max_value=12)
VALUE = st.integers(min_value=-50, max_value=50)
ESTIMATE = st.builds(
    Estimate,
    value=st.floats(min_value=-1, max_value=1),
    error=st.floats(min_value=0, max_value=1),
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Case:
    measure: Series = ()
    outcome: Series = ()
    controls: Controls
    order: Sequence[int] = ()

    @property
    def reordered(self) -> Case:
        controls = tuple(select_by_order(column, self.order) for column in self.controls)
        return Case(
            measure=select_by_order(self.measure, self.order),
            outcome=select_by_order(self.outcome, self.order),
            controls=controls,
            order=self.order,
        )


@st.composite
def build_case(draw: st.DrawFn) -> Case:
    size = draw(SIZE_RANGE)
    column = st.lists(VALUE, min_size=size, max_size=size).map(tuple)
    controls = (draw(column), draw(column))
    order = draw(st.permutations(range(size)))
    return Case(measure=draw(column), outcome=draw(column), controls=controls, order=tuple(order))


FLAT_CASE = Case(
    measure=(3, 3, 3, 3, 3, 3),
    outcome=(1, 2, 3, 4, 5, 6),
    controls=((1, 2, 3, 4, 5, 6), (6, 5, 4, 3, 2, 1)),
    order=(0, 1, 2, 3, 4, 5),
)


def select_by_order(values: Series, order: Sequence[int]) -> Series:
    return tuple(values[index] for index in order)


def flip_score(score: Score) -> Score:
    if score is None:
        return None

    return -score


def compute_cube(value: float) -> float:
    return value * value * value


def compute_dot(left: Series, right: Series) -> float:
    return sum(first * second for first, second in zip(left, right, strict=True))


def compute_centered(values: Series) -> Series:
    mean = sum(values) / len(values)
    return tuple(value - mean for value in values)


def remove_direction(target: Series, basis: Series) -> Series:
    weight = compute_dot(target, basis) / compute_dot(basis, basis)
    return tuple(item - weight * anchor for item, anchor in zip(target, basis, strict=True))


def extend_basis(basis: Sequence[Series], control: Series) -> Sequence[Series]:
    centered = compute_centered(compute_ranks(control))
    reduced = reduce(remove_direction, basis, centered)
    if compute_dot(reduced, reduced) > ORACLE_TOLERANCE:
        return (*basis, reduced)

    return basis


def build_basis(controls: Controls) -> Sequence[Series]:
    return reduce(extend_basis, controls, ())


def compute_residuals(values: Series, basis: Sequence[Series]) -> Series:
    centered = compute_centered(compute_ranks(values))
    return reduce(remove_direction, basis, centered)


def compute_oracle(measure: Series, outcome: Series, controls: Controls) -> float:
    basis = build_basis(controls)
    left = compute_residuals(measure, basis)
    right = compute_residuals(outcome, basis)
    spread = compute_dot(left, left) * compute_dot(right, right)
    return compute_dot(left, right) / math.sqrt(spread)


class TestAdjustedScore:
    measure = (3.0, 1.0, 4.0, 1.5, 9.0, 2.6, 5.3, 8.9)
    outcome = (2.0, 7.0, 1.0, 8.2, 2.8, 1.8, 4.5, 9.0)
    lookalike = (6.0, 2.0, 8.0, 3.5, 18.0, 5.2, 10.6, 17.0)
    flat = (4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0)
    lines = (10.0, 40.0, 20.0, 30.0, 90.0, 15.0, 60.0, 70.0)
    importers = (1.0, 5.0, 2.0, 9.0, 3.0, 4.0, 8.0, 7.0)
    shared_measure = (1.0, 5.0, 4.0, 7.0, 2.0, 3.0, 8.0, 6.0)
    shared_outcome = (1.0, 6.0, 2.0, 8.0, 3.0, 4.0, 7.0, 5.0)
    shared_plain = 0.8809523809523809
    shared_adjusted = -0.02844638949671789
    hidden_measure = (2.0, 6.0, 1.0, 8.0, 3.0, 7.0, 5.0, 4.0)
    hidden_outcome = (4.0, 7.0, 2.0, 3.0, 8.0, 5.0, 1.0, 6.0)
    hidden_plain = 0.047619047619047616
    hidden_adjusted = 0.8199774770511006
    triple_lines = (30.0, 120.0, 60.0, 90.0, 270.0, 45.0, 180.0, 210.0)
    controls = (lines, importers)
    flat_controls = (flat, flat)
    twin_controls = (lines, triple_lines)
    single_controls = (lines, flat)
    short_measure = measure[:4]
    short_outcome = outcome[:4]
    short_controls = (lines[:4], importers[:4])

    def test_it_matches_the_residuals_of_ranks_regressed_on_the_controls(self) -> None:
        expected = compute_oracle(self.measure, self.outcome, self.controls)
        assert compute_adjusted_score(self.measure, self.outcome, self.controls) == pytest.approx(
            expected
        )

    def test_a_measure_that_follows_file_length_has_no_signal(self) -> None:
        assert compute_adjusted_score(self.lines, self.outcome, self.controls) is None

    def test_a_measure_independent_of_the_controls_keeps_a_high_score(self) -> None:
        score = compute_adjusted_score(self.measure, self.lookalike, self.controls)
        assert score is not None
        assert score > 0.9

    def test_an_agreement_through_file_length_alone_leaves_no_score(self) -> None:
        plain = compute_rank_correlation(self.shared_measure, self.shared_outcome)
        adjusted = compute_adjusted_score(self.shared_measure, self.shared_outcome, self.controls)
        assert plain == pytest.approx(self.shared_plain)
        assert adjusted == pytest.approx(self.shared_adjusted)

    def test_controls_that_hide_an_agreement_are_removed_to_show_it(self) -> None:
        plain = compute_rank_correlation(self.hidden_measure, self.hidden_outcome)
        adjusted = compute_adjusted_score(self.hidden_measure, self.hidden_outcome, self.controls)
        assert plain == pytest.approx(self.hidden_plain)
        assert adjusted == pytest.approx(self.hidden_adjusted)

    def test_a_constant_measure_has_no_score(self) -> None:
        assert compute_adjusted_score(self.flat, self.outcome, self.controls) is None

    def test_a_constant_control_removes_nothing(self) -> None:
        plain = compute_rank_correlation(self.measure, self.outcome)
        adjusted = compute_adjusted_score(self.measure, self.outcome, self.flat_controls)
        assert adjusted == pytest.approx(plain)

    def test_a_control_explained_by_the_other_is_skipped(self) -> None:
        twin = compute_adjusted_score(self.measure, self.outcome, self.twin_controls)
        single = compute_adjusted_score(self.measure, self.outcome, self.single_controls)
        assert twin == pytest.approx(single)

    def test_fewer_than_five_files_have_no_score(self) -> None:
        assert (
            compute_adjusted_score(self.short_measure, self.short_outcome, self.short_controls)
            is None
        )


class TestControlCount:
    measure = (3.0, 1.0, 4.0, 1.5, 9.0, 2.6, 5.3, 8.9)
    outcome = (2.0, 7.0, 1.0, 8.2, 2.8, 1.8, 4.5, 9.0)
    lines = (10.0, 40.0, 20.0, 30.0, 90.0, 15.0, 60.0, 70.0)
    importers = (1.0, 5.0, 2.0, 9.0, 3.0, 4.0, 8.0, 7.0)
    third = (5.0, 2.0, 7.0, 1.0, 3.0, 8.0, 6.0, 4.0)
    controls = (lines, importers)

    def test_no_control_leaves_the_rank_correlation(self) -> None:
        plain = compute_rank_correlation(self.measure, self.outcome)
        assert compute_adjusted_score(self.measure, self.outcome, ()) == pytest.approx(plain)

    def test_three_controls_match_the_residuals_of_ranks_regressed_on_each(self) -> None:
        controls = (self.lines, self.importers, self.third)
        expected = compute_oracle(self.measure, self.outcome, controls)
        assert compute_adjusted_score(self.measure, self.outcome, controls) == pytest.approx(
            expected
        )

    def test_a_third_control_changes_the_score(self) -> None:
        two = compute_adjusted_score(self.measure, self.outcome, self.controls)
        three = compute_adjusted_score(
            self.measure, self.outcome, (self.lines, self.importers, self.third)
        )
        assert two != pytest.approx(three)


class TestAdjustedScoreProperties:
    @given(case=build_case())
    def test_the_score_lies_within_the_unit_range(self, case: Case) -> None:
        score = compute_adjusted_score(case.measure, case.outcome, case.controls)
        assert score is None or -1 <= score <= 1

    @given(case=build_case())
    def test_an_increasing_transform_of_the_measure_changes_nothing(self, case: Case) -> None:
        cubed = tuple(map(compute_cube, case.measure))
        before = compute_adjusted_score(case.measure, case.outcome, case.controls)
        assert compute_adjusted_score(cubed, case.outcome, case.controls) == pytest.approx(before)

    @given(case=build_case())
    def test_reordering_the_files_together_changes_nothing(self, case: Case) -> None:
        moved = case.reordered
        before = compute_adjusted_score(case.measure, case.outcome, case.controls)
        after = compute_adjusted_score(moved.measure, moved.outcome, moved.controls)
        assert after == pytest.approx(before)

    @given(case=build_case())
    def test_negating_the_measure_flips_the_sign(self, case: Case) -> None:
        negated = tuple(-value for value in case.measure)
        before = compute_adjusted_score(case.measure, case.outcome, case.controls)
        after = compute_adjusted_score(negated, case.outcome, case.controls)
        assert after == pytest.approx(flip_score(before))

    @given(case=build_case())
    @example(case=FLAT_CASE)
    def test_a_constant_measure_never_stops_the_run(self, case: Case) -> None:
        constant = (case.measure[0],) * len(case.measure)
        assert compute_adjusted_score(constant, case.outcome, case.controls) is None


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

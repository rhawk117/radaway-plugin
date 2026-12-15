"""Scores of fixed against unfixed functions on generated packages match hand-computed oracles."""

from dataclasses import dataclass
from itertools import chain, combinations, product, starmap
from math import sqrt
from operator import attrgetter, mul
from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_test_burden.credits import FixCredit
from radaway_test_burden.functions import FunctionMeasure
from radaway_test_burden.scores import (
    ScoreOptions,
    merge_packages,
    score_package,
    score_placebo,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hypothesis.strategies import SearchStrategy
    from radaway_study.scores import Estimate
    from radaway_test_burden.scores import Value

FLAT_LINES = 10
FLAT_BRANCHES = 2
MIN_FILES = 5
MAX_FILES = 10
PLACEBO_FILES = 40
PLACEBO_SHUFFLES = 15
TOLERANCE = 1e-9
PLACEBO_BAND = 0.05
FAR_BELOW_SHARE = 0.1
HALF = 0.5
RANGE_TOLERANCE = 1e-6
Z_95 = 1.96


@dataclass(frozen=True, slots=True, kw_only=True)
class Row:
    parameters: int
    lines: int
    branches: int
    fixed: bool
    self_fields: int = 0

    @property
    def inputs(self) -> int:
        return self.parameters + self.self_fields


type File = Sequence[Row]


@dataclass(frozen=True, slots=True, kw_only=True)
class Shape:
    lines: SearchStrategy[int]
    branches: SearchStrategy[int]
    fields: SearchStrategy[int]


def build_rows(
    inputs: SearchStrategy[int], shape: Shape, *, fixed: bool
) -> SearchStrategy[Sequence[Row]]:
    row = st.builds(
        Row,
        parameters=inputs,
        self_fields=shape.fields,
        lines=shape.lines,
        branches=shape.branches,
        fixed=st.just(fixed),
    )
    return st.lists(row, min_size=1, max_size=4)


def join_halves(halves: tuple[Sequence[Row], Sequence[Row]]) -> File:
    return tuple(chain(*halves))


def build_file(
    fixed_inputs: SearchStrategy[int], unfixed_inputs: SearchStrategy[int], shape: Shape
) -> SearchStrategy[File]:
    fixed = build_rows(fixed_inputs, shape, fixed=True)
    unfixed = build_rows(unfixed_inputs, shape, fixed=False)
    return st.tuples(fixed, unfixed).map(join_halves)


def build_package(
    file: SearchStrategy[File], size: int, high: int
) -> SearchStrategy[Sequence[File]]:
    return st.lists(file, min_size=size, max_size=high)


LINES = st.integers(min_value=1, max_value=50)
BRANCHES = st.integers(min_value=1, max_value=10)
LOW_INPUTS = st.integers(min_value=0, max_value=5)
HIGH_INPUTS = st.integers(min_value=6, max_value=9)
ANY_INPUTS = st.integers(min_value=0, max_value=6)
NO_FIELDS = st.just(0)
FLAT = Shape(lines=st.just(FLAT_LINES), branches=st.just(FLAT_BRANCHES), fields=NO_FIELDS)
VARYING = Shape(lines=LINES, branches=BRANCHES, fields=NO_FIELDS)
PLANTED = build_package(build_file(HIGH_INPUTS, LOW_INPUTS, FLAT), MIN_FILES, MAX_FILES)
MIXED = build_package(build_file(ANY_INPUTS, ANY_INPUTS, FLAT), MIN_FILES, MAX_FILES)
VARIED = build_package(build_file(ANY_INPUTS, ANY_INPUTS, VARYING), MIN_FILES, MAX_FILES)
UNIFORM = build_package(build_file(st.just(3), st.just(3), VARYING), MIN_FILES, MAX_FILES)
FIELDED_SHAPE = Shape(lines=st.just(FLAT_LINES), branches=st.just(FLAT_BRANCHES), fields=ANY_INPUTS)
FIELDED = build_package(build_file(ANY_INPUTS, ANY_INPUTS, FIELDED_SHAPE), MIN_FILES, MAX_FILES)
FIXED_ONLY = build_rows(ANY_INPUTS, VARYING, fixed=True)
UNFIXED_ONLY = build_rows(ANY_INPUTS, VARYING, fixed=False)
ONE_SIDED = st.one_of(FIXED_ONLY, UNFIXED_ONLY)
FEW = build_package(build_file(ANY_INPUTS, ANY_INPUTS, FLAT), 1, MIN_FILES - 1)
LARGE = build_package(build_file(ANY_INPUTS, ANY_INPUTS, VARYING), PLACEBO_FILES, PLACEBO_FILES)


def measure_row(path: str, position: int, row: Row) -> FunctionMeasure:
    return FunctionMeasure(
        path=path,
        name=f'fn{position}',
        first=position,
        last=position,
        code_lines=row.lines,
        cyclomatic=row.branches,
        parameters=row.parameters,
        self_fields=row.self_fields,
    )


def measure_file(index: int, file: File) -> Sequence[FunctionMeasure]:
    path = f'mod{index}.py'
    return tuple(measure_row(path, position, row) for position, row in enumerate(file))


def measure_package(files: Sequence[File]) -> Sequence[FunctionMeasure]:
    per_file = starmap(measure_file, enumerate(files))
    return tuple(chain.from_iterable(per_file))


def build_credit(path: str, position: int, share: float) -> FixCredit:
    return FixCredit(
        commit=f'c{path}-{position}', path=path, name=f'fn{position}', how='blame', share=share
    )


def list_file_credits(index: int, file: File, share: float) -> Sequence[FixCredit]:
    path = f'mod{index}.py'
    fixed = (position for position, row in enumerate(file) if row.fixed)
    return tuple(build_credit(path, position, share) for position in fixed)


def list_credits(files: Sequence[File], share: float = 1.0) -> Sequence[FixCredit]:
    per_file = (list_file_credits(index, file, share) for index, file in enumerate(files))
    return tuple(chain.from_iterable(per_file))


def compute_pair_oracle(fixed: int, unfixed: int) -> float:
    if fixed == unfixed:
        return HALF

    return float(fixed > unfixed)


def compute_file_oracle(file: File, value: Value) -> float:
    levels = attrgetter(value)
    fixed = [levels(row) for row in file if row.fixed]
    unfixed = [levels(row) for row in file if not row.fixed]
    pairs = [compute_pair_oracle(*pair) for pair in product(fixed, unfixed)]
    return sum(pairs) / len(pairs)


def compute_package_oracle(files: Sequence[File], value: Value = 'inputs') -> float:
    weights = [sum(row.fixed for row in file) for file in files]
    scores = [compute_file_oracle(file, value) for file in files]
    return sum(weight * score for weight, score in zip(weights, scores, strict=True)) / sum(weights)


def compute_error_oracle(files: Sequence[File]) -> float:
    size = len(files) - 1
    held_out = [compute_package_oracle(rest) for rest in combinations(files, size)]
    mean = sum(held_out) / len(held_out)
    deviations = [score - mean for score in held_out]
    spread = sum(map(mul, deviations, deviations, strict=True))
    return sqrt(size / len(files) * spread)


def estimate_package(files: Sequence[File], value: Value = 'inputs') -> Estimate | None:
    return score_package(measure_package(files), list_credits(files), ScoreOptions(value=value))


class TestScorePackage:
    @given(files=PLANTED, other=PLANTED)
    def test_planted_inputs_score_above_half_with_range_above_half(
        self, files: Sequence[File], other: Sequence[File]
    ) -> None:
        estimates = [estimate_package(files), estimate_package(other)]
        combined = merge_packages(estimates)
        assert combined is not None
        assert combined.average > HALF
        assert combined.low > HALF

    @given(files=UNIFORM)
    def test_equal_inputs_score_exactly_half(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files)
        assert estimate is not None
        assert estimate.value == HALF

    @given(files=MIXED)
    def test_average_matches_the_pair_oracle(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files)
        assert estimate is not None
        assert abs(estimate.value - compute_package_oracle(files)) < TOLERANCE

    @given(files=VARIED)
    def test_score_stays_a_share(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files)
        assert estimate is not None
        assert 0.0 <= estimate.value <= 1.0

    @given(files=MIXED)
    def test_credits_under_the_minimum_share_are_ignored(self, files: Sequence[File]) -> None:
        weak = list_credits(files, share=FAR_BELOW_SHARE)
        options = ScoreOptions(min_share=HALF)
        assert score_package(measure_package(files), weak, options) is None

    @given(files=FEW)
    def test_too_few_files_give_no_estimate(self, files: Sequence[File]) -> None:
        assert estimate_package(files) is None

    @given(files=MIXED)
    def test_unscored_package_gives_no_combined_average(self, files: Sequence[File]) -> None:
        estimates = [estimate_package(files), None]
        assert merge_packages(estimates) is None


class TestScoreRange:
    @given(files=MIXED)
    def test_error_is_the_leave_one_file_out_spread(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files)
        assert estimate is not None
        assert abs(estimate.error - compute_error_oracle(files)) < RANGE_TOLERANCE

    @given(first=MIXED, second=MIXED)
    def test_merged_range_is_the_average_within_the_pooled_error(
        self, first: Sequence[File], second: Sequence[File]
    ) -> None:
        estimates = [estimate_package(first), estimate_package(second)]
        combined = merge_packages(estimates)
        assert combined is not None
        average = (compute_package_oracle(first) + compute_package_oracle(second)) / 2
        errors = (compute_error_oracle(first), compute_error_oracle(second))
        squares = sum(map(mul, errors, errors, strict=True))
        margin = Z_95 * sqrt(squares) / 2
        assert abs(combined.average - average) < RANGE_TOLERANCE
        assert abs(combined.low - (average - margin)) < RANGE_TOLERANCE
        assert abs(combined.high - (average + margin)) < RANGE_TOLERANCE


class TestScoreValue:
    @given(files=FIELDED)
    def test_parameters_score_on_their_own(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files, 'parameters')
        assert estimate is not None
        assert abs(estimate.value - compute_package_oracle(files, 'parameters')) < TOLERANCE

    @given(files=FIELDED)
    def test_self_fields_score_on_their_own(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files, 'self_fields')
        assert estimate is not None
        assert abs(estimate.value - compute_package_oracle(files, 'self_fields')) < TOLERANCE

    @given(files=MIXED, extra=ONE_SIDED)
    def test_a_file_with_one_kind_of_function_changes_nothing(
        self, files: Sequence[File], extra: File
    ) -> None:
        extended = [*files, extra]
        assert estimate_package(extended) == estimate_package(files)


class TestScorePlacebo:
    @given(files=LARGE)
    def test_shuffled_labels_stay_near_half(self, files: Sequence[File]) -> None:
        options = ScoreOptions(shuffles=PLACEBO_SHUFFLES)
        placebo = score_placebo(measure_package(files), list_credits(files), options)
        assert placebo is not None
        assert abs(placebo - HALF) < PLACEBO_BAND

    @given(files=VARIED)
    def test_same_seed_repeats_the_score(self, files: Sequence[File]) -> None:
        measures, fixes = measure_package(files), list_credits(files)
        options = ScoreOptions(shuffles=5, seed=7)
        first = score_placebo(measures, fixes, options)
        assert score_placebo(measures, fixes, options) == first

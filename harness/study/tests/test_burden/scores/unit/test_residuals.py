"""Residualization removes code lines and branches from the score, and near equal residuals tie."""

from dataclasses import replace
from itertools import product
from operator import attrgetter
from statistics import fmean
from typing import TYPE_CHECKING, Literal

from hypothesis import given
from hypothesis import strategies as st
from radaway_study.test_burden.scores import ScoreOptions, score_package
from radaway_study.test_burden.within import FileResiduals, score_file
from radaway_testkit.burden import (
    Shape,
    build_halved_file,
    build_package,
    build_rows,
    list_credits,
    measure_package,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hypothesis.strategies import SearchStrategy
    from radaway_study.scores import Estimate
    from radaway_testkit.burden import File, Row

MIN_FILES = 5
MAX_FILES = 10
HALF = 0.5
TOLERANCE = 1e-9
TIE_LIMIT = 1e-9
CLEAR_GAP = 1e-8

type Follows = Literal['lines', 'branches']

LONG_LINES = st.integers(min_value=21, max_value=50)
SHORT_LINES = st.integers(min_value=1, max_value=20)
ANY_LINES = st.integers(min_value=1, max_value=50)
MANY_BRANCHES = st.integers(min_value=6, max_value=10)
FEW_BRANCHES = st.integers(min_value=1, max_value=5)
ANY_BRANCHES = st.integers(min_value=1, max_value=10)
NEAR_GAP = st.floats(min_value=-TIE_LIMIT / 2, max_value=TIE_LIMIT / 2)
FIXED_AHEAD = st.floats(min_value=CLEAR_GAP, max_value=1.0)
UNFIXED_AHEAD = st.floats(min_value=-1.0, max_value=-CLEAR_GAP)
NO_INPUTS = st.just(0)


def build_followed_rows(
    lines: SearchStrategy[int], branches: SearchStrategy[int], *, fixed: bool
) -> SearchStrategy[Sequence[Row]]:
    shape = Shape(lines=lines, branches=branches, fields=NO_INPUTS)
    return build_rows(NO_INPUTS, shape, fixed=fixed)


def build_followed_package(
    fixed: SearchStrategy[Sequence[Row]], unfixed: SearchStrategy[Sequence[Row]]
) -> SearchStrategy[Sequence[File]]:
    return build_package(build_halved_file(fixed, unfixed), MIN_FILES, MAX_FILES)


LONGEST_FIXED = build_followed_package(
    build_followed_rows(LONG_LINES, ANY_BRANCHES, fixed=True),
    build_followed_rows(SHORT_LINES, ANY_BRANCHES, fixed=False),
)
BRANCHIEST_FIXED = build_followed_package(
    build_followed_rows(ANY_LINES, MANY_BRANCHES, fixed=True),
    build_followed_rows(ANY_LINES, FEW_BRANCHES, fixed=False),
)


def replace_parameters(row: Row, follows: Follows) -> Row:
    return replace(row, parameters=attrgetter(follows)(row))


def replace_file_parameters(file: File, follows: Follows) -> File:
    return tuple(replace_parameters(row, follows) for row in file)


def estimate_package(files: Sequence[File], follows: Follows) -> Estimate | None:
    followed = [replace_file_parameters(file, follows) for file in files]
    return score_package(measure_package(followed), list_credits(files), ScoreOptions())


def compute_pair_oracle(fixed: int, unfixed: int) -> float:
    if fixed == unfixed:
        return HALF

    return float(fixed > unfixed)


def list_levels(file: File, follows: Follows, *, fixed: bool) -> Sequence[int]:
    levels = attrgetter(follows)
    return tuple(levels(row) for row in file if row.fixed == fixed)


def compute_file_raw_score(file: File, follows: Follows) -> float:
    fixed = list_levels(file, follows, fixed=True)
    unfixed = list_levels(file, follows, fixed=False)
    return fmean(compute_pair_oracle(*pair) for pair in product(fixed, unfixed))


def compute_raw_score(files: Sequence[File], follows: Follows) -> float:
    weights = [sum(row.fixed for row in file) for file in files]
    scores = [compute_file_raw_score(file, follows) for file in files]
    return sum(weight * score for weight, score in zip(weights, scores, strict=True)) / sum(weights)


def score_gap(gap: float) -> float | None:
    return score_file(FileResiduals(residuals=(1.0 + gap, 1.0), fixed=(True, False)))


class TestResidualization:
    @given(files=LONGEST_FIXED)
    def test_inputs_following_code_lines_score_half(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files, 'lines')
        assert estimate is not None
        assert abs(estimate.value - HALF) < TOLERANCE

    @given(files=LONGEST_FIXED)
    def test_the_same_inputs_score_above_half_when_raw(self, files: Sequence[File]) -> None:
        assert compute_raw_score(files, 'lines') > HALF

    @given(files=BRANCHIEST_FIXED)
    def test_inputs_following_branches_score_half(self, files: Sequence[File]) -> None:
        estimate = estimate_package(files, 'branches')
        assert estimate is not None
        assert abs(estimate.value - HALF) < TOLERANCE

    @given(files=BRANCHIEST_FIXED)
    def test_inputs_following_branches_score_above_half_when_raw(
        self, files: Sequence[File]
    ) -> None:
        assert compute_raw_score(files, 'branches') > HALF


class TestTieLimit:
    @given(gap=NEAR_GAP)
    def test_residuals_closer_than_the_limit_count_half(self, gap: float) -> None:
        assert score_gap(gap) == HALF

    @given(gap=FIXED_AHEAD)
    def test_a_clearly_higher_fixed_residual_counts_one(self, gap: float) -> None:
        assert score_gap(gap) == 1.0

    @given(gap=UNFIXED_AHEAD)
    def test_a_clearly_lower_fixed_residual_counts_zero(self, gap: float) -> None:
        assert score_gap(gap) == 0.0

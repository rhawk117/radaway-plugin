"""Residualization removes code lines and branches from the score, and near equal residuals tie."""

from dataclasses import dataclass
from itertools import chain, product, starmap
from operator import attrgetter
from statistics import fmean
from typing import TYPE_CHECKING, Literal

from hypothesis import given
from hypothesis import strategies as st
from radaway_test_burden.credits import FixCredit
from radaway_test_burden.functions import FunctionMeasure
from radaway_test_burden.scores import ScoreOptions, score_package
from radaway_test_burden.within import FileResiduals, score_file

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hypothesis.strategies import SearchStrategy
    from radaway_study.scores import Estimate

MIN_FILES = 5
MAX_FILES = 10
HALF = 0.5
TOLERANCE = 1e-9
TIE_LIMIT = 1e-9
CLEAR_GAP = 1e-8
NO_FIELDS = 0
FULL_SHARE = 1.0
HOW = 'blame'

type Follows = Literal['lines', 'branches']


@dataclass(frozen=True, slots=True, kw_only=True)
class Row:
    lines: int
    branches: int
    fixed: bool


type File = Sequence[Row]

LONG_LINES = st.integers(min_value=21, max_value=50)
SHORT_LINES = st.integers(min_value=1, max_value=20)
ANY_LINES = st.integers(min_value=1, max_value=50)
MANY_BRANCHES = st.integers(min_value=6, max_value=10)
FEW_BRANCHES = st.integers(min_value=1, max_value=5)
ANY_BRANCHES = st.integers(min_value=1, max_value=10)
NEAR_GAP = st.floats(min_value=-TIE_LIMIT / 2, max_value=TIE_LIMIT / 2)
FIXED_AHEAD = st.floats(min_value=CLEAR_GAP, max_value=1.0)
UNFIXED_AHEAD = st.floats(min_value=-1.0, max_value=-CLEAR_GAP)


def build_rows(
    lines: SearchStrategy[int], branches: SearchStrategy[int], *, fixed: bool
) -> SearchStrategy[Sequence[Row]]:
    row = st.builds(Row, lines=lines, branches=branches, fixed=st.just(fixed))
    return st.lists(row, min_size=1, max_size=4)


def join_halves(halves: tuple[Sequence[Row], Sequence[Row]]) -> File:
    return tuple(chain(*halves))


def build_package(
    fixed: SearchStrategy[Sequence[Row]], unfixed: SearchStrategy[Sequence[Row]]
) -> SearchStrategy[Sequence[File]]:
    file = st.tuples(fixed, unfixed).map(join_halves)
    return st.lists(file, min_size=MIN_FILES, max_size=MAX_FILES)


LONGEST_FIXED = build_package(
    build_rows(LONG_LINES, ANY_BRANCHES, fixed=True),
    build_rows(SHORT_LINES, ANY_BRANCHES, fixed=False),
)
BRANCHIEST_FIXED = build_package(
    build_rows(ANY_LINES, MANY_BRANCHES, fixed=True),
    build_rows(ANY_LINES, FEW_BRANCHES, fixed=False),
)


def measure_row(path: str, position: int, row: Row, *, follows: Follows) -> FunctionMeasure:
    return FunctionMeasure(
        path=path,
        name=f'fn{position}',
        first=position,
        last=position,
        code_lines=row.lines,
        cyclomatic=row.branches,
        parameters=attrgetter(follows)(row),
        self_fields=NO_FIELDS,
    )


def measure_file(index: int, file: File, follows: Follows) -> Sequence[FunctionMeasure]:
    path = f'mod{index}.py'
    return tuple(
        measure_row(path, position, row, follows=follows) for position, row in enumerate(file)
    )


def build_credit(path: str, position: int) -> FixCredit:
    return FixCredit(
        commit=f'c{path}-{position}', path=path, name=f'fn{position}', how=HOW, share=FULL_SHARE
    )


def list_credits(index: int, file: File) -> Sequence[FixCredit]:
    path = f'mod{index}.py'
    fixed = (position for position, row in enumerate(file) if row.fixed)
    return tuple(build_credit(path, position) for position in fixed)


def measure_package(files: Sequence[File], follows: Follows) -> Sequence[FunctionMeasure]:
    per_file = (measure_file(index, file, follows) for index, file in enumerate(files))
    return tuple(chain.from_iterable(per_file))


def list_package_credits(files: Sequence[File]) -> Sequence[FixCredit]:
    per_file = starmap(list_credits, enumerate(files))
    return tuple(chain.from_iterable(per_file))


def estimate_package(files: Sequence[File], follows: Follows) -> Estimate | None:
    measures = measure_package(files, follows)
    return score_package(measures, list_package_credits(files), ScoreOptions())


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

"""Rank scores of a measure against an outcome, with size removed, and their range over packages."""

import statistics
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from itertools import chain, combinations, filterfalse
from math import sqrt
from operator import attrgetter
from typing import TYPE_CHECKING, Any, TypeIs

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

MIN_FILES = 5
FIXED_COLUMNS = 2
CONTROL_COLUMN = FIXED_COLUMNS
FIRST_EXTRA_COLUMN = CONTROL_COLUMN + 1
EXPLAINED = 1e-9
Z_95 = 1.96

type Series = Sequence[float]
type Score = float | None
type Table = Sequence[Sequence[Any]]
type Matrix = Sequence[Sequence[float]]
type MeasurePair = tuple[Series, Series]
type ColumnScorer = Callable[[Sequence[Series]], Score]


@dataclass(frozen=True, slots=True, kw_only=True)
class Controls:
    code_lines: Series
    importers: Series


@dataclass(frozen=True, slots=True, kw_only=True)
class Estimate:
    value: float
    error: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Combined:
    average: float
    low: float
    high: float


def is_score(score: Score) -> TypeIs[float]:
    return score is not None


def is_estimate(estimate: Estimate | None) -> TypeIs[Estimate]:
    return estimate is not None


def is_constant(values: Series) -> bool:
    return len(set(values)) <= 1


def compute_square(value: float) -> float:
    return value * value


def keep_in_bounds(value: float) -> float:
    return max(-1.0, min(1.0, value))


def compute_average_rank(ordered: Series, value: float) -> float:
    lower = bisect_left(ordered, value)
    upper = bisect_right(ordered, value)
    return (lower + upper + 1) / 2


def compute_ranks(values: Series) -> Sequence[float]:
    ordered = sorted(values)
    averages = {value: compute_average_rank(ordered, value) for value in set(ordered)}
    return tuple(averages[value] for value in values)


def compute_correlations(column: Series, columns: Sequence[Series]) -> Sequence[float]:
    return tuple(statistics.correlation(column, other) for other in columns)


def build_matrix(columns: Sequence[Series]) -> Matrix:
    return tuple(compute_correlations(column, columns) for column in columns)


def compute_unexplained(correlation: float) -> float:
    return 1 - compute_square(correlation)


def compute_partial(matrix: Matrix, first: int, second: int) -> float:
    first_link = matrix[first][CONTROL_COLUMN]
    second_link = matrix[second][CONTROL_COLUMN]
    spread = compute_unexplained(first_link) * compute_unexplained(second_link)
    covariance = matrix[first][second] - first_link * second_link
    return covariance / sqrt(spread)


def build_row(matrix: Matrix, first: int, kept: Sequence[int]) -> Sequence[float]:
    return tuple(compute_partial(matrix, first, second) for second in kept)


def remove_control(matrix: Matrix) -> Matrix | None:
    unexplained = tuple(compute_unexplained(row[CONTROL_COLUMN]) for row in matrix)
    if min(unexplained[:FIXED_COLUMNS]) < EXPLAINED:
        return None

    extras = range(FIRST_EXTRA_COLUMN, len(matrix))
    others = tuple(index for index in extras if unexplained[index] >= EXPLAINED)
    fixed = range(FIXED_COLUMNS)
    kept = tuple(chain(fixed, others))
    return tuple(build_row(matrix, first, kept) for first in kept)


def is_unrankable(measure: Series, outcome: Series) -> bool:
    too_short = len(measure) < MIN_FILES
    flat = is_constant(measure) or is_constant(outcome)
    return too_short or flat


def compute_rank_correlation(measure: Series, outcome: Series) -> Score:
    if is_unrankable(measure, outcome):
        return None

    measure_ranks, outcome_ranks = map(compute_ranks, (measure, outcome))
    return statistics.correlation(measure_ranks, outcome_ranks)


def compute_adjusted_score(measure: Series, outcome: Series, controls: Controls) -> Score:
    if is_unrankable(measure, outcome):
        return None

    varying = filterfalse(is_constant, (controls.code_lines, controls.importers))
    ranked = map(compute_ranks, (measure, outcome, *varying))
    matrix: Matrix | None = build_matrix(tuple(ranked))
    while matrix is not None and len(matrix) > FIXED_COLUMNS:
        matrix = remove_control(matrix)

    if matrix is None:
        return None

    return keep_in_bounds(matrix[0][1])


def build_jackknife(score: Score, held_out: Sequence[Score]) -> Estimate | None:
    scores = tuple(filter(is_score, held_out))
    if score is None:
        return None

    if len(scores) < len(held_out):
        return None

    mean = statistics.fmean(scores)
    spread = sum(compute_square(item - mean) for item in scores)
    count = len(scores)
    weight = (count - 1) / count
    return Estimate(value=score, error=sqrt(weight * spread))


def collect_columns(rows: Sequence[Series]) -> Table:
    return tuple(zip(*rows, strict=True))


def estimate_columns(columns: Sequence[Series], scorer: ColumnScorer) -> Estimate | None:
    rows = tuple(zip(*columns, strict=True))
    if len(rows) < MIN_FILES:
        return None

    smaller = combinations(rows, len(rows) - 1)
    held_columns = map(collect_columns, smaller)
    held_out = tuple(map(scorer, held_columns))
    return build_jackknife(scorer(columns), held_out)


def score_columns(columns: Sequence[Series]) -> Score:
    measure, outcome, code_lines, importers = columns
    controls = Controls(code_lines=code_lines, importers=importers)
    return compute_adjusted_score(measure, outcome, controls)


def score_lead_columns(columns: Sequence[Series]) -> Score:
    first, second, *rest = columns
    first_score = score_columns((first, *rest))
    second_score = score_columns((second, *rest))
    if not is_score(first_score):
        return None

    if not is_score(second_score):
        return None

    return first_score - second_score


def estimate_score(measure: Series, outcome: Series, controls: Controls) -> Estimate | None:
    columns = (measure, outcome, controls.code_lines, controls.importers)
    return estimate_columns(columns, score_columns)


def estimate_lead(measures: MeasurePair, outcome: Series, controls: Controls) -> Estimate | None:
    columns = (*measures, outcome, controls.code_lines, controls.importers)
    return estimate_columns(columns, score_lead_columns)


def compute_pooled_error(estimates: Sequence[Estimate]) -> float:
    errors = map(attrgetter('error'), estimates)
    squares = map(compute_square, errors)
    return sqrt(sum(squares)) / len(estimates)


def merge_estimates(estimates: Sequence[Estimate | None]) -> Combined | None:
    present = tuple(filter(is_estimate, estimates))
    if not present:
        return None

    if len(present) < len(estimates):
        return None

    values = map(attrgetter('value'), present)
    average = statistics.fmean(values)
    margin = Z_95 * compute_pooled_error(present)
    return Combined(average=average, low=average - margin, high=average + margin)

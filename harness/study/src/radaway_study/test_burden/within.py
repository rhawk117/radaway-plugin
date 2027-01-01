"""Scores of one file: fixed against unfixed functions, with the controls removed from the ranks."""

import statistics
from dataclasses import dataclass
from itertools import product
from typing import TYPE_CHECKING

from radaway_study.scores import compute_ranks, is_constant

if TYPE_CHECKING:
    from collections.abc import Sequence

TIE_LIMIT = 1e-9
TIE_CREDIT = 0.5

type Series = Sequence[float]


@dataclass(frozen=True, slots=True, kw_only=True)
class FileResiduals:
    residuals: Series = ()
    fixed: Sequence[bool] = ()

    @property
    def fixed_count(self) -> int:
        return sum(self.fixed)

    @property
    def has_pairs(self) -> bool:
        return 0 < self.fixed_count < len(self.fixed)


def remove_control(values: Series, control: Series) -> Series:
    if is_constant(control):
        return values

    fit = statistics.linear_regression(control, values)
    return tuple(
        value - (fit.slope * level + fit.intercept)
        for value, level in zip(values, control, strict=True)
    )


def remove_two_controls(values: Series, first: Series, second: Series) -> Series:
    if is_constant(first):
        return remove_control(values, second)

    cleaned = remove_control(values, first)
    return remove_control(cleaned, remove_control(second, first))


def compute_residuals(values: Series, lines: Series, branches: Series) -> Series:
    ranked = compute_ranks(values)
    controls = map(compute_ranks, (lines, branches))
    return remove_two_controls(ranked, *controls)


def compute_pair_credit(fixed: float, unfixed: float) -> float:
    difference = fixed - unfixed
    if abs(difference) < TIE_LIMIT:
        return TIE_CREDIT

    return float(difference > 0)


def score_file(file: FileResiduals) -> float | None:
    if not file.has_pairs:
        return None

    pairs = tuple(zip(file.residuals, file.fixed, strict=True))
    higher = tuple(level for level, is_fixed in pairs if is_fixed)
    lower = tuple(level for level, is_fixed in pairs if not is_fixed)
    shares = tuple(compute_pair_credit(*pair) for pair in product(higher, lower))
    return statistics.fmean(shares)

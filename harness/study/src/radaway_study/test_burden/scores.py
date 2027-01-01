"""The score of a package: fixed against unfixed functions within each file, with its range."""

import statistics
from dataclasses import dataclass, replace
from hashlib import blake2b
from itertools import combinations, count, repeat
from operator import attrgetter, itemgetter
from typing import TYPE_CHECKING, Literal

from radaway_core.util.grouping import group_by

from radaway_study.scores import MIN_FILES, build_jackknife, merge_estimates
from radaway_study.test_burden.within import FileResiduals, compute_residuals, score_file

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_study.scores import Combined, Estimate
    from radaway_study.test_burden.credits import FixCredit
    from radaway_study.test_burden.functions import FunctionMeasure

type Value = Literal['inputs', 'parameters', 'self_fields', 'burden_bits', 'seams']


@dataclass(frozen=True, slots=True, kw_only=True)
class ScoreOptions:
    value: Value = 'inputs'
    min_share: float = 0.0
    shuffles: int = 100
    seed: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class FileScore:
    value: float
    weight: int


type Credited = set[tuple[str, str]]


def list_credited(fixes: Sequence[FixCredit], min_share: float) -> Credited:
    enough = (fix for fix in fixes if fix.share >= min_share)
    return {(fix.path, fix.name) for fix in enough}


def build_file(
    members: Sequence[FunctionMeasure], credited: Credited, value: Value
) -> FileResiduals:
    values = map(attrgetter(value), members)
    lines = map(attrgetter('code_lines'), members)
    branches = map(attrgetter('cyclomatic'), members)
    flags = tuple((member.path, member.name) in credited for member in members)
    residuals = compute_residuals(tuple(values), tuple(lines), tuple(branches))
    return FileResiduals(residuals=residuals, fixed=flags)


def build_files(
    grouped: Mapping[str, Sequence[FunctionMeasure]], credited: Credited, value: Value
) -> Sequence[FileResiduals]:
    return tuple(build_file(members, credited, value) for members in grouped.values())


def build_file_scores(files: Sequence[FileResiduals]) -> Sequence[FileScore]:
    scored = tuple((score_file(file), file.fixed_count) for file in files)
    return tuple(
        FileScore(value=score, weight=weight) for score, weight in scored if score is not None
    )


def compute_average(scores: Sequence[FileScore]) -> float:
    total = sum(score.weight for score in scores)
    return sum(score.value * score.weight for score in scores) / total


def compute_held_out(scores: Sequence[FileScore]) -> Sequence[float]:
    smaller = combinations(scores, len(scores) - 1)
    return tuple(map(compute_average, smaller))


def estimate_files(files: Sequence[FileResiduals]) -> Estimate | None:
    scores = build_file_scores(files)
    if len(scores) < MIN_FILES:
        return None

    return build_jackknife(compute_average(scores), compute_held_out(scores))


def score_package(
    measures: Sequence[FunctionMeasure], fixes: Sequence[FixCredit], options: ScoreOptions
) -> Estimate | None:
    credited = list_credited(fixes, options.min_share)
    grouped = group_by(measures, attrgetter('path'))
    return estimate_files(build_files(grouped, credited, options.value))


def draw_digest(key: str, place: int) -> bytes:
    return blake2b(f'{key}:{place}'.encode()).digest()


def shuffle_file(file: FileResiduals, key: str) -> FileResiduals:
    digests = map(draw_digest, repeat(key), count())
    drawn = sorted(zip(digests, file.fixed, strict=False))
    flags = map(itemgetter(1), drawn)
    return replace(file, fixed=tuple(flags))


def score_shuffle(files: Sequence[FileResiduals], key: str) -> float:
    shuffled = tuple(shuffle_file(file, f'{key}:{index}') for index, file in enumerate(files))
    return compute_average(build_file_scores(shuffled))


def score_placebo(
    measures: Sequence[FunctionMeasure], fixes: Sequence[FixCredit], options: ScoreOptions
) -> float | None:
    credited = list_credited(fixes, options.min_share)
    grouped = group_by(measures, attrgetter('path'))
    files = build_files(grouped, credited, options.value)
    if len(build_file_scores(files)) < MIN_FILES:
        return None

    keys = (f'{options.seed}:{shuffle}' for shuffle in range(options.shuffles))
    return statistics.fmean(score_shuffle(files, key) for key in keys)


def merge_packages(estimates: Sequence[Estimate | None]) -> Combined | None:
    return merge_estimates(estimates)

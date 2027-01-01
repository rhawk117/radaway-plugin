"""Readings and sources built by hand, so a test names only what it is about."""

from typing import TYPE_CHECKING

from radaway_core.checks.taxonomy import Principle, Reach
from radaway_core.measures.dosimeter.domain import Reading, Source

if TYPE_CHECKING:
    from collections.abc import Sequence


def create_source(kind: str, weight: int = 3) -> Source:
    return Source(
        kind=kind,
        file='pkg/a.py',
        line=1,
        weight=weight,
        summary=f'{kind} here',
        principle=Principle.KISS,
        reach=Reach.ALPHA,
    )


def create_reading(*, grade: int, weight: int, scope: Sequence[str] = ()) -> Reading:
    return Reading(
        dose=float(weight),
        grade=grade,
        sickness=f'grade-{grade}',
        verdict='',
        weight=weight,
        findings=1,
        code_lines=1000,
        scope=scope,
    )

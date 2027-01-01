"""A reading and the sources it is made of, in the shape saved to disk and compared later."""

import itertools
from collections.abc import Sequence
from typing import TYPE_CHECKING

import msgspec
from radaway_core.taxonomy import Principle, Reach
from radaway_radengine.corpus.domain import FIRST_LINE

if TYPE_CHECKING:
    from collections.abc import Mapping

HEAVIEST_SHOWN = 5
LIST_JOIN = ', '
NOTHING_HEAVY = 'nothing'


class Source(msgspec.Struct, frozen=True, kw_only=True):
    kind: str
    file: str
    line: int
    weight: int
    summary: str
    principle: Principle
    reach: Reach

    @property
    def is_whole_file(self) -> bool:
        return self.line == FIRST_LINE


class Reading(msgspec.Struct, frozen=True, kw_only=True):
    dose: float
    grade: int
    sickness: str
    verdict: str
    weight: int
    findings: int
    code_lines: int
    by_kind: dict[str, int] = msgspec.field(default_factory=dict)
    by_principle: dict[str, int] = msgspec.field(default_factory=dict)
    scope: Sequence[str] = ()
    items: Sequence[Source] = ()

    def describe_lines(self) -> Sequence[str]:
        gauge = f'Dosimeter: {self.dose} Gy, grade {self.grade} ({self.sickness}): {self.verdict}'
        tally = (
            f'weight {self.weight} from {self.findings} findings over {self.code_lines} code lines'
        )
        heaviest = f'heaviest: {list_heaviest(self.by_kind)}'
        broken = f'principles broken: {list_heaviest(self.by_principle)}'
        return (gauge, tally, heaviest, broken)

    def describe_change(self, before: Reading) -> str:
        if before.scope != self.scope:
            return 'not comparable: the earlier reading counted a different --files scope'

        moved = before.grade - self.grade
        change = self.weight - before.weight
        return (
            f'was {before.dose} Gy ({before.sickness}), now {self.dose} Gy ({self.sickness}): '
            f'{describe_movement(moved)}, weight {change:+d}'
        )


def list_heaviest(totals: Mapping[str, int]) -> str:
    heaviest = itertools.islice(totals.items(), HEAVIEST_SHOWN)
    return LIST_JOIN.join(f'{name} {weight}' for name, weight in heaviest) or NOTHING_HEAVY


def describe_movement(moved: int) -> str:
    if moved > 0:
        return f'recovered {moved} grade(s)'

    if moved < 0:
        return f'worsened {-moved} grade(s)'

    return 'same grade'

"""The hidden pairs of a package that share the most commits, each pair once."""

import heapq
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_study.hidden_coupling.formulas import list_hidden_partners

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_study.hidden_coupling.rows import CouplingRows
    from radaway_study.packages import StudyPackage

LISTING_SIZE = 5


@dataclass(frozen=True, slots=True, kw_only=True)
class ListedPair:
    first: str
    second: str
    together: int
    joined: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class PairListing:
    package: StudyPackage
    pairs: Sequence[ListedPair] = ()


@dataclass(frozen=True, order=True, slots=True, kw_only=True)
class PairRank:
    negative_together: int
    first: str
    second: str


def rank_pair(pair: ListedPair) -> PairRank:
    return PairRank(negative_together=-pair.together, first=pair.first, second=pair.second)


def list_pairs(rows: CouplingRows) -> Iterator[ListedPair]:
    for first in rows.past.shared:
        hidden = list_hidden_partners(rows.past, rows.imports, first)
        reachable = rows.imports.reachable.get(first, ())
        ordered = ((second, together) for second, together in hidden.items() if first < second)
        for second, together in ordered:
            yield ListedPair(
                first=first, second=second, together=together, joined=second in reachable
            )


def build_pair_listing(rows: CouplingRows) -> PairListing:
    top = heapq.nsmallest(LISTING_SIZE, list_pairs(rows), key=rank_pair)
    return PairListing(package=rows.facts.package, pairs=tuple(top))

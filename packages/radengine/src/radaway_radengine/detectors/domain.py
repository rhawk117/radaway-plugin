"""Findings, the limits they are judged by, and the contract every detector implements."""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

import msgspec
from radaway_core.settings import Limits

from radaway_radengine.corpus.domain import Site

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sized

    from radaway_core.taxonomy import Principle

    from radaway_radengine.corpus.domain import Corpus


class Finding(msgspec.Struct, frozen=True, kw_only=True):
    detector: str
    summary: str
    measure: int
    sites: Sequence[Site] = ()


class Detector(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def principle(self) -> Principle: ...

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]: ...


def keep_crowded[K, V: Sized](grouped: Mapping[K, V], least: int) -> dict[K, V]:
    return {key: members for key, members in grouped.items() if len(members) >= least}


__all__ = ('Detector', 'Finding', 'Limits', 'keep_crowded')

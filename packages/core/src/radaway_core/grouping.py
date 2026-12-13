"""Grouping with itertools.groupby: by value for sortable keys, by identity for nodes and units."""

import itertools
import operator
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from _typeshed import SupportsRichComparison

KEY_PART = operator.itemgetter(0)
VALUE_PART = operator.itemgetter(1)


def group_by[K: SupportsRichComparison, V](
    items: Iterable[V], key: Callable[[V], K]
) -> dict[K, Sequence[V]]:
    ordered = sorted(items, key=key)
    return {name: tuple(group) for name, group in itertools.groupby(ordered, key=key)}


def group_pairs[K: SupportsRichComparison, V](pairs: Iterable[tuple[K, V]]) -> dict[K, Sequence[V]]:
    grouped = group_by(pairs, KEY_PART)
    return {name: tuple(map(VALUE_PART, members)) for name, members in grouped.items()}


@dataclass(frozen=True, slots=True, kw_only=True)
class IdentityKey[V]:
    key: Callable[[V], object]

    def read_identity(self, item: V) -> int:
        return id(self.key(item))


def group_by_identity[K, V](items: Iterable[V], key: Callable[[V], K]) -> dict[K, Sequence[V]]:
    ordered = sorted(items, key=IdentityKey(key=key).read_identity)
    return {owner: tuple(group) for owner, group in itertools.groupby(ordered, key=key)}

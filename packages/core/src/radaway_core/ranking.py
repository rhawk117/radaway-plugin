"""The heaviest items first: every item when top is ALL_RANKED, otherwise the top few."""

import heapq
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from _typeshed import SupportsRichComparison

ALL_RANKED = 0


def rank_top[T](
    items: Iterable[T], key: Callable[[T], SupportsRichComparison], top: int = ALL_RANKED
) -> Sequence[T]:
    if top == ALL_RANKED:
        return sorted(items, key=key, reverse=True)
    return heapq.nlargest(top, items, key=key)

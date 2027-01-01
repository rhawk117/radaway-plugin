"""Ranking keeps the heaviest items first, and every item when asked for all of them."""

import itertools
from collections import Counter
from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.util.ranking import ALL_RANKED, rank_top

if TYPE_CHECKING:
    from collections.abc import Sequence

WEIGHTS = st.lists(st.integers(min_value=0, max_value=50))
TOPS = st.integers(min_value=1, max_value=12)
LIGHTEST = 0


def read_weight(weight: int) -> int:
    return weight


class TestRanking:
    def expect_heaviest_first(self, ranked: Sequence[int]) -> None:
        rising = {(first, second) for first, second in itertools.pairwise(ranked) if first < second}
        assert not rising

    @given(weights=WEIGHTS, top=TOPS)
    def test_top_keeps_at_most_top_items(self, weights: list[int], top: int) -> None:
        assert len(rank_top(weights, read_weight, top)) == min(top, len(weights))

    @given(weights=WEIGHTS, top=TOPS)
    def test_kept_items_come_heaviest_first(self, weights: list[int], top: int) -> None:
        ranked = rank_top(weights, read_weight, top)
        self.expect_heaviest_first(ranked)

    @given(weights=WEIGHTS, top=TOPS)
    def test_nothing_left_out_outweighs_what_was_kept(self, weights: list[int], top: int) -> None:
        kept = rank_top(weights, read_weight, top)
        left = Counter(weights)
        left.subtract(kept)
        assert max(left.elements(), default=LIGHTEST) <= min(
            kept, default=max(weights, default=LIGHTEST)
        )

    @given(weights=WEIGHTS)
    def test_all_ranked_keeps_every_item(self, weights: list[int]) -> None:
        assert Counter(rank_top(weights, read_weight, ALL_RANKED)) == Counter(weights)

    @given(weights=WEIGHTS)
    def test_all_ranked_comes_heaviest_first(self, weights: list[int]) -> None:
        ranked = rank_top(weights, read_weight, ALL_RANKED)
        self.expect_heaviest_first(ranked)

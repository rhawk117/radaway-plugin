"""Grouping by key keeps every item, in key order, without the caller writing the loop."""

import itertools
import operator
from collections import Counter
from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.util.grouping import group_by, group_pairs

if TYPE_CHECKING:
    from collections.abc import Sequence

WORDS = st.lists(st.from_regex(r'[a-d][a-z]{0,4}', fullmatch=True))
PAIRS = st.lists(st.tuples(st.sampled_from('abcd'), st.integers()))
FIRST_LETTER = operator.itemgetter(0)


def count_paired_values(pairs: Sequence[tuple[str, int]], key: str) -> Counter[int]:
    return Counter(value for name, value in pairs if name == key)


class TestGrouping:
    @given(words=WORDS)
    def test_every_item_lands_under_its_own_key(self, words: list[str]) -> None:
        grouped = group_by(words, FIRST_LETTER)
        misplaced = {
            key for key, members in grouped.items() if set(map(FIRST_LETTER, members)) != {key}
        }
        assert not misplaced

    @given(words=WORDS)
    def test_no_item_is_lost_or_doubled(self, words: list[str]) -> None:
        grouped = group_by(words, FIRST_LETTER)
        members = itertools.chain.from_iterable(grouped.values())
        assert Counter(members) == Counter(words)

    @given(words=WORDS)
    def test_keys_come_in_order(self, words: list[str]) -> None:
        keys = tuple(group_by(words, FIRST_LETTER))
        falling = {(first, second) for first, second in itertools.pairwise(keys) if first >= second}
        assert not falling

    @given(pairs=PAIRS)
    def test_pairs_keep_each_value_under_its_key(self, pairs: list[tuple[str, int]]) -> None:
        counted = {key: Counter(values) for key, values in group_pairs(pairs).items()}
        assert counted == {key: count_paired_values(pairs, key) for key in dict(pairs)}

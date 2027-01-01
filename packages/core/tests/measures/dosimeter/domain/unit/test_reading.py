"""A reading describes itself, and what changed since an earlier reading of the same scope."""

import itertools
from collections import Counter

import msgspec
from hypothesis import given
from hypothesis import strategies as st
from radaway_core.measures.dosimeter.domain import describe_movement
from radaway_core.measures.dosimeter.services import KIND_KEY, rank_by
from radaway_testkit.readings import create_reading, create_source

GRADES_MOVED = st.integers(min_value=1, max_value=5)
KINDS = st.sampled_from(('a', 'b', 'c', 'd'))
SOURCES = st.lists(st.tuples(KINDS, st.integers(min_value=1, max_value=9)))


class TestDescribeChange:
    before = create_reading(grade=5, weight=120)

    @given(moved=GRADES_MOVED)
    def test_a_lower_grade_is_a_recovery_by_that_many_grades(self, moved: int) -> None:
        assert describe_movement(moved) == f'recovered {moved} grade(s)'

    @given(moved=GRADES_MOVED)
    def test_a_higher_grade_is_a_worsening_by_that_many_grades(self, moved: int) -> None:
        assert describe_movement(-moved) == f'worsened {moved} grade(s)'

    def test_no_movement_is_the_same_grade(self) -> None:
        assert describe_movement(0) == 'same grade'

    def test_a_better_reading_reports_the_recovery_beside_the_weight(self) -> None:
        after = create_reading(grade=4, weight=100)
        assert after.describe_change(self.before).endswith('recovered 1 grade(s), weight -20')

    def test_a_different_scope_is_not_compared(self) -> None:
        after = create_reading(grade=4, weight=100, scope=('pkg/a.py',))
        assert after.describe_change(self.before).startswith('not comparable')

    def test_a_reading_of_other_checks_is_not_compared(self) -> None:
        after = msgspec.structs.replace(self.before, only=('a',))
        assert after.describe_change(self.before).startswith('not comparable')


class TestKeepHeaviest:
    @given(pairs=SOURCES, top=st.integers(min_value=1, max_value=5))
    def test_nothing_left_out_weighs_more_than_what_is_kept(
        self, pairs: list[tuple[str, int]], top: int
    ) -> None:
        sources = tuple(create_source(kind, weight) for kind, weight in pairs)
        reading = msgspec.structs.replace(create_reading(grade=1, weight=1), items=sources)
        kept = Counter(item.weight for item in reading.keep_heaviest(top).items)
        left_out = Counter(item.weight for item in sources) - kept
        assert kept.total() == min(top, len(sources))
        assert not {weight for weight in left_out if weight > min(kept)}


def check_misranked(first: tuple[str, int], second: tuple[str, int]) -> bool:
    first_kind, first_weight = first
    second_kind, second_weight = second
    tied = first_weight == second_weight
    return first_weight < second_weight or (tied and first_kind > second_kind)


class TestRankKinds:
    @given(pairs=SOURCES)
    def test_each_kind_totals_its_weights(self, pairs: list[tuple[str, int]]) -> None:
        sources = tuple(create_source(kind, weight) for kind, weight in pairs)
        totals = Counter[str]()
        for kind, weight in pairs:
            totals[kind] += weight
        assert rank_by(sources, KIND_KEY) == dict(totals)

    @given(pairs=SOURCES)
    def test_kinds_come_heaviest_first_then_by_name(self, pairs: list[tuple[str, int]]) -> None:
        sources = tuple(create_source(kind, weight) for kind, weight in pairs)
        ranked = rank_by(sources, KIND_KEY).items()
        misranked = {pair for pair in itertools.pairwise(ranked) if check_misranked(*pair)}
        assert not misranked

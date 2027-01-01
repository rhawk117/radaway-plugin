"""Each line is charged once, for its heaviest source; findings on a whole file all count."""

import operator
from collections import Counter
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.checks.taxonomy import Principle, Reach
from radaway_core.measures.dosimeter.domain import Source
from radaway_core.measures.dosimeter.services import select_charged

if TYPE_CHECKING:
    from collections.abc import Sequence

WEIGHT_PART = operator.attrgetter('weight')
PLACE_KEY = operator.attrgetter('file', 'line')
FILES = st.sampled_from(('pkg/a.py', 'pkg/b.py'))
KINDS = st.sampled_from(('dense-line', 'name-too-short', 'name-missing-verb'))


def build_sources(lines: st.SearchStrategy[int]) -> st.SearchStrategy[list[Source]]:
    source = st.builds(
        Source,
        kind=KINDS,
        file=FILES,
        line=lines,
        weight=st.integers(min_value=0, max_value=5),
        summary=st.just('a finding'),
        principle=st.sampled_from(Principle),
        reach=st.just(Reach.ALPHA),
    )
    return st.lists(source)


def create_finding(weight: int) -> Source:
    return Source(
        kind='dense-line',
        file='pkg/a.py',
        line=54,
        weight=weight,
        summary='a finding',
        principle=Principle.KISS,
        reach=Reach.ALPHA,
    )


class TestSelectCharged:
    placed = build_sources(st.integers(min_value=2, max_value=5))
    whole_file = build_sources(st.just(1))

    @pytest.mark.regression
    @given(sources=placed)
    @example(sources=(create_finding(3), create_finding(5), create_finding(1))).via(
        'every finding on a line was charged'
    )
    def test_a_line_is_charged_its_heaviest_source(self, sources: Sequence[Source]) -> None:
        ascending = sorted(sources, key=WEIGHT_PART)
        heaviest = {PLACE_KEY(source): source.weight for source in ascending}
        charged = select_charged(sources)
        assert {PLACE_KEY(source): source.weight for source in charged} == heaviest
        assert len(charged) == len(heaviest)

    @given(sources=whole_file)
    def test_every_finding_on_a_whole_file_is_charged(self, sources: Sequence[Source]) -> None:
        assert Counter(select_charged(sources)) == Counter(sources)

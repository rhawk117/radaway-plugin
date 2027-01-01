"""Reach is worked out from where a finding's sites are, never labelled by hand."""

import itertools

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.checks.taxonomy import Principle, Reach, measure_reach

MODULES = st.sampled_from(('a.py', 'b.py', 'c.py', 'd.py'))
PRINCIPLES = st.sampled_from(Principle)
NOT_DRY = st.sampled_from(
    tuple(principle for principle in Principle if principle is not Principle.DRY)
)
REPEATS = st.integers(min_value=2, max_value=8)


class TestMeasureReach:
    @given(principle=PRINCIPLES, file=MODULES)
    def test_a_single_site_stays_alpha(self, principle: Principle, file: str) -> None:
        assert measure_reach(principle, (file,)) is Reach.ALPHA

    @given(principle=NOT_DRY, file=MODULES, count=REPEATS)
    def test_several_sites_in_one_module_are_beta(
        self, principle: Principle, file: str, count: int
    ) -> None:
        assert measure_reach(principle, (file,) * count) is Reach.BETA

    @given(
        principle=NOT_DRY,
        distinct=st.lists(MODULES, min_size=2, unique=True),
        extra=st.lists(MODULES),
    )
    def test_sites_in_two_modules_or_more_are_gamma(
        self, principle: Principle, distinct: list[str], extra: list[str]
    ) -> None:
        files = tuple(itertools.chain(distinct, extra))
        assert measure_reach(principle, files) is Reach.GAMMA

    @given(files=st.lists(MODULES, min_size=2))
    def test_any_repeated_duplicate_is_neutron(self, files: list[str]) -> None:
        assert measure_reach(Principle.DRY, files) is Reach.NEUTRON

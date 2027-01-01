"""The verdict passes, fails or cannot be told on the average and range of the deciding packages."""

from typing import TYPE_CHECKING

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.scores import Combined
from radaway_study.test_burden.verdict import VerdictPolicy

if TYPE_CHECKING:
    from radaway_study.test_burden.verdict import Verdict


def build_combined(bounds: tuple[float, float, float]) -> Combined:
    low, average, high = sorted(bounds)
    return Combined(average=average, low=low, high=high)


class TestVerdict:
    PASS_AVERAGE = 0.55
    PASS_FLOOR = 0.5
    FAIL_CEILING = 0.55

    ANY_SCORE = st.floats(min_value=0.0, max_value=1.0)
    ABOVE_FLOOR = st.floats(min_value=PASS_FLOOR, max_value=1.0, exclude_min=True)
    PASSING_SCORE = st.floats(min_value=PASS_AVERAGE, max_value=1.0)
    BELOW_CEILING = st.floats(min_value=0.0, max_value=FAIL_CEILING, exclude_max=True)
    AT_OR_BELOW_FLOOR = st.floats(min_value=0.0, max_value=PASS_FLOOR)
    AT_OR_ABOVE_CEILING = st.floats(min_value=FAIL_CEILING, max_value=1.0)
    BETWEEN_FLOOR_AND_CEILING = st.floats(
        min_value=PASS_FLOOR, max_value=FAIL_CEILING, exclude_min=True, exclude_max=True
    )
    PASSING = st.builds(build_combined, st.tuples(ABOVE_FLOOR, PASSING_SCORE, PASSING_SCORE))
    FAILING = st.builds(build_combined, st.tuples(BELOW_CEILING, BELOW_CEILING, BELOW_CEILING))
    UNDECIDED = st.builds(
        build_combined, st.tuples(AT_OR_BELOW_FLOOR, ANY_SCORE, AT_OR_ABOVE_CEILING)
    )
    UNDECIDED_STRADDLING_FLOOR = st.builds(
        build_combined,
        st.tuples(BETWEEN_FLOOR_AND_CEILING, BETWEEN_FLOOR_AND_CEILING, AT_OR_ABOVE_CEILING),
    )

    def find_verdict(self, combined: Combined | None) -> Verdict:
        return VerdictPolicy(combined=combined).verdict

    @given(combined=PASSING)
    @example(combined=Combined(average=0.55, low=0.51, high=0.6))
    @example(combined=Combined(average=0.55, low=0.55, high=0.55))
    def test_a_passing_average_over_a_range_above_the_floor_passes(
        self, combined: Combined
    ) -> None:
        assert self.find_verdict(combined) == 'passes'

    @given(combined=FAILING)
    @example(combined=Combined(average=0.5, low=0.4, high=0.5499))
    @example(combined=Combined(average=0.1, low=0.05, high=0.2))
    def test_a_range_below_the_ceiling_fails(self, combined: Combined) -> None:
        assert self.find_verdict(combined) == 'fails'

    @given(combined=st.one_of(UNDECIDED, UNDECIDED_STRADDLING_FLOOR))
    @example(combined=Combined(average=0.55, low=0.5, high=0.6))
    @example(combined=Combined(average=0.5, low=0.45, high=0.55))
    @example(combined=Combined(average=0.6, low=0.4, high=0.7))
    @example(combined=Combined(average=0.52, low=0.51, high=0.6))
    def test_a_range_touching_a_boundary_cannot_be_told(self, combined: Combined) -> None:
        assert self.find_verdict(combined) == 'cannot be told'

    @given(combined=st.none())
    @example(combined=None)
    def test_a_missing_package_cannot_be_told(self, combined: None) -> None:
        assert self.find_verdict(combined) == 'cannot be told'

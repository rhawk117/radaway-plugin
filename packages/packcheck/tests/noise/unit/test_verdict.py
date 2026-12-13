"""A rule passes the noise check while it fires at most its limit per thousand code lines."""

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_packcheck.domain import NoiseVerdict

LIMITS = st.floats(min_value=0, max_value=1000, allow_nan=False)
MARGINS = st.floats(min_value=0.01, max_value=1000, allow_nan=False)
NO_MARGIN = 0.0


class TestNoiseVerdict:
    @given(limit=LIMITS, margin=st.floats(min_value=0, max_value=1000, allow_nan=False))
    @example(limit=5.0, margin=NO_MARGIN)
    def test_a_density_at_or_under_the_limit_passes(self, limit: float, margin: float) -> None:
        density = max(limit - margin, NO_MARGIN)
        verdict = NoiseVerdict(rule='flow-x', hits=3, density=density, limit=limit)
        assert verdict.passed

    @given(limit=LIMITS, margin=MARGINS)
    def test_a_density_over_the_limit_fails(self, limit: float, margin: float) -> None:
        verdict = NoiseVerdict(rule='flow-x', hits=3, density=limit + margin, limit=limit)
        assert not verdict.passed

    def test_the_line_says_fail_and_the_numbers(self) -> None:
        verdict = NoiseVerdict(rule='flow-x', hits=40, density=5.5, limit=5.0)
        assert verdict.describe_line() == 'FAIL noise flow-x: 40 hits, 5.5 per KLOC (limit 5.0)'

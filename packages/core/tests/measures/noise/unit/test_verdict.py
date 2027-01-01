"""A check passes while it fires at most its limit per thousand code lines."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.measures.noise import NoiseVerdict, measure_noise
from radaway_testkit.readings import create_reading, create_source

if TYPE_CHECKING:
    from radaway_core.measures.dosimeter.domain import Reading

LIMITS = st.floats(min_value=0, max_value=1000, allow_nan=False)
MARGINS = st.floats(min_value=0.01, max_value=1000, allow_nan=False)
NO_MARGIN = 0.0


class TestNoiseVerdict:
    @given(limit=LIMITS, margin=st.floats(min_value=0, max_value=1000, allow_nan=False))
    @example(limit=5.0, margin=NO_MARGIN)
    def test_a_density_at_or_under_the_limit_passes(self, limit: float, margin: float) -> None:
        density = max(limit - margin, NO_MARGIN)
        verdict = NoiseVerdict(check='flow-x', hits=3, density=density, limit=limit)
        assert verdict.passed

    @given(limit=LIMITS, margin=MARGINS)
    def test_a_density_over_the_limit_fails(self, limit: float, margin: float) -> None:
        verdict = NoiseVerdict(check='flow-x', hits=3, density=limit + margin, limit=limit)
        assert not verdict.passed

    def test_a_failing_line_states_its_numbers(self) -> None:
        verdict = NoiseVerdict(check='flow-x', hits=40, density=5.5, limit=5.0)
        assert verdict.describe_line() == 'FAIL noise flow-x: 40 hits, 5.5 per KLOC (limit 5.0)'


class TestMeasureNoise:
    high_limit = 5.0
    low_limit = 0.5

    @pytest.fixture
    def reading(self) -> Reading:
        items = (create_source('flow-x'), create_source('flow-x'), create_source('dense-line'))
        quiet = create_reading(grade=1, weight=9)
        return msgspec.structs.replace(quiet, items=items, only=('flow-x', 'never-fires'))

    def test_hits_are_counted_per_thousand_lines(self, reading: Reading) -> None:
        verdicts = measure_noise(reading, self.high_limit)
        densities = {verdict.check: verdict.density for verdict in verdicts}
        assert densities == {'flow-x': 2.0, 'dense-line': 1.0, 'never-fires': 0.0}

    def test_a_picked_check_that_never_fired_passes(self, reading: Reading) -> None:
        verdicts = measure_noise(reading, self.low_limit)
        passed = {verdict.check for verdict in verdicts if verdict.passed}
        assert passed == {'never-fires'}

"""A field compared at three or more sites is reported; comparisons on self never are."""

from typing import TYPE_CHECKING

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_radengine.detectors.coupling import ScatteredDiscriminator
from radaway_radengine.detectors.domain import Limits
from radaway_testkit.corpora import build_corpus

if TYPE_CHECKING:
    from radaway_radengine.detectors.domain import Finding

SITES_REPORTED = st.integers(min_value=3, max_value=8)
SITES_QUIET = st.integers(min_value=1, max_value=2)


def build_order_checks(count: int) -> str:
    return ''.join(
        f"def check_{index}(order):\n    return order.status == 'open'\n\n\n"
        for index in range(count)
    )


def build_self_checks(count: int) -> str:
    methods = ''.join(
        f"    def check_{index}(self) -> bool:\n        return self.status == 'open'\n\n"
        for index in range(count)
    )
    return f'class Checks:\n{methods}'


class TestScatteredDiscriminator:
    detector = ScatteredDiscriminator(limits=Limits())

    def find_in(self, source: str) -> list[Finding]:
        corpus = build_corpus({'pkg/checks.py': source})
        findings = self.detector.find_problems(corpus)
        return list(findings)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_field_compared_at_three_or_more_sites_is_reported(self, count: int) -> None:
        [finding] = self.find_in(build_order_checks(count))
        assert finding.measure == count

    @given(count=SITES_QUIET)
    @example(count=2)
    def test_a_field_compared_at_fewer_sites_is_not_reported(self, count: int) -> None:
        assert not self.find_in(build_order_checks(count))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_comparisons_on_self_are_never_reported(self, count: int) -> None:
        assert not self.find_in(build_self_checks(count))

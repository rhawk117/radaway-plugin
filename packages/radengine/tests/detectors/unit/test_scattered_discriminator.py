"""A field compared at three or more sites is reported; comparisons on self never are."""

from typing import TYPE_CHECKING

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_radengine.detectors.discriminator import ScatteredDiscriminator
from radaway_radengine.detectors.domain import Limits
from radaway_testkit.corpora import (
    SITES_QUIET,
    SITES_REPORTED,
    build_corpus,
    build_order_checks,
)

if TYPE_CHECKING:
    from radaway_radengine.detectors.domain import Finding


def find_in(source: str) -> list[Finding]:
    detector = ScatteredDiscriminator(limits=Limits())
    corpus = build_corpus({'pkg/checks.py': source})
    return list(detector.find_problems(corpus))


def build_self_checks(count: int) -> str:
    methods = ''.join(
        f"    def check_{index}(self) -> bool:\n        return self.status == 'open'\n\n"
        for index in range(count)
    )
    return f'class Checks:\n{methods}'


NON_TEXT_LITERALS = st.sampled_from(('None', 'True', '0', '1.5', "b'open'"))


def build_literal_checks(count: int, literal: str) -> str:
    return ''.join(
        f'def check_{index}(order):\n    return order.status == {literal}\n\n\n'
        for index in range(count)
    )


def build_membership_checks(count: int) -> str:
    return ''.join(
        f"def check_{index}(response):\n    return 'Date' in response.headers\n\n\n"
        for index in range(count)
    )


MATCH_CHECK = (
    'def check_{index}(order):\n    match order.status:\n'
    '        case {literal}:\n            return {index}\n\n\n'
)


def build_match_checks(count: int, literal: str) -> str:
    return ''.join(MATCH_CHECK.format(index=index, literal=literal) for index in range(count))


class TestScatteredDiscriminator:
    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_field_compared_at_three_or_more_sites_is_reported(self, count: int) -> None:
        [finding] = find_in(build_order_checks(count))
        assert finding.measure == count

    @given(count=SITES_QUIET)
    @example(count=2)
    def test_a_field_compared_at_fewer_sites_is_not_reported(self, count: int) -> None:
        assert not find_in(build_order_checks(count))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_comparisons_on_self_are_never_reported(self, count: int) -> None:
        assert not find_in(build_self_checks(count))

    @given(count=SITES_REPORTED, literal=NON_TEXT_LITERALS)
    @example(count=3, literal='None')
    def test_a_field_compared_only_with_non_text_literals_is_not_reported(
        self, count: int, literal: str
    ) -> None:
        assert not find_in(build_literal_checks(count, literal))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_text_key_tested_against_an_attribute_is_reported(self, count: int) -> None:
        [finding] = find_in(build_membership_checks(count))
        assert finding.measure == count

    @given(count=SITES_REPORTED, literal=NON_TEXT_LITERALS)
    @example(count=3, literal='1')
    def test_a_match_on_non_text_patterns_is_not_reported(self, count: int, literal: str) -> None:
        assert not find_in(build_match_checks(count, literal))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_match_on_text_patterns_is_reported(self, count: int) -> None:
        [finding] = find_in(build_match_checks(count, "'open'"))
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_match_on_enum_members_is_not_reported(self, count: int) -> None:
        assert not find_in(build_match_checks(count, 'Color.RED'))

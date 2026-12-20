"""A field compared at three or more sites is reported; comparisons on self never are."""

import itertools
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_radengine.corpus.domain import Corpus
from radaway_radengine.corpus.store import collect_classes, collect_functions
from radaway_radengine.detectors.discriminator import ScatteredDiscriminator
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


TYPED_CHECK = "def check_{name}_{index}(item: {typename}):\n    return item.status == 'open'\n\n\n"


def build_typed_checks(count: int, typename: str) -> str:
    name = typename.lower()
    return ''.join(
        TYPED_CHECK.format(name=name, index=index, typename=typename) for index in range(count)
    )


NESTED_CHECK = (
    'def outer_{index}(item: Invoice):\n    def inner(item):\n'
    "        return item.status == 'open'\n    return inner\n\n\n"
)


def build_indexed_corpus(source: str) -> Corpus:
    corpus = build_corpus({'pkg/checks.py': source})
    functions = itertools.chain.from_iterable(map(collect_functions, corpus.files))
    classes = itertools.chain.from_iterable(map(collect_classes, corpus.files))
    return Corpus(files=corpus.files, functions=tuple(functions), classes=tuple(classes))


TYPED_CLASSES = 'class Invoice:\n    status: str\n\n\nclass Ticket:\n    status: str\n\n\n'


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

    @given(count=SITES_REPORTED, literal=NON_TEXT_LITERALS)
    @example(count=3, literal='None')
    def test_a_field_compared_only_with_non_text_literals_is_not_reported(
        self, count: int, literal: str
    ) -> None:
        assert not self.find_in(build_literal_checks(count, literal))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_text_key_tested_against_an_attribute_is_reported(self, count: int) -> None:
        [finding] = self.find_in(build_membership_checks(count))
        assert finding.measure == count

    @given(count=SITES_REPORTED, literal=NON_TEXT_LITERALS)
    @example(count=3, literal='1')
    def test_a_match_on_non_text_patterns_is_not_reported(self, count: int, literal: str) -> None:
        assert not self.find_in(build_match_checks(count, literal))

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_match_on_text_patterns_is_reported(self, count: int) -> None:
        [finding] = self.find_in(build_match_checks(count, "'open'"))
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_match_on_enum_members_is_not_reported(self, count: int) -> None:
        assert not self.find_in(build_match_checks(count, 'Color.RED'))


class TestTypedReceivers:
    detector = ScatteredDiscriminator(limits=Limits())

    def find_in(self, source: str) -> list[Finding]:
        corpus = build_indexed_corpus(source)
        findings = self.detector.find_problems(corpus)
        return list(findings)

    @given(count=SITES_QUIET)
    @example(count=2)
    def test_receivers_of_different_classes_are_counted_apart(self, count: int) -> None:
        source = TYPED_CLASSES + build_typed_checks(count, 'Invoice')
        source += build_typed_checks(count, 'Ticket')
        assert not self.find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_receivers_of_one_class_are_reported(self, count: int) -> None:
        source = TYPED_CLASSES + build_typed_checks(count, 'Invoice')
        [finding] = self.find_in(source)
        assert finding.measure == count
        assert finding.summary.startswith('Invoice.status ')

    typed_count = 2

    @given(count=SITES_REPORTED)
    @example(count=4)
    def test_untyped_receivers_group_by_attribute_name_when_no_class_owns_it(
        self, count: int
    ) -> None:
        [finding] = self.find_in(build_order_checks(count))
        assert finding.measure == count

    @given(typed_count=SITES_QUIET, untyped_count=SITES_REPORTED)
    @example(typed_count=2, untyped_count=4)
    def test_untyped_receivers_join_the_only_class_that_owns_the_attribute(
        self, typed_count: int, untyped_count: int
    ) -> None:
        typed = build_typed_checks(typed_count, 'Invoice')
        source = TYPED_CLASSES + typed + build_order_checks(untyped_count)
        [finding] = self.find_in(source)
        assert finding.measure == typed_count + untyped_count

    @given(typed_count=SITES_QUIET, untyped_count=SITES_REPORTED)
    @example(typed_count=2, untyped_count=4)
    def test_untyped_receivers_stay_apart_when_two_classes_own_the_attribute(
        self, typed_count: int, untyped_count: int
    ) -> None:
        typed = build_typed_checks(typed_count, 'Invoice')
        typed += build_typed_checks(typed_count, 'Ticket')
        source = TYPED_CLASSES + typed + build_order_checks(untyped_count)
        [finding] = self.find_in(source)
        assert finding.measure == untyped_count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_untyped_inner_parameter_does_not_take_an_outer_local_type(self, count: int) -> None:
        typed = build_typed_checks(self.typed_count, 'Invoice')
        typed += build_typed_checks(self.typed_count, 'Ticket')
        nested = ''.join(NESTED_CHECK.format(index=index) for index in range(count))
        [finding] = self.find_in(TYPED_CLASSES + typed + nested)
        assert finding.measure == count


LITERAL_CLASS = (
    "from typing import Literal\n\n\nclass Invoice:\n    status: Literal['open', 'closed']\n\n\n"
)
ORDER_LITERAL_CLASS = (
    "from typing import Literal\n\n\nclass Order:\n    status: Literal['open', 'closed']\n\n\n"
)
ALIAS_CLASS = (
    "from typing import Literal\n\ntype Status = Literal['open', 'closed']\n\n\n"
    'class Invoice:\n    status: Status\n\n\n'
)
SUBCLASS = 'class Special(Invoice):\n    pass\n\n\n'
REDECLARING_SUBCLASS = 'class Special(Invoice):\n    status: str\n\n\n'
DUPLICATE_BASE = 'class Invoice:\n    status: str\n\n\n'
UNRESOLVED_CLASS = 'class Invoice:\n    status: Status\n\n\n'
DIAMOND_ROOT = (
    "from typing import Literal\n\n\nclass Base:\n    status: Literal['open', 'closed']\n\n\n"
)
DIAMOND_TEXT_FIRST = 'class First(Base):\n    status: str\n\n\n'
DIAMOND_LITERAL_FIRST = 'class First(Base):\n    pass\n\n\n'
DIAMOND_LITERAL_SECOND = 'class Second(Base):\n    pass\n\n\n'
DIAMOND_TAIL = 'class Special(First, Second):\n    pass\n\n\n'
INCONSISTENT_ORDER = (
    'class Other:\n    pass\n\n\n'
    'class First(Base, Other):\n    pass\n\n\n'
    'class Second(Other, Base):\n    pass\n\n\n'
    'class Special(First, Second):\n    pass\n\n\n'
)


class TestLiteralFields:
    detector = ScatteredDiscriminator(limits=Limits())

    def find_in(self, source: str) -> list[Finding]:
        corpus = build_indexed_corpus(source)
        findings = self.detector.find_problems(corpus)
        return list(findings)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_through_typed_receivers_is_not_reported(self, count: int) -> None:
        source = LITERAL_CLASS + build_typed_checks(count, 'Invoice')
        assert not self.find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_alias_field_through_typed_receivers_is_not_reported(
        self, count: int
    ) -> None:
        source = ALIAS_CLASS + build_typed_checks(count, 'Invoice')
        assert not self.find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_through_untyped_receivers_is_reported(self, count: int) -> None:
        [finding] = self.find_in(LITERAL_CLASS + build_order_checks(count))
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_untyped_reads_merged_into_a_literal_field_are_reported_without_the_typed_read(
        self, count: int
    ) -> None:
        source = ORDER_LITERAL_CLASS + build_typed_checks(1, 'Order') + build_order_checks(count)
        [finding] = self.find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_alias_not_bound_in_the_module_leaves_the_field_reported(self, count: int) -> None:
        source = UNRESOLVED_CLASS + build_typed_checks(count, 'Invoice')
        [finding] = self.find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_of_a_base_class_through_typed_subclass_receivers_is_not_reported(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + SUBCLASS + build_typed_checks(count, 'Special')
        assert not self.find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_subclass_redeclaring_the_field_as_text_is_reported(self, count: int) -> None:
        source = LITERAL_CLASS + REDECLARING_SUBCLASS + build_typed_checks(count, 'Special')
        [finding] = self.find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_base_name_shared_by_two_classes_contributes_no_literal_field(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + DUPLICATE_BASE + SUBCLASS + build_typed_checks(count, 'Special')
        [finding] = self.find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_two_classes_of_one_name_never_lend_literal_fields_to_each_other(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + DUPLICATE_BASE + build_typed_checks(count, 'Invoice')
        [finding] = self.find_in(source)
        assert finding.measure == count


class TestLiteralDiamonds:
    detector = ScatteredDiscriminator(limits=Limits())

    def find_in(self, source: str) -> list[Finding]:
        corpus = build_indexed_corpus(source)
        findings = self.detector.find_problems(corpus)
        return list(findings)

    @pytest.mark.regression
    @given(count=SITES_REPORTED)
    @example(count=3).via('the union of inherited Literal fields hid a redeclaration as str')
    def test_a_first_base_redeclaring_the_literal_as_text_is_reported_in_a_diamond(
        self, count: int
    ) -> None:
        source = DIAMOND_ROOT + DIAMOND_TEXT_FIRST + DIAMOND_LITERAL_SECOND + DIAMOND_TAIL
        source += build_typed_checks(count, 'Special')
        [finding] = self.find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_diamond_where_every_base_keeps_the_literal_is_not_reported(self, count: int) -> None:
        source = DIAMOND_ROOT + DIAMOND_LITERAL_FIRST + DIAMOND_LITERAL_SECOND + DIAMOND_TAIL
        source += build_typed_checks(count, 'Special')
        assert not self.find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_class_with_an_unbuildable_resolution_order_has_no_literal_fields(
        self, count: int
    ) -> None:
        source = DIAMOND_ROOT + INCONSISTENT_ORDER + build_typed_checks(count, 'Special')
        [finding] = self.find_in(source)
        assert finding.measure == count

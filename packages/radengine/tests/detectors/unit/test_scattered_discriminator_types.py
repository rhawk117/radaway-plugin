"""Typed receivers group by declaring class; Literal fields are never reported."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_testkit.corpora import (
    SITES_QUIET,
    SITES_REPORTED,
    build_order_checks,
    find_in,
)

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

TYPED_CLASSES = 'class Invoice:\n    status: str\n\n\nclass Ticket:\n    status: str\n\n\n'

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
OPTIONAL_FIELD_CLASS = (
    'from typing import Literal, Optional\n\n\nclass Invoice:\n    status: {form}\n\n\n'
)
OLD_ALIAS_CLASS = (
    'from typing import Literal, Optional, TypeAlias\n\n{alias}\n\n\n'
    'class Invoice:\n    status: Status\n\n\n'
)
UNANNOTATED_CLASS = "class Invoice:\n    def __init__(self):\n        self.status = 'open'\n\n\n"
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


class TestTypedReceivers:
    typed_count = 2

    @given(count=SITES_QUIET)
    @example(count=2)
    def test_receivers_of_different_classes_are_counted_apart(self, count: int) -> None:
        source = TYPED_CLASSES + build_typed_checks(count, 'Invoice')
        source += build_typed_checks(count, 'Ticket')
        assert not find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_receivers_of_one_class_are_reported(self, count: int) -> None:
        source = TYPED_CLASSES + build_typed_checks(count, 'Invoice')
        [finding] = find_in(source)
        assert finding.measure == count
        assert finding.summary.startswith('Invoice.status ')

    @given(count=SITES_REPORTED)
    @example(count=4)
    def test_untyped_receivers_group_by_attribute_name_when_no_class_owns_it(
        self, count: int
    ) -> None:
        [finding] = find_in(build_order_checks(count))
        assert finding.measure == count

    @given(typed_count=SITES_QUIET, untyped_count=SITES_REPORTED)
    @example(typed_count=2, untyped_count=4)
    def test_untyped_receivers_join_the_only_class_that_owns_the_attribute(
        self, typed_count: int, untyped_count: int
    ) -> None:
        typed = build_typed_checks(typed_count, 'Invoice')
        source = TYPED_CLASSES + typed + build_order_checks(untyped_count)
        [finding] = find_in(source)
        assert finding.measure == typed_count + untyped_count

    @given(typed_count=SITES_QUIET, untyped_count=SITES_REPORTED)
    @example(typed_count=2, untyped_count=4)
    def test_untyped_receivers_stay_apart_when_two_classes_own_the_attribute(
        self, typed_count: int, untyped_count: int
    ) -> None:
        typed = build_typed_checks(typed_count, 'Invoice')
        typed += build_typed_checks(typed_count, 'Ticket')
        source = TYPED_CLASSES + typed + build_order_checks(untyped_count)
        [finding] = find_in(source)
        assert finding.measure == untyped_count

    @given(base_count=st.just(2), subclass_count=SITES_QUIET)
    @example(base_count=2, subclass_count=1)
    def test_receivers_across_a_class_hierarchy_group_under_the_declaring_class(
        self, base_count: int, subclass_count: int
    ) -> None:
        source = TYPED_CLASSES + SUBCLASS + build_typed_checks(base_count, 'Invoice')
        source += build_typed_checks(subclass_count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == base_count + subclass_count
        assert finding.summary.startswith('Invoice.status ')

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_attribute_no_class_annotates_groups_under_the_receivers_class(
        self, count: int
    ) -> None:
        source = UNANNOTATED_CLASS + SUBCLASS + build_typed_checks(count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == count
        assert finding.summary.startswith('Special.status ')

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_untyped_inner_parameter_does_not_take_an_outer_local_type(self, count: int) -> None:
        typed = build_typed_checks(self.typed_count, 'Invoice')
        typed += build_typed_checks(self.typed_count, 'Ticket')
        nested = ''.join(NESTED_CHECK.format(index=index) for index in range(count))
        [finding] = find_in(TYPED_CLASSES + typed + nested)
        assert finding.measure == count


class TestLiteralFields:
    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_through_typed_receivers_is_not_reported(self, count: int) -> None:
        source = LITERAL_CLASS + build_typed_checks(count, 'Invoice')
        assert not find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_alias_field_through_typed_receivers_is_not_reported(
        self, count: int
    ) -> None:
        source = ALIAS_CLASS + build_typed_checks(count, 'Invoice')
        assert not find_in(source)

    @given(
        count=SITES_REPORTED,
        form=st.sampled_from((
            "Literal['open', 'closed'] | None",
            "None | Literal['open', 'closed']",
            "Optional[Literal['open', 'closed']]",
        )),
    )
    @example(count=3, form="Literal['open'] | None")
    def test_a_literal_joined_with_none_through_typed_receivers_is_not_reported(
        self, count: int, form: str
    ) -> None:
        source = OPTIONAL_FIELD_CLASS.format(form=form) + build_typed_checks(count, 'Invoice')
        assert not find_in(source)

    @given(
        count=SITES_REPORTED,
        alias=st.sampled_from((
            "Status = Literal['open', 'closed']",
            "Status: TypeAlias = Literal['open', 'closed']",
            "Status = Literal['open'] | None",
            "Status: TypeAlias = Optional[Literal['open']]",
        )),
    )
    @example(count=3, alias="Status = Literal['open']")
    def test_an_old_style_literal_alias_through_typed_receivers_is_not_reported(
        self, count: int, alias: str
    ) -> None:
        source = OLD_ALIAS_CLASS.format(alias=alias) + build_typed_checks(count, 'Invoice')
        assert not find_in(source)

    @given(
        count=SITES_REPORTED,
        form=st.sampled_from(('str | None', 'Optional[str]', "Literal['open'] | str", 'None')),
    )
    @example(count=3, form='str | None')
    def test_a_field_with_an_open_value_set_through_typed_receivers_is_reported(
        self, count: int, form: str
    ) -> None:
        source = OPTIONAL_FIELD_CLASS.format(form=form) + build_typed_checks(count, 'Invoice')
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_alias_joining_a_literal_with_text_leaves_the_field_reported(
        self, count: int
    ) -> None:
        alias = "Status = Literal['open'] | str"
        source = OLD_ALIAS_CLASS.format(alias=alias) + build_typed_checks(count, 'Invoice')
        [finding] = find_in(source)
        assert finding.measure == count


class TestLiteralFieldScopes:
    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_through_untyped_receivers_is_reported(self, count: int) -> None:
        [finding] = find_in(LITERAL_CLASS + build_order_checks(count))
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_untyped_reads_merged_into_a_literal_field_are_reported_without_the_typed_read(
        self, count: int
    ) -> None:
        source = ORDER_LITERAL_CLASS + build_typed_checks(1, 'Order') + build_order_checks(count)
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_an_alias_not_bound_in_the_module_leaves_the_field_reported(self, count: int) -> None:
        source = UNRESOLVED_CLASS + build_typed_checks(count, 'Invoice')
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_literal_field_of_a_base_class_through_typed_subclass_receivers_is_not_reported(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + SUBCLASS + build_typed_checks(count, 'Special')
        assert not find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_subclass_redeclaring_the_field_as_text_is_reported(self, count: int) -> None:
        source = LITERAL_CLASS + REDECLARING_SUBCLASS + build_typed_checks(count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_base_name_shared_by_two_classes_contributes_no_literal_field(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + DUPLICATE_BASE + SUBCLASS + build_typed_checks(count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_two_classes_of_one_name_never_lend_literal_fields_to_each_other(
        self, count: int
    ) -> None:
        source = LITERAL_CLASS + DUPLICATE_BASE + build_typed_checks(count, 'Invoice')
        [finding] = find_in(source)
        assert finding.measure == count


class TestLiteralDiamonds:
    @pytest.mark.regression
    @given(count=SITES_REPORTED)
    @example(count=3).via('the union of inherited Literal fields hid a redeclaration as str')
    def test_a_first_base_redeclaring_the_literal_as_text_is_reported_in_a_diamond(
        self, count: int
    ) -> None:
        source = DIAMOND_ROOT + DIAMOND_TEXT_FIRST + DIAMOND_LITERAL_SECOND + DIAMOND_TAIL
        source += build_typed_checks(count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == count

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_diamond_where_every_base_keeps_the_literal_is_not_reported(self, count: int) -> None:
        source = DIAMOND_ROOT + DIAMOND_LITERAL_FIRST + DIAMOND_LITERAL_SECOND + DIAMOND_TAIL
        source += build_typed_checks(count, 'Special')
        assert not find_in(source)

    @given(count=SITES_REPORTED)
    @example(count=3)
    def test_a_class_with_an_unbuildable_resolution_order_has_no_literal_fields(
        self, count: int
    ) -> None:
        source = DIAMOND_ROOT + INCONSISTENT_ORDER + build_typed_checks(count, 'Special')
        [finding] = find_in(source)
        assert finding.measure == count

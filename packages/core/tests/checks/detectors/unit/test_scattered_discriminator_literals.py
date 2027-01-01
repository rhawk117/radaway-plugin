"""Literal fields, however declared, are never reported through typed receivers."""

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_testkit.corpora import (
    SITES_REPORTED,
    SUBCLASS,
    build_order_checks,
    build_typed_checks,
    find_in,
)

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
    'class Invoice:\n    status: {name}\n\n\n'
)
REDECLARING_SUBCLASS = 'class Special(Invoice):\n    status: str\n\n\n'
DUPLICATE_BASE = 'class Invoice:\n    status: str\n\n\n'
UNRESOLVED_CLASS = 'class Invoice:\n    status: Status\n\n\n'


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
        source = OLD_ALIAS_CLASS.format(alias=alias, name='Status')
        assert not find_in(source + build_typed_checks(count, 'Invoice'))

    @given(count=SITES_REPORTED, name=st.sampled_from(('Status', 'State')))
    @example(count=3, name='State')
    def test_a_chained_literal_alias_through_typed_receivers_is_not_reported_under_either_name(
        self, count: int, name: str
    ) -> None:
        alias = "Status = State = Literal['open', 'closed']"
        source = OLD_ALIAS_CLASS.format(alias=alias, name=name)
        assert not find_in(source + build_typed_checks(count, 'Invoice'))

    @given(count=SITES_REPORTED, name=st.sampled_from(('Status', 'State')))
    @example(count=3, name='State')
    def test_a_chained_alias_of_text_leaves_the_field_reported_under_either_name(
        self, count: int, name: str
    ) -> None:
        source = OLD_ALIAS_CLASS.format(alias='Status = State = str', name=name)
        [finding] = find_in(source + build_typed_checks(count, 'Invoice'))
        assert finding.measure == count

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
        source = OLD_ALIAS_CLASS.format(alias=alias, name='Status')
        [finding] = find_in(source + build_typed_checks(count, 'Invoice'))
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

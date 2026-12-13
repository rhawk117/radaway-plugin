"""A declared type is read the same way however its union is written."""

import ast

from hypothesis import given
from hypothesis import strategies as st
from radaway_radengine.corpus.declared import read_declared_type

NAMES = st.from_regex(r'[A-Z][a-z]{2,8}', fullmatch=True).filter(str.isidentifier)
UNIONS = st.frozensets(NAMES.filter('Optional'.__ne__), min_size=1, max_size=4)


def read_members(text: str) -> frozenset[str]:
    annotation = ast.parse(text, mode='eval').body
    return read_declared_type(annotation).members


@given(names=UNIONS)
def test_a_union_declares_its_members_without_none(names: frozenset[str]) -> None:
    written = ' | '.join(names)
    assert read_members(f'{written} | None') == names


@given(names=UNIONS)
def test_optional_declares_what_it_wraps(names: frozenset[str]) -> None:
    written = ' | '.join(names)
    assert read_members(f'Optional[{written}]') == names


@given(names=UNIONS)
def test_a_quoted_annotation_is_read_as_written(names: frozenset[str]) -> None:
    written = ' | '.join(names)
    assert read_members(repr(written)) == names


def test_a_missing_annotation_declares_nothing() -> None:
    assert not read_declared_type(None).members

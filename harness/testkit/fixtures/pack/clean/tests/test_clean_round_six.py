"""The shapes that replace the owner's test smells: one claim per assert, sets, properties."""

import filecmp

from hypothesis import given
from hypothesis import strategies as st


def test_scope_leaves_billing_out(named):
    assert 'billing.py' not in named


def test_scope_counts_fewer_lines(reading, whole):
    assert reading.code_lines < whole.code_lines


def test_copies_match(copy, fixtures, names):
    _, mismatched, unreadable = filecmp.cmpfiles(copy, fixtures, names, shallow=False)
    assert not mismatched
    assert not unreadable


def test_one_item(items):
    [item] = items
    assert item['identifier'] == 'I1'


def test_found_names(found):
    assert set(found) == {'a', 'b'}


@given(value=st.integers(min_value=1))
def test_positive(value):
    assert value

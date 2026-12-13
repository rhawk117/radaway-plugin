"""The owner's test smells: packed, sequence-equal and all() assertions, and parametrize."""

import pytest


def test_packed(named, reading, whole):
    assert ('billing.py' in named, reading.code_lines < whole.code_lines) == (False, True)


def test_packed_capture(code, capsys):
    assert (code, 'ruff is not on PATH' in capsys.readouterr().err) == (EXIT_FAILED, True)


def test_all_files(copy, fixtures, names):
    assert all(copy.joinpath(name).read_text(encoding='utf-8') == fixtures.joinpath(name).read_text(encoding='utf-8') for name in names)


def test_packed_list(code, items):
    assert (code, [(item['identifier'], item['text']) for item in items]) == (EXIT_OK, [('I1', 'single quotes')],)


def test_sorted(found):
    assert sorted(found) == ['a', 'b']


@pytest.mark.parametrize('value', [1, 2])
def test_parametrized(value):
    assert value


@pytest.fixture(params=[1, 2])
def number(request):
    return request.param


def test_order_is_saved_and_mailed(order):
    assert order

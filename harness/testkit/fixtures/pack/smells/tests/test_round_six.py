"""The owner's test smells: packed, sequence-equal and all() assertions, parametrize, and patched streams."""

import contextlib
import io
import sys
from unittest.mock import patch

import pytest


def test_packed(named, reading, whole):
    assert ('billing.py' in named, reading.code_lines < whole.code_lines) == (False, True)


def test_packed_capture(code, capsys):
    assert (code, 'ruff is not on PATH' in capsys.readouterr().err) == (ExitCode.FAILED, True)


def test_all_files(copy, fixtures, names):
    assert all(copy.joinpath(name).read_text(encoding='utf-8') == fixtures.joinpath(name).read_text(encoding='utf-8') for name in names)


def test_packed_list(code, items):
    assert (code, [(item['identifier'], item['text']) for item in items]) == (ExitCode.PASSED, [('I1', 'single quotes')],)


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


def test_redirected_output(report):
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        report.show()
    assert 'total' in printed.getvalue()


def test_replaced_input(report, monkeypatch):
    monkeypatch.setattr(sys, 'stdin', io.StringIO('yes'))
    assert report.confirm()


def test_replaced_input_by_path(report, monkeypatch):
    monkeypatch.setattr('sys.stdin', io.StringIO('yes'))
    assert report.confirm()


@patch('sys.stdout')
def test_mocked_output(printed, report):
    report.show()
    assert printed.write.called


def test_assigned_errors(report):
    sys.stderr = io.StringIO()
    report.warn()
    assert 'late' in sys.stderr.getvalue()

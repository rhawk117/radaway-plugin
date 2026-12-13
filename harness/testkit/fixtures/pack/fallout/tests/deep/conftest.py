import pytest

from ledger.books import Book


@pytest.fixture
def book() -> Book:
    opened = Book('bo')
    opened.record(1)
    return opened

import pytest

from ledger.books import Book


@pytest.fixture
def book() -> Book:
    return Book('ana')


@pytest.fixture(autouse=True)
def quiet_logs() -> None:
    return None

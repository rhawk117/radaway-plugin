from ledger.books import total
from tests.helpers import fill_book


def test_total() -> None:
    assert total([1, 2]) == 3


def test_balance(book) -> None:
    fill_book(book, [5])
    assert book.balance() == 5

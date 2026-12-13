from ledger.books import Book


def fill_book(book: Book, amounts: list[int]) -> Book:
    for amount in amounts:
        book.record(amount)
    return book


class FakeClock:
    def now(self) -> int:
        return 0

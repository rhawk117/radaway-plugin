class Book:
    def __init__(self, owner: str) -> None:
        self.owner = owner
        self.entries: list[int] = []

    def record(self, amount: int) -> None:
        self.entries.append(amount)

    def balance(self) -> int:
        return total(self.entries)


def total(amounts: list[int]) -> int:
    return sum(amounts)


def audit(book: Book) -> bool:
    return book.balance() >= 0


def close_book(book: Book) -> list[int]:
    closed = list(book.entries)
    book.entries.clear()
    return closed

from ledger import books


def render(book: books.Book) -> str:
    balance = book.balance()
    return f'{book.owner}: {balance}'

from ledger.books import audit


def test_audit(book) -> None:
    assert audit(book)

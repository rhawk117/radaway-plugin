"""The ledger fixture's fallout, worked out by hand: each function's weight."""

from types import MappingProxyType

HAND_WEIGHED = MappingProxyType({
    'ledger.books:Book.__init__': 27,
    'ledger.books:Book.record': 19,
    'ledger.report:render': 14,
    'ledger.books:Book.balance': 13,
    'ledger.books:audit': 10,
    'ledger.books:total': 6,
    'ledger.books:close_book': 4,
})

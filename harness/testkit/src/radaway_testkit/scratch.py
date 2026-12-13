"""The package every report command test judges: one function and the test that covers it."""

from types import MappingProxyType

BASE_FILES = MappingProxyType({
    'pkg/__init__.py': '',
    'pkg/totals.py': """
        def add_prices(prices: list[int]) -> int:
            return sum(prices)
        """,
    'tests/__init__.py': '',
    'tests/test_totals.py': """
        from pkg.totals import add_prices


        def test_add_prices() -> None:
            assert add_prices([1, 2]) == 3
        """,
})
NONE_ON_FAILURE = MappingProxyType({
    'pkg/totals.py': """
        def add_prices(prices: list[int]) -> int:
            return sum(prices)


        def read_price(text: str) -> int | None:
            try:
                return int(text)
            except ValueError:
                return None
        """,
})

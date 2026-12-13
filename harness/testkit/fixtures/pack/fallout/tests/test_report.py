from ledger import report
from tests.helpers import FakeClock


class TestRender:
    def setup_method(self) -> None:
        self.clock = FakeClock()

    def test_render(self, book) -> None:
        assert report.render(book) == 'ana: 0'

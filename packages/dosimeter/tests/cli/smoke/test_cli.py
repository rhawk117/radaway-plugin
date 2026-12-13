"""The dosimeter command line over the relational fixture, saved and compared."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_OK, EXIT_USAGE
from radaway_dosimeter import main

if TYPE_CHECKING:
    from pathlib import Path


class TestDosimeterCommand:
    @pytest.fixture
    def saved(self, shop: Path, shop_tests: Path, tmp_path: Path) -> Path:
        target = tmp_path.joinpath('before.json')
        main([str(shop), '--tests', str(shop_tests), '--save', str(target)])
        return target

    def test_a_reading_prints_the_gauge(
        self, shop: Path, shop_tests: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main([str(shop), '--tests', str(shop_tests)])
        assert code == EXIT_OK
        assert capsys.readouterr().out.startswith('Dosimeter: ')

    def test_comparing_the_same_code_reports_no_change(
        self, shop: Path, shop_tests: Path, saved: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        capsys.readouterr()
        main([str(shop), '--tests', str(shop_tests), '--compare', str(saved)])
        assert capsys.readouterr().out.rstrip().endswith('same grade, weight +0')

    def test_an_unknown_option_is_a_usage_error(self, shop: Path) -> None:
        assert main([str(shop), '--nonsense']) == EXIT_USAGE

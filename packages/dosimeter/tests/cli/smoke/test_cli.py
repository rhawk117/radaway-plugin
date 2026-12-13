"""The dosimeter command line over the relational fixture, saved and compared."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_OK, EXIT_USAGE
from radaway_dosimeter import main

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


class TestDosimeterCommand:
    @pytest.fixture
    def shop_arguments(self, shop_package: Path, shop_tests: Path) -> Sequence[str]:
        return (str(shop_package), '--tests', str(shop_tests))

    @pytest.fixture
    def saved(self, shop_arguments: Sequence[str], tmp_path: Path) -> Path:
        target = tmp_path.joinpath('before.json')
        main((*shop_arguments, '--save', str(target)))
        return target

    def test_a_reading_prints_the_gauge(
        self, shop_arguments: Sequence[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(shop_arguments)
        assert code == EXIT_OK
        assert capsys.readouterr().out.startswith('Dosimeter: ')

    def test_comparing_the_same_code_reports_no_change(
        self, shop_arguments: Sequence[str], saved: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        capsys.readouterr()
        main((*shop_arguments, '--compare', str(saved)))
        assert capsys.readouterr().out.rstrip().endswith('same grade, weight +0')

    def test_an_unknown_option_is_a_usage_error(self, shop_package: Path) -> None:
        assert main((str(shop_package), '--nonsense')) == EXIT_USAGE

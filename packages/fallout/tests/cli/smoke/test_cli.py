"""The fallout command line: every function of a package weighed with its tests."""

from typing import TYPE_CHECKING

import msgspec
from radaway_core.cli import EXIT_OK
from radaway_fallout import main
from radaway_fallout.weighing import FalloutReport

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


class TestFalloutCommand:
    def test_the_ledger_is_weighed_heaviest_first(
        self, repository_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fixtures = repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'fallout')
        ledger = str(fixtures.joinpath('ledger'))
        tests = str(fixtures.joinpath('tests'))
        code = main((ledger, tests, '--top', '1'))
        report = msgspec.json.decode(capsys.readouterr().out, type=FalloutReport)
        [heaviest] = report.weights
        assert code == EXIT_OK
        assert heaviest.function == 'ledger.books:Book.__init__'
        assert heaviest.weight == 27

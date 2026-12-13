"""The fallout command line: every function of a package weighed with its tests."""

import json
from typing import TYPE_CHECKING

from radaway_core.cli import EXIT_OK
from radaway_fallout import main

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


class TestFalloutCommand:
    def test_the_ledger_is_weighed_heaviest_first(
        self, repository_root: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fixtures = repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'fallout')
        roots = [str(fixtures.joinpath('ledger')), str(fixtures.joinpath('tests'))]
        code = main([*roots, '--top', '1'])
        weighed = json.loads(capsys.readouterr().out)
        [heaviest] = weighed['weights']
        assert code == EXIT_OK
        assert heaviest['function'] == 'ledger.books:Book.__init__'
        assert heaviest['weight'] == 27

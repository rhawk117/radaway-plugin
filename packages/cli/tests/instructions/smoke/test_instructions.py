"""The instructions command: items as JSON, and a usable error when a linter is missing."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_core.instructions.extract import Item

if TYPE_CHECKING:
    from pathlib import Path


class TestInstructionsCommand:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> Path:
        tmp_path.joinpath('CLAUDE.md').write_text('# Style\n\n- single quotes\n', encoding='utf-8')
        tmp_path.joinpath('app.py').write_text('total = 1\n', encoding='utf-8')
        return tmp_path

    def test_the_items_are_numbered(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('instructions', str(repository)))
        printed = capsys.readouterr().out
        [item] = msgspec.json.decode(printed, type=list[Item])
        assert code == ExitCode.PASSED
        assert item.identifier == 'I1'
        assert item.text == 'single quotes'

    def test_a_missing_linter_exits_one_with_its_name(
        self, repository: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv('PATH', str(repository))
        code = main(('instructions', str(repository), '--find', 'print'))
        assert code == ExitCode.FAILED
        assert 'ruff is not on PATH' in capsys.readouterr().err

    def test_a_search_names_the_rule_that_matches_every_term(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main(('instructions', str(repository), '--find', 'print', 'T201'))
        assert 'T201' in capsys.readouterr().out

    def test_a_settings_search_prints_setting_names(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main(('instructions', str(repository), '--settings', '--find', 'max_args'))
        assert 'linter.pylint.max_args' in capsys.readouterr().out

"""The instructions command line: items as JSON, and a usable error when a linter is missing."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_instructions import main
from radaway_instructions.extract import Item

if TYPE_CHECKING:
    from pathlib import Path


class TestInstructionsCommand:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> Path:
        tmp_path.joinpath('CLAUDE.md').write_text('# Style\n\n- single quotes\n', encoding='utf-8')
        return tmp_path

    def test_extract_prints_numbered_items(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('extract', str(repository)))
        printed = capsys.readouterr().out
        [item] = msgspec.json.decode(printed, type=list[Item])
        assert code == EXIT_OK
        assert item.identifier == 'I1'
        assert item.text == 'single quotes'

    def test_a_missing_linter_exits_one_with_its_name(
        self, repository: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv('PATH', str(repository))
        code = main(('catalog', 'ruff-rules', str(repository), 'print'))
        assert code == EXIT_FAILED
        assert 'ruff is not on PATH' in capsys.readouterr().err

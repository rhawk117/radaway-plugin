"""Every instruction file in a repository is found, vendored copies are not, items number on."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.instructions.extract import extract_items
from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.instructions.extract import Item


class TestExtractItems:
    @pytest.fixture
    def items(self, tmp_path: Path) -> Sequence[Item]:
        files = {
            'CLAUDE.md': '- run uv\n',
            '.claude/rules/python.md': '---\npaths: src/**\n---\n- single quotes\n',
            'AGENTS.md': 'Be brief.\n',
            'node_modules/pkg/AGENTS.md': '- vendored\n',
        }
        for name, text in files.items():
            write_file(tmp_path.joinpath(name), text)
        return extract_items(tmp_path)

    def test_vendored_files_are_skipped(self, items: Sequence[Item]) -> None:
        assert {item.file for item in items} == {
            '.claude/rules/python.md',
            'AGENTS.md',
            'CLAUDE.md',
        }

    def test_items_number_on_across_files(self, items: Sequence[Item]) -> None:
        assert {item.identifier for item in items} == {'I1', 'I2', 'I3'}

    def test_a_rule_file_keeps_its_scope(self, items: Sequence[Item]) -> None:
        by_file = {item.file: item for item in items}
        scoped = by_file['.claude/rules/python.md']
        assert scoped.apply_to == 'src/**'
        assert scoped.line == 4

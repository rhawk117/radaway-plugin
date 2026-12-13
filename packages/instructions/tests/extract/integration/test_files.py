"""Every instruction file in a repository is found, vendored copies are not, items number on."""

from typing import TYPE_CHECKING

import pytest
from radaway_instructions.extract import extract_items

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_instructions.extract import Item

FILES = {
    'CLAUDE.md': '- run uv\n',
    '.claude/rules/python.md': '---\npaths: src/**\n---\n- single quotes\n',
    'AGENTS.md': 'Be brief.\n',
    'node_modules/pkg/AGENTS.md': '- vendored\n',
}


class TestExtractItems:
    @pytest.fixture
    def items(self, tmp_path: Path) -> Sequence[Item]:
        for name, text in FILES.items():
            path = tmp_path.joinpath(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
        return extract_items(tmp_path)

    def test_vendored_files_are_skipped(self, items: list[Item]) -> None:
        assert {item.file for item in items} == {
            '.claude/rules/python.md',
            'AGENTS.md',
            'CLAUDE.md',
        }

    def test_items_number_on_across_files(self, items: list[Item]) -> None:
        assert {item.identifier for item in items} == {'I1', 'I2', 'I3'}

    def test_a_rule_file_keeps_its_scope(self, items: list[Item]) -> None:
        scoped = next(item for item in items if item.file == '.claude/rules/python.md')
        assert scoped.apply_to == 'src/**'
        assert scoped.line == 4

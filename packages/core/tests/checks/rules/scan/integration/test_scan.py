"""The scanner refuses a pack ast-grep cannot load, and says when ast-grep is missing."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.pack.store import RulePack
from radaway_core.checks.rules.errors import AstGrepMissingError, RuleConfigError
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.settings import Configuration

if TYPE_CHECKING:
    from pathlib import Path

BROKEN_RULE = 'id: broken\nlanguage: Python\nseverity: warning\nmessage: m\nrule:\n  kind: true\n'


class TestRuleScanner:
    @pytest.fixture
    def broken_pack(self, tmp_path: Path) -> RulePack:
        rules = tmp_path.joinpath('rules')
        rules.mkdir()
        rules.joinpath('broken.yml').write_text(BROKEN_RULE, encoding='utf-8')
        tmp_path.joinpath('sgconfig.yml').write_text('ruleDirs: [rules]\n', encoding='utf-8')
        return RulePack(root=tmp_path)

    @pytest.fixture
    def broken_scanner(self, broken_pack: RulePack, tmp_path: Path) -> RuleScanner:
        configuration = Configuration(root=tmp_path.resolve())
        return RuleScanner(pack=broken_pack, configuration=configuration)

    def test_a_pack_ast_grep_cannot_load_is_refused(
        self, broken_scanner: RuleScanner, tmp_path: Path
    ) -> None:
        with pytest.raises(RuleConfigError):
            broken_scanner.scan((tmp_path,))

    def test_a_missing_ast_grep_is_named(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv('PATH', str(tmp_path))
        with pytest.raises(AstGrepMissingError, match='ships with radaway-core'):
            RuleScanner()

"""A configured scanner adds the user's rule folders, turns rules off and drops excluded paths."""

import json
from typing import TYPE_CHECKING

import pytest
from radaway_astgrep import RuleScanner
from radaway_astgrep.errors import RuleFileError
from radaway_core.settings import load_configuration
from radaway_core.taxonomy import Principle

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_astgrep import RuleHit

USER_RULE = """id: no-print-calls
language: Python
severity: error
message: print in library code.
metadata:
  principle: testability
rule:
  pattern: print($$$)
"""


class TestConfiguredScanner:
    @pytest.fixture
    def repository(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        claude_home = tmp_path.joinpath('claude-home')
        monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(claude_home))
        root = tmp_path.joinpath('shop')
        root.joinpath('.git').mkdir(parents=True)
        root.joinpath('pkg', 'generated').mkdir(parents=True)
        root.joinpath('pkg', 'report.py').write_text("print('x')\n", encoding='utf-8')
        root.joinpath('pkg', 'generated', 'table.py').write_text("print('y')\n", encoding='utf-8')
        folder = root.joinpath('.claude', 'radaway')
        folder.joinpath('rules').mkdir(parents=True)
        folder.joinpath('rules', 'printing.yml').write_text(USER_RULE, encoding='utf-8')
        settings = {'exclude': ['pkg/generated/**'], 'disable': ['name-too-short']}
        folder.joinpath('config.json').write_text(json.dumps(settings), encoding='utf-8')
        return root

    @pytest.fixture
    def scanner(self, repository: Path) -> RuleScanner:
        return RuleScanner(configuration=load_configuration(repository))

    @pytest.fixture
    def hits(self, scanner: RuleScanner, repository: Path) -> Sequence[RuleHit]:
        return scanner.scan((repository.joinpath('pkg'),))

    def test_only_the_users_rule_reports_a_hit(self, hits: Sequence[RuleHit]) -> None:
        assert {hit.rule_id for hit in hits} == {'no-print-calls'}

    def test_excluded_paths_are_dropped(self, hits: Sequence[RuleHit]) -> None:
        assert {hit.path.name for hit in hits} == {'report.py'}

    def test_the_users_rule_names_its_principle(self, scanner: RuleScanner) -> None:
        principles = scanner.load_principles()
        packaged = scanner.pack.load_principles()
        assert principles['no-print-calls'] is Principle.TESTABILITY
        assert set(principles).difference(packaged) == {'no-print-calls'}

    def test_a_rule_without_a_principle_is_refused(
        self, scanner: RuleScanner, repository: Path
    ) -> None:
        rule = repository.joinpath('.claude', 'radaway', 'rules', 'printing.yml')
        rule.write_text(USER_RULE.replace('metadata:\n  principle: testability\n', ''), 'utf-8')
        with pytest.raises(RuleFileError, match=r'printing\.yml is not a radaway rule'):
            scanner.load_principles()

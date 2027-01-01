"""A configured scanner adds rule folders and verbs, turns rules off and drops excluded paths."""

import json
import operator
from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.pack.errors import RuleFileError, RuleLanguageError
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.checks.taxonomy import Principle
from radaway_core.settings import load_configuration
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from radaway_core.checks.rules.domain import RuleHit

    type HitsByRule = Mapping[str, Sequence[RuleHit]]

RULE_KEY = operator.attrgetter('rule_id')
CLAIMS = """def adjudicate_claim(claim):
    return claim


def claim_total(claim):
    return claim
"""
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
        root.joinpath('pkg', 'claims.py').write_text(CLAIMS, encoding='utf-8')
        root.joinpath('pkg', 'generated', 'table.py').write_text("print('y')\n", encoding='utf-8')
        folder = root.joinpath('.claude', 'radaway')
        folder.joinpath('rules').mkdir(parents=True)
        folder.joinpath('rules', 'printing.yml').write_text(USER_RULE, encoding='utf-8')
        settings = {
            'exclude': ['pkg/generated/**'],
            'disable': ['name-too-short'],
            'verbs': ['adjudicate'],
        }
        folder.joinpath('config.json').write_text(json.dumps(settings), encoding='utf-8')
        return root

    @pytest.fixture
    def scanner(self, repository: Path) -> RuleScanner:
        return RuleScanner(configuration=load_configuration(repository))

    @pytest.fixture
    def hits(self, scanner: RuleScanner, repository: Path) -> Sequence[RuleHit]:
        return scanner.scan((repository.joinpath('pkg'),))

    @pytest.fixture
    def by_rule(self, hits: Sequence[RuleHit]) -> HitsByRule:
        return group_by(hits, RULE_KEY)

    def test_the_users_rule_reports_a_hit(self, by_rule: HitsByRule) -> None:
        printing = by_rule['no-print-calls']
        assert {hit.path.name for hit in printing} == {'report.py'}

    def test_excluded_paths_are_dropped(self, hits: Sequence[RuleHit]) -> None:
        assert 'table.py' not in {hit.path.name for hit in hits}

    def test_a_configured_verb_starts_a_function_name(self, by_rule: HitsByRule) -> None:
        verbless = by_rule['name-missing-verb']
        assert {hit.text for hit in verbless} == {'claim_total'}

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

    def test_a_rule_for_another_language_is_refused(
        self, scanner: RuleScanner, repository: Path
    ) -> None:
        rule = repository.joinpath('.claude', 'radaway', 'rules', 'printing.yml')
        rule.write_text(USER_RULE.replace('Python', 'TypeScript'), encoding='utf-8')
        with pytest.raises(RuleLanguageError, match='no-print-calls is written for TypeScript'):
            scanner.scan((repository,))

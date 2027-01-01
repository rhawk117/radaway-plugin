"""The rule pack loads, every rule fires on a smell fixture, and the clean fixtures stay clean."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.pack.store import RulePack
from radaway_core.checks.rules.scan import RuleScanner

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.rules.domain import RuleHit

    from tests.plugin.pack.paths import PackPaths

SEVERITIES = frozenset(('error', 'warning', 'info', 'hint'))


class TestRulePack:
    @pytest.fixture
    def scanner(self) -> RuleScanner:
        return RuleScanner()

    @pytest.fixture
    def pack(self, pack_paths: PackPaths) -> RulePack:
        return RulePack(root=pack_paths.pack)

    @pytest.fixture
    def smell_hits(self, scanner: RuleScanner, pack_paths: PackPaths) -> Sequence[RuleHit]:
        targets = map(pack_paths.locate_fixture, ('smells', 'relational'))
        return scanner.scan(tuple(targets))

    def test_every_rule_has_a_known_severity(self, pack: RulePack) -> None:
        assert {rule.severity for rule in pack.load_rules()} <= SEVERITIES

    def test_every_rule_explains_its_rot(self, pack: RulePack) -> None:
        unexplained = {rule.rule_id for rule in pack.load_rules() if not rule.note}
        assert not unexplained

    def test_rule_ids_are_unique(self, pack: RulePack) -> None:
        identifiers = [rule.rule_id for rule in pack.load_rules()]
        assert len(identifiers) == len(set(identifiers))

    def test_the_rules_loaded_are_the_rules_that_fire_on_the_smell_fixtures(
        self, pack: RulePack, smell_hits: Sequence[RuleHit]
    ) -> None:
        declared = {rule.rule_id for rule in pack.load_rules()}
        fired = {hit.rule_id for hit in smell_hits}
        assert declared == fired

    def test_clean_fixtures_stay_clean(self, scanner: RuleScanner, pack_paths: PackPaths) -> None:
        hits = scanner.scan((pack_paths.locate_fixture('clean'),))
        assert not {f'{hit.rule_id} {hit.file}:{hit.line}' for hit in hits}

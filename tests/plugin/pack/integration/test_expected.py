"""The fixtures still produce the rule hits, detector counts and fallout recorded beside them."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_astgrep import RuleScanner
from radaway_fallout.weighing import FalloutReport
from radaway_packcheck.fixtures import DETECTORS_FILE, FALLOUT_FILE, RULES_FILE, FixtureSet
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from tests.plugin.pack.paths import PackPaths

STALE = 'out of date: rerun bin/radaway-packcheck expect harness/testkit/fixtures/pack if intended'


class TestExpectedOutputs:
    @pytest.fixture
    def fixture_set(self, pack_paths: PackPaths) -> FixtureSet:
        return FixtureSet(root=pack_paths.fixtures, scanner=RuleScanner())

    def read_recorded(self, fixture_set: FixtureSet, name: str) -> str:
        return fixture_set.root.joinpath(name).read_text(encoding='utf-8')

    def test_rule_hits_are_current(self, fixture_set: FixtureSet) -> None:
        recorded = self.read_recorded(fixture_set, RULES_FILE)
        assert fixture_set.render_rule_labels() == recorded, STALE

    def test_detector_counts_are_current(self, fixture_set: FixtureSet) -> None:
        recorded = self.read_recorded(fixture_set, DETECTORS_FILE)
        assert fixture_set.render_detector_counts() == recorded, STALE

    def test_fallout_is_current(self, fixture_set: FixtureSet) -> None:
        recorded = self.read_recorded(fixture_set, FALLOUT_FILE)
        assert fixture_set.render_fallout() == recorded, STALE

    def test_fallout_matches_the_hand_weighed_ledger(self, fixture_set: FixtureSet) -> None:
        recorded = self.read_recorded(fixture_set, FALLOUT_FILE)
        report = msgspec.json.decode(recorded, type=FalloutReport)
        weighed = {weight.function: weight.weight for weight in report.weights}
        assert weighed == HAND_WEIGHED

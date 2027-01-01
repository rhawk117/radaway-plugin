"""The fixtures still produce the rule hits, detector counts and fallout recorded beside them."""

import filecmp
import shutil
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.measures.fallout import FalloutReport
from radaway_testkit.expected import (
    DETECTORS_FILE,
    FALLOUT_FILE,
    RULES_FILE,
    create_fixture_set,
)
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.expected import (
        FixtureSet,
    )

    from tests.plugin.pack.paths import PackPaths

STALE = 'out of date: run make pack.expected if the change is intended'


class TestExpectedOutputs:
    @pytest.fixture
    def fixture_set(self, pack_paths: PackPaths) -> FixtureSet:
        return create_fixture_set(pack_paths.fixtures)

    @pytest.fixture
    def copied_set(self, pack_paths: PackPaths, tmp_path: Path) -> FixtureSet:
        copy = tmp_path.joinpath('pack')
        shutil.copytree(pack_paths.fixtures, copy)
        return create_fixture_set(copy)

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

    def test_rewriting_the_outputs_changes_nothing(
        self, copied_set: FixtureSet, pack_paths: PackPaths
    ) -> None:
        names = {path.name for path in copied_set.write_expected()}
        _, mismatched, unreadable = filecmp.cmpfiles(
            copied_set.root, pack_paths.fixtures, names, shallow=False
        )
        assert names == {RULES_FILE, DETECTORS_FILE, FALLOUT_FILE}
        assert not mismatched
        assert not unreadable

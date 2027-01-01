"""One set of rules and detectors: what the settings leave on, and what a run picks."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.errors import UnknownCheckError
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.checks.selection import open_checks
from radaway_core.settings import Configuration, Settings

if TYPE_CHECKING:
    from radaway_core.checks.selection import CheckSet

RULE = 'type-tuple-return'
DETECTOR = 'data-clumps'


class TestCheckSet:
    disabled = Settings(disable=(RULE, DETECTOR, 'never-heard-of'))

    @pytest.fixture
    def checks(self) -> CheckSet:
        return open_checks(RuleScanner())

    @pytest.fixture
    def narrowed(self) -> CheckSet:
        configuration = Configuration(settings=self.disabled)
        return open_checks(RuleScanner(configuration=configuration))

    def test_rules_stand_beside_detectors(self, checks: CheckSet) -> None:
        assert {RULE, DETECTOR}.issubset(checks.names)

    def test_a_disabled_check_is_gone(self, checks: CheckSet, narrowed: CheckSet) -> None:
        assert set(checks.names).difference(narrowed.names) == {RULE, DETECTOR}

    def test_a_disabled_detector_does_not_run(self, narrowed: CheckSet) -> None:
        assert DETECTOR not in narrowed.suite.detector_names

    def test_picking_keeps_only_the_named_checks(self, checks: CheckSet) -> None:
        picked = checks.pick_checks((RULE, DETECTOR))
        [detector] = picked.suite.detector_names
        assert set(picked.names) == {RULE, DETECTOR}
        assert detector == DETECTOR

    def test_picking_nothing_keeps_everything(self, checks: CheckSet) -> None:
        assert set(checks.pick_checks(()).names) == set(checks.names)

    def test_an_unknown_name_is_refused(self, checks: CheckSet) -> None:
        with pytest.raises(UnknownCheckError, match='no-such-check'):
            checks.pick_checks((RULE, 'no-such-check'))

    def test_every_check_has_a_note(self, checks: CheckSet) -> None:
        notes = checks.load_notes(checks.names)
        assert not {name for name, note in notes.items() if not note}

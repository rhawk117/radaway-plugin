"""Hidden coupling formulas are checked against a small example worked out by hand."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_study.hidden_coupling.formulas import (
    create_import_map,
    list_hidden_partners,
    measure_coupling,
)
from radaway_study.hidden_coupling.past import Past
from radaway_study.links import Link

if TYPE_CHECKING:
    from collections.abc import Mapping

    from radaway_study.hidden_coupling.formulas import Coupling, ImportMap

FOCUS = 'a.py'
OWN_COMMITS = 20
TOGETHER = 3
STRENGTH = 17 / 20
SHARE = 4 / 6
HIDDEN = 4
VISIBLE = 2
UNREACHABLE = 2
PATHS = MappingProxyType({
    'pkg.a': 'a.py',
    'pkg.b': 'b.py',
    'pkg.c': 'c.py',
    'pkg.d': 'd.py',
    'pkg.e': 'e.py',
    'pkg.f': 'f.py',
    'pkg.g': 'g.py',
    'pkg.h': 'h.py',
})
SHARED_WITH_FOCUS = MappingProxyType({
    'b.py': 4,
    'c.py': TOGETHER,
    'd.py': TOGETHER,
    'e.py': 5,
    'f.py': TOGETHER,
    'h.py': 6,
})
LINKS = (
    Link(importer='pkg.a', imported='pkg.b'),
    Link(importer='pkg.c', imported='pkg.a'),
    Link(importer='pkg.c', imported='pkg.d'),
    Link(importer='pkg.b', imported='pkg.e'),
    Link(importer='pkg.f', imported='pkg.g'),
    Link(importer='pkg.g', imported='pkg.a'),
)
NOISE = (
    Link(importer='pkg.a', imported='pkg.a'),
    Link(importer='pkg.a', imported='pkg.outside'),
    Link(importer='pkg.outside', imported='pkg.h'),
)


def make_past(shared: Mapping[str, int]) -> Past:
    both_ways = {partner: {FOCUS: together} for partner, together in shared.items()}
    commits = dict.fromkeys(PATHS.values(), OWN_COMMITS)
    return Past(commits=commits, shared={FOCUS: dict(shared), **both_ways})


@dataclass(slots=True, kw_only=True, frozen=True)
class Scenario:
    past: Past
    imports: ImportMap

    def measure(self, path: str) -> Coupling:
        measured = measure_coupling(self.past, self.imports)
        return measured[path]


class TestWorkedExample:
    links = LINKS + NOISE

    @pytest.fixture
    def worked_scenario(self) -> Scenario:
        return Scenario(
            past=make_past(SHARED_WITH_FOCUS),
            imports=create_import_map(self.links, PATHS),
        )

    def test_hidden_partners_skip_every_direct_import(self, worked_scenario: Scenario) -> None:
        hidden = list_hidden_partners(worked_scenario.past, worked_scenario.imports, FOCUS)

        assert hidden == {'d.py': TOGETHER, 'e.py': 5, 'f.py': TOGETHER, 'h.py': 6}

    def test_hidden_partner_count(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).hidden_partners == HIDDEN

    def test_visible_partner_count(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).visible_partners == VISIBLE

    def test_hidden_strength_is_shared_commits_over_own(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).hidden_strength == pytest.approx(STRENGTH)

    def test_hidden_share_is_hidden_over_all_partners(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).hidden_share == pytest.approx(SHARE)

    def test_only_chains_in_either_direction_are_reachable(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).unreachable_partners == UNREACHABLE

    def test_past_commits_are_carried(self, worked_scenario: Scenario) -> None:
        assert worked_scenario.measure(FOCUS).past_commits == OWN_COMMITS

    def test_a_file_importing_its_partner_sees_that_partner_as_visible(
        self, worked_scenario: Scenario
    ) -> None:
        assert worked_scenario.measure('c.py').visible_partners == 1


class TestNoPartners:
    def test_a_file_without_partners_scores_zero(self) -> None:
        scenario = Scenario(
            past=Past(commits={FOCUS: OWN_COMMITS}),
            imports=create_import_map(LINKS, PATHS),
        )

        measured = scenario.measure(FOCUS)

        assert measured.hidden_partners == 0
        assert measured.visible_partners == 0
        assert measured.hidden_strength == 0
        assert measured.hidden_share == 0
        assert measured.unreachable_partners == 0

    def test_a_file_without_past_commits_has_zero_strength(self) -> None:
        past = Past(commits={FOCUS: 0}, shared={FOCUS: {'b.py': TOGETHER}})
        scenario = Scenario(past=past, imports=create_import_map((), PATHS))

        assert scenario.measure(FOCUS).hidden_strength == 0

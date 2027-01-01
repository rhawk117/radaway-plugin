"""The packaged rule pack is found, and its rules, weights and notes load."""

import itertools
from typing import TYPE_CHECKING

import pytest
from radaway_astgrep import open_rule_pack
from radaway_astgrep.store import read_rule_folder
from radaway_core.taxonomy import Principle

if TYPE_CHECKING:
    from radaway_astgrep import RulePack
    from radaway_astgrep.domain import RuleDocument

KNOWN_PRINCIPLES = frozenset(Principle)


def read_family(rule: RuleDocument) -> str:
    family, _, _ = rule.rule_id.partition('-')
    return family


class TestPackagedPack:
    @pytest.fixture
    def pack(self) -> RulePack:
        return open_rule_pack()

    def test_the_config_ships_with_the_package(self, pack: RulePack) -> None:
        assert pack.config.is_file()

    def test_rules_load_from_every_rule_file(self, pack: RulePack) -> None:
        rules = pack.load_rules()
        assert set(map(read_family, rules)) == {'flow', 'idiom', 'name', 'stdlib', 'test', 'type'}

    def test_notes_cover_rules(self, pack: RulePack) -> None:
        assert 'flow-failure-as-none' in pack.load_notes()

    def test_notes_cover_detectors(self, pack: RulePack) -> None:
        assert 'tramp-parameters' in pack.load_notes()

    def test_the_grades_are_the_six_stages_of_radiation_sickness(self, pack: RulePack) -> None:
        grades = pack.load_weights().grade
        assert {grade.name: grade.ceiling for grade in grades} == {
            'subclinical': 1.0,
            'mild': 2.0,
            'moderate': 4.0,
            'severe': 6.0,
            'very severe': 8.0,
            'lethal': float('inf'),
        }

    def test_the_grades_rise_from_mildest_to_lethal(self, pack: RulePack) -> None:
        ceilings = (grade.ceiling for grade in pack.load_weights().grade)
        falling = {
            (lower, upper) for lower, upper in itertools.pairwise(ceilings) if lower >= upper
        }
        assert not falling

    def test_every_rule_names_the_principle_it_breaks(self, pack: RulePack) -> None:
        principles = pack.load_principles()
        rule_ids = {rule.rule_id for rule in pack.load_rules()}
        unknown = {value for value in principles.values() if value not in KNOWN_PRINCIPLES}
        assert set(principles) == rule_ids
        assert not unknown

    def test_each_language_folder_holds_only_its_language(self, pack: RulePack) -> None:
        folders = (path for path in pack.rules_directory.iterdir() if path.is_dir())
        languages = {
            folder.name: {rule.language.lower() for rule in read_rule_folder(folder)}
            for folder in folders
        }
        assert languages == {'python': {'python'}}

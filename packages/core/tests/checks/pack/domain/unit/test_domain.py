"""Weights price each source and grade a dose; a hit decodes from ast-grep's JSON."""

import math

import msgspec
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.checks.pack.domain import Grade, Scale, Weights
from radaway_core.checks.rules.domain import RuleHit

WEIGHTS = Weights(
    scale=Scale(lines=1000, gray=20),
    severity={'error': 5, 'warning': 3},
    detector={'default': 3, 'import-cycle': 5},
    grade=(
        Grade(name='subclinical', ceiling=1.0, verdict='fine'),
        Grade(name='mild', ceiling=2.0, verdict='tired'),
        Grade(name='lethal', ceiling=math.inf, verdict='gone'),
    ),
)
DOSES = st.floats(min_value=0, allow_nan=False, allow_infinity=False)
CEILING = 1.0


class TestWeights:
    @given(dose=DOSES)
    @example(dose=CEILING)
    def test_a_dose_fits_the_grade_it_is_placed_in(self, dose: float) -> None:
        assert dose <= WEIGHTS.place_dose(dose).ceiling

    @given(dose=DOSES)
    @example(dose=CEILING)
    def test_no_lower_grade_would_have_held_the_dose(self, dose: float) -> None:
        placed = WEIGHTS.place_dose(dose)
        lower = (grade for grade in WEIGHTS.grade if grade.ceiling < placed.ceiling)
        assert not {grade.name for grade in lower if dose <= grade.ceiling}

    def test_the_dose_is_weight_per_thousand_lines_in_grays(self) -> None:
        assert WEIGHTS.measure_dose(60, 1000) == 3.0

    def test_an_empty_package_counts_as_one_line(self) -> None:
        assert WEIGHTS.measure_dose(5, 0) == 250.0

    def test_an_unlisted_detector_costs_the_default(self) -> None:
        assert WEIGHTS.weigh_detector('nobody') == 3

    def test_a_listed_detector_costs_its_own_weight(self) -> None:
        assert WEIGHTS.weigh_detector('import-cycle') == 5

    def test_an_unlisted_severity_costs_nothing(self) -> None:
        assert WEIGHTS.weigh_rule('hint') == 0


class TestRuleHit:
    encoded = (
        b'{"ruleId": "flow-x", "severity": "warning", "file": "pkg/a.py",'
        b' "range": {"start": {"line": 4, "column": 0}}, "message": "m", "extra": 1}'
    )

    @pytest.fixture
    def hit(self) -> RuleHit:
        return msgspec.json.decode(self.encoded, type=RuleHit)

    def test_the_rule_id_comes_from_rule_id_in_camel_case(self, hit: RuleHit) -> None:
        assert hit.rule_id == 'flow-x'

    def test_the_line_is_one_based(self, hit: RuleHit) -> None:
        assert hit.line == 5

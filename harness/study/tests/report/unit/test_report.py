"""A made-up study with its own formulas, controls and beside packages gets its own wording."""

import itertools
from dataclasses import dataclass, replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import mdformat
import pytest
from radaway_radengine.corpus.domain import Corpus
from radaway_study.decision import DecisionOptions
from radaway_study.files import PackageFacts
from radaway_study.packages import StudyPackage
from radaway_study.report import (
    render_correlations,
    render_extras,
    render_headline,
    render_packages,
    render_study,
    render_support,
    render_verdicts,
)
from radaway_study.results import (
    Measure,
    Observation,
    RunSamples,
    Sample,
    StudyDesign,
    compute_study,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.results import StudyResults

DECIDING = 5
ALPHA = Measure(label='alpha', column='alpha')
BETA = Measure(label='beta', column='beta')
SIZE = Measure(label='size', column='size')
WEIGHT = Measure(label='weight', column='weight')
SPAN = Measure(label='span', column='span')
PACK = Measure(label='pack', column='pack')
PACK_VALUES = dict(enumerate((3, 1, 4, 1, 5, 9, 2, 6), start=1))
INDEXES = tuple(PACK_VALUES)
SIZE_VALUE = 10
WEIGHT_VALUE = 20
SPAN_VALUE = 30
CHURN_STEP = 10
MEASURED = 'a' * 40
COUNTED = 'b' * 40
DESIGN = StudyDesign(
    title='Second study',
    condition='3 or more past commits',
    formulas=(ALPHA, BETA),
    controls=(SIZE, WEIGHT, SPAN),
    pack=PACK,
    options=DecisionOptions(min_packages=3, min_fixed_files=1),
)
SINGLE = replace(DESIGN, controls=(SIZE,))
BESIDE_MARK = '### Beside packages'
SECTION_MARKS = (
    '# Second study',
    '## Verdicts',
    '## Formulas by package',
    '## Correlations',
    '## Packages',
    '## Extra runs',
)


def build_observation(index: int) -> Observation:
    values = {
        ALPHA.column: index,
        BETA.column: -index,
        SIZE.column: SIZE_VALUE,
        WEIGHT.column: WEIGHT_VALUE,
        SPAN.column: SPAN_VALUE,
        PACK.column: PACK_VALUES[index],
    }
    return Observation(values=values, fixes=index, churn=CHURN_STEP * index)


def build_package(name: str) -> StudyPackage:
    return StudyPackage(
        name=name, folder=PurePosixPath(f'src/{name}'), measured=MEASURED, counted_until=COUNTED
    )


def build_sample(package: StudyPackage, design: StudyDesign) -> Sample:
    observations = tuple(map(build_observation, INDEXES))
    return Sample(package=package, observations=observations, design=design)


def build_facts(package: StudyPackage) -> PackageFacts:
    return PackageFacts(package=package, corpus=Corpus())


@dataclass(frozen=True, slots=True, kw_only=True)
class Scenario:
    design: StudyDesign
    facts: Sequence[PackageFacts] = ()
    results: StudyResults


def build_scenario(design: StudyDesign, *, beside: int) -> Scenario:
    names = map('deciding{}'.format, range(DECIDING))
    sides = map('beside{}'.format, range(beside))
    packages = tuple(map(build_package, names))
    side_packages = tuple(map(build_package, sides))
    deciding = tuple(build_sample(package, design) for package in packages)
    beside_samples = tuple(build_sample(package, design) for package in side_packages)
    main = RunSamples(label='main', deciding=deciding, beside=beside_samples)
    extra = RunSamples(label='extra', deciding=deciding)
    everyone = itertools.chain(packages, side_packages)
    facts = tuple(map(build_facts, everyone))
    return Scenario(design=design, facts=facts, results=compute_study(main, (extra,), design))


@pytest.fixture(scope='module')
def with_beside() -> Scenario:
    return build_scenario(DESIGN, beside=2)


@pytest.fixture(scope='module')
def without_beside() -> Scenario:
    return build_scenario(DESIGN, beside=0)


@pytest.fixture(scope='module')
def single_control() -> Scenario:
    return build_scenario(SINGLE, beside=0)


class TestHeadline:
    def test_the_title_comes_from_the_design(self, with_beside: Scenario) -> None:
        text = render_headline(with_beside.design, with_beside.results.main.formulas)

        assert text.startswith('# Second study\n\nHeadline: alpha ')

    def test_the_headline_counts_the_deciding_packages_only(self, with_beside: Scenario) -> None:
        text = render_headline(with_beside.design, with_beside.results.main.formulas)

        assert text.endswith(f'of {DECIDING} packages.')


class TestTables:
    def test_every_formula_of_the_design_gets_a_verdict_row(self, with_beside: Scenario) -> None:
        text = render_verdicts(with_beside.design.formulas, with_beside.results.main.formulas)

        assert '| alpha | ' in text
        assert '| beta | ' in text

    def test_the_support_note_names_the_three_controls(self, with_beside: Scenario) -> None:
        text = render_support(with_beside.design, with_beside.results.main)

        assert 'Every score here is adjusted for size, weight and span.' in text

    def test_the_correlation_note_names_the_three_controls(self, with_beside: Scenario) -> None:
        text = render_correlations(with_beside.design.controls, with_beside.results.main)

        assert (
            'Size, weight and span have no adjusted score because they are what is removed.' in text
        )

    def test_a_single_control_is_worded_in_the_singular(self, single_control: Scenario) -> None:
        text = render_correlations(single_control.design.controls, single_control.results.main)

        assert 'Size has no adjusted score because it is what is removed.' in text

    def test_the_extras_say_which_controls_adjust_them(self, with_beside: Scenario) -> None:
        text = render_extras(with_beside.design, with_beside.results.extras)

        assert 'adjusted for size, weight and span.' in text

    def test_the_extras_name_the_formulas_of_the_design(self, with_beside: Scenario) -> None:
        text = render_extras(with_beside.design, with_beside.results.extras)

        assert 'The rule would say: alpha ' in text
        assert ', beta ' in text


class TestPackages:
    def render(self, scenario: Scenario) -> str:
        by_name = {fact.package.name: fact for fact in scenario.facts}
        return render_packages(scenario.design, by_name, scenario.results.main)

    def test_the_headings_take_the_condition_of_the_design(self, with_beside: Scenario) -> None:
        text = self.render(with_beside)

        assert '| Files with 3 or more past commits | ' in text
        assert '| Files with 3 or more past commits and a later fix | ' in text

    def test_the_note_takes_the_condition_of_the_design(self, with_beside: Scenario) -> None:
        text = self.render(with_beside)

        assert 'Distinct values count the files with 3 or more past commits.' in text

    def test_every_formula_gets_a_distinct_column(self, with_beside: Scenario) -> None:
        text = self.render(with_beside)

        assert '| Distinct alpha | Distinct beta | ' in text

    def test_beside_packages_get_their_own_heading(self, with_beside: Scenario) -> None:
        text = self.render(with_beside)
        before, _, beside = text.partition(BESIDE_MARK)

        assert 'These packages do not decide.' in beside
        assert 'beside0' in beside
        assert 'beside0' not in before

    def test_a_study_without_beside_packages_has_no_such_section(
        self, without_beside: Scenario
    ) -> None:
        assert BESIDE_MARK not in self.render(without_beside)

    def test_the_order_of_the_facts_does_not_change_the_section(
        self, with_beside: Scenario
    ) -> None:
        design = with_beside.design
        reversed_facts = tuple(reversed(with_beside.facts))
        shuffled = render_study(design, reversed_facts, with_beside.results)

        assert shuffled == render_study(design, with_beside.facts, with_beside.results)


class TestStudy:
    def test_the_six_sections_come_in_order(self, with_beside: Scenario) -> None:
        text = render_study(with_beside.design, with_beside.facts, with_beside.results)
        found = '\n'.join(line for line in text.splitlines() if line in SECTION_MARKS)

        assert found == '\n'.join(SECTION_MARKS)


class TestCorrelations:
    def test_beside_packages_get_their_own_heading(self, with_beside: Scenario) -> None:
        text = render_correlations(with_beside.design.controls, with_beside.results.main)
        before, _, beside = text.partition(BESIDE_MARK)

        assert 'These packages do not decide.' in beside
        assert 'beside1' in beside
        assert 'beside1' not in before

    def test_a_study_without_beside_packages_has_no_such_section(
        self, without_beside: Scenario
    ) -> None:
        text = render_correlations(without_beside.design.controls, without_beside.results.main)

        assert BESIDE_MARK not in text


class TestStability:
    def test_mdformat_leaves_the_tables_unchanged(
        self, with_beside: Scenario, mdformat_options: dict[str, object]
    ) -> None:
        main = with_beside.results.main
        by_name = {fact.package.name: fact for fact in with_beside.facts}
        correlations = render_correlations(with_beside.design.controls, main)
        packages = render_packages(with_beside.design, by_name, main)
        text = f'{correlations}\n\n{packages}\n'

        assert mdformat.text(text, options=mdformat_options) == text

"""The scores and the verdicts a study design computes from observations."""

from dataclasses import replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_study.decision import DecisionOptions
from radaway_study.errors import RepeatedMeasureLabelError
from radaway_study.packages import StudyPackage
from radaway_study.results import (
    Measure,
    Observation,
    RunSamples,
    Sample,
    StudyDesign,
    compute_run,
    compute_study,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.results import RunResult

PACKAGE = StudyPackage(
    name='Demo', folder=PurePosixPath('src/demo'), measured='a' * 40, counted_until='b' * 40
)
BESIDE_PACKAGE = StudyPackage(
    name='Beside', folder=PurePosixPath('src/beside'), measured='a' * 40, counted_until='b' * 40
)
PACK_WEIGHTS = (3, 1, 4, 1, 5, 9, 2, 6)
CHURN_STEP = 10
SIZE_VALUE = 10
ALL_FILES = len(PACK_WEIGHTS)
FEW_FILES = 3
PACKAGE_COUNT = 4
SCORE = Measure(label='score')
REVERSED = Measure(label='reversed')
SIZE = Measure(label='size')
PACK = Measure(label='pack')
TIMES = Measure(label='times')
DESIGN = StudyDesign(
    title='Demo study',
    condition='3 or more past commits',
    formulas=(SCORE, REVERSED),
    controls=(SIZE,),
    pack=PACK,
    beside=(TIMES,),
    options=DecisionOptions(min_packages=3, min_fixed_files=1),
)


def build_observation(index: int) -> Observation:
    values = {
        SCORE: index,
        REVERSED: -index,
        SIZE: SIZE_VALUE,
        PACK: PACK_WEIGHTS[index - 1],
        TIMES: index,
    }
    return Observation(values=values, fixes=index, churn=CHURN_STEP * index)


def build_sample(package: StudyPackage, files: int) -> Sample:
    indexes = range(1, files + 1)
    observations = tuple(map(build_observation, indexes))
    return Sample(package=package, observations=observations)


BESIDE_SAMPLE = build_sample(BESIDE_PACKAGE, ALL_FILES)


def build_run(files: int, packages: int) -> RunResult:
    deciding = tuple(build_sample(PACKAGE, files) for _ in range(packages))
    return compute_run(RunSamples(label='main', deciding=deciding), DESIGN)


class TestDesign:
    def test_the_headline_is_the_first_formula(self) -> None:
        assert DESIGN.headline == SCORE

    def test_the_measures_list_formulas_controls_pack_then_beside(self) -> None:
        first, second, control, pack, beside = DESIGN.measures

        assert first == SCORE
        assert second == REVERSED
        assert control == SIZE
        assert pack == PACK
        assert beside == TIMES


class TestScores:
    def test_a_formula_that_ranks_like_the_fixes_scores_one(self) -> None:
        [package, *_] = build_run(ALL_FILES, PACKAGE_COUNT).packages
        scores = package.scores[SCORE]

        assert scores.fixes_plain == pytest.approx(1.0)
        assert scores.fixes_adjusted == pytest.approx(1.0)

    def test_a_control_has_no_adjusted_score(self) -> None:
        [package, *_] = build_run(ALL_FILES, PACKAGE_COUNT).packages

        assert package.scores[SIZE].fixes_adjusted is None

    def test_a_package_with_few_files_has_no_score(self) -> None:
        [package, *_] = build_run(FEW_FILES, PACKAGE_COUNT).packages

        assert package.scores[SCORE].fixes_plain is None


class TestVerdicts:
    def test_a_formula_that_beats_the_pack_in_every_package_passes(self) -> None:
        result = build_run(ALL_FILES, PACKAGE_COUNT)

        assert result.formulas[SCORE].verdict == 'passes'

    def test_a_formula_that_ranks_against_the_fixes_does_not_pass(self) -> None:
        result = build_run(ALL_FILES, PACKAGE_COUNT)

        assert result.formulas[REVERSED].verdict == 'fails'

    def test_packages_with_few_files_leave_the_verdict_open(self) -> None:
        result = build_run(FEW_FILES, PACKAGE_COUNT)

        assert result.formulas[SCORE].verdict == 'cannot be told'

    def test_every_formula_has_a_verdict(self) -> None:
        result = build_run(ALL_FILES, PACKAGE_COUNT)

        assert set(result.formulas) == {SCORE, REVERSED}


class TestBesidePackages:
    def build_with_beside(self, beside: Sequence[Sample]) -> RunResult:
        samples = (build_sample(PACKAGE, ALL_FILES) for _ in range(PACKAGE_COUNT))
        deciding = tuple(samples)
        run = RunSamples(label='main', deciding=deciding, beside=beside)
        return compute_run(run, DESIGN)

    def test_a_beside_package_gets_every_score(self) -> None:
        result = self.build_with_beside((BESIDE_SAMPLE,))
        [package] = result.beside

        assert set(package.scores) == set(DESIGN.measures)

    def test_a_beside_package_never_counts_toward_a_verdict(self) -> None:
        plain = self.build_with_beside(())
        beside = self.build_with_beside((BESIDE_SAMPLE,))

        assert beside.formulas == plain.formulas

    def test_a_beside_package_is_not_among_the_deciding_packages(self) -> None:
        result = self.build_with_beside((BESIDE_SAMPLE,))
        names = {package.sample.package.name for package in result.packages}

        assert names == {PACKAGE.name}


class TestStudy:
    def test_the_study_computes_the_main_run_then_each_extra_run(self) -> None:
        deciding = (build_sample(PACKAGE, ALL_FILES),)
        main = RunSamples(label='main', deciding=deciding)
        extra = RunSamples(label='extra', deciding=deciding)

        results = compute_study(main, (extra,), DESIGN)
        [extra_result] = results.extras

        assert results.main.label == 'main'
        assert extra_result.label == 'extra'

    def test_a_design_that_repeats_a_label_stops_with_an_error_naming_it(self) -> None:
        repeated = replace(DESIGN, controls=(Measure(label=SCORE.label),))
        main = RunSamples(label='main', deciding=(build_sample(PACKAGE, ALL_FILES),))

        with pytest.raises(RepeatedMeasureLabelError, match='score'):
            compute_study(main, (), repeated)

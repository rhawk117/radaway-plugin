"""The runs score every formula on every package, credit once, and decide the verdict on inputs."""

from dataclasses import replace
from itertools import chain
from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_study import pinned
from radaway_study.test_burden.credits import FixCredit
from radaway_study.test_burden.functions import FunctionMeasure
from radaway_study.test_burden.runs import (
    EXTRA_RUNS,
    FORMULAS,
    MAIN_RUNS,
    RUNS,
    PackageInputs,
    StudyInputs,
    compute_scores,
    count_inputs,
    score_inputs,
)
from radaway_study.test_burden.study import BESIDE, DECIDING

if TYPE_CHECKING:
    from radaway_study.test_burden.runs import PackageScores, Run

FILES = 6
HALF = 0.5
FULL_SHARE = 1.0
SMALL = 1
LARGE = 5
FIXED = 'fixed'
UNFIXED = 'unfixed'
PATH = 'a.py'
SINGLE = 'f'
EVERY_FORMULA = frozenset({'inputs', 'parameters', 'self_fields', 'burden_bits', 'seams'})


def build_function(*, path: str, name: str, size: int) -> FunctionMeasure:
    return FunctionMeasure(
        path=path,
        name=name,
        first=1,
        last=10,
        code_lines=8,
        cyclomatic=2,
        parameters=size,
        self_fields=size,
        burden_bits=float(size),
        seams=size,
    )


def build_credit(path: str, name: str) -> FixCredit:
    return FixCredit(commit='c0', path=path, name=name, how='blame', share=FULL_SHARE)


def build_path(package: pinned.StudyPackage, index: int) -> str:
    return f'{package.folder}/m{index}.py'


def build_name(index: int) -> str:
    return f'f{index}'


def build_measure(name: str) -> FunctionMeasure:
    return build_function(path=PATH, name=name, size=SMALL)


def build_inputs(package: pinned.StudyPackage, *, fixed_larger: bool) -> PackageInputs:
    fixed_size, unfixed_size = (LARGE, SMALL) if fixed_larger else (SMALL, LARGE)
    paths = tuple(build_path(package, index) for index in range(FILES))
    fixed = tuple(build_function(path=path, name=FIXED, size=fixed_size) for path in paths)
    unfixed = tuple(build_function(path=path, name=UNFIXED, size=unfixed_size) for path in paths)
    fixes = tuple(build_credit(path, FIXED) for path in paths)
    measures = tuple(chain(fixed, unfixed))
    return PackageInputs(package=package, measures=measures, credits=fixes)


def build_study(*, deciding_larger: bool, beside_larger: bool) -> StudyInputs:
    deciding = tuple(build_inputs(pkg, fixed_larger=deciding_larger) for pkg in DECIDING)
    beside = tuple(build_inputs(pkg, fixed_larger=beside_larger) for pkg in BESIDE)
    return StudyInputs(deciding=deciding, beside=beside)


def find_value(scored: PackageScores, run: Run) -> float | None:
    found = next(score for score in scored.scores if score.run == run)
    return found.estimate.value if found.estimate else None


class TestPinnedPackages:
    def test_deciding_packages_are_the_seven_of_the_rule(self) -> None:
        assert len(DECIDING) == 7

    def test_beside_packages_are_the_six_of_the_rule(self) -> None:
        assert len(BESIDE) == 6

    def test_no_package_is_in_both_lists(self) -> None:
        names = {package.name for package in DECIDING} & {package.name for package in BESIDE}
        assert not names


class TestRuns:
    def test_every_formula_has_a_main_run(self) -> None:
        assert {run.value for run in MAIN_RUNS} == EVERY_FORMULA

    def test_formulas_are_the_values_the_score_reads(self) -> None:
        assert set(FORMULAS) == EVERY_FORMULA

    def test_extra_run_credits_fixes_with_half_the_changed_lines(self) -> None:
        assert {run.min_share for run in EXTRA_RUNS} == {HALF}

    def test_extra_run_scores_inputs(self) -> None:
        assert {run.value for run in EXTRA_RUNS} == {'inputs'}

    def test_one_run_is_the_headline(self) -> None:
        assert sum(run.is_headline for run in RUNS) == 1


class TestScoreInputs:
    def test_every_formula_scores_a_planted_package(self) -> None:
        scored = score_inputs(build_inputs(pinned.CELERY, fixed_larger=True))
        values = {score.run.value: find_value(scored, score.run) for score in scored.scores}
        assert set(values) == EVERY_FORMULA

    def test_every_run_scores_above_half_when_fixed_functions_have_more(self) -> None:
        scored = score_inputs(build_inputs(pinned.CELERY, fixed_larger=True))
        values = {score.run: find_value(scored, score.run) for score in scored.scores}
        failing = {run for run, value in values.items() if value is None or value <= HALF}
        assert not failing

    def test_every_run_carries_a_placebo(self) -> None:
        scored = score_inputs(build_inputs(pinned.CELERY, fixed_larger=True))
        missing = {score.run for score in scored.scores if score.placebo is None}
        assert not missing

    def test_a_package_with_no_files_scores_none(self) -> None:
        scored = score_inputs(PackageInputs(package=pinned.CELERY))
        assert not {score for score in scored.scores if score.estimate}


class TestCountInputs:
    @given(
        judged=st.integers(min_value=0, max_value=20),
        fixed=st.integers(min_value=0, max_value=20),
    )
    def test_counts_match_the_planted_functions(self, judged: int, fixed: int) -> None:
        fixed = min(fixed, judged)
        numbers = range(judged)
        names = tuple(map(build_name, numbers))
        measures = tuple(map(build_measure, names))
        credited = names[:fixed]
        fixes = tuple(build_credit(PATH, name) for name in credited)
        counts = count_inputs(
            PackageInputs(package=pinned.CELERY, measures=measures, credits=fixes)
        )
        assert counts.judged == judged
        assert counts.fixed == fixed

    def test_a_function_credited_twice_counts_once(self) -> None:
        measure = build_function(path=PATH, name=SINGLE, size=SMALL)
        fixes = (build_credit(PATH, SINGLE), replace(build_credit(PATH, SINGLE), commit='c1'))
        inputs = PackageInputs(package=pinned.CELERY, measures=(measure,), credits=fixes)
        assert count_inputs(inputs).fixed == 1


class TestComputeScores:
    def test_verdict_passes_when_fixed_functions_have_more_inputs(self) -> None:
        study = build_study(deciding_larger=True, beside_larger=True)
        assert compute_scores(study).verdict == 'passes'

    def test_verdict_fails_when_fixed_functions_have_fewer_inputs(self) -> None:
        study = build_study(deciding_larger=False, beside_larger=False)
        assert compute_scores(study).verdict == 'fails'

    def test_beside_packages_never_move_the_verdict(self) -> None:
        study = build_study(deciding_larger=True, beside_larger=False)
        assert compute_scores(study).verdict == 'passes'

    def test_an_unscorable_deciding_package_cannot_be_told(self) -> None:
        study = build_study(deciding_larger=True, beside_larger=True)
        empty = PackageInputs(package=study.deciding[0].package)
        deciding = tuple(chain((empty,), study.deciding[1:]))
        gapped = StudyInputs(deciding=deciding, beside=study.beside)
        assert compute_scores(gapped).verdict == 'cannot be told'

    def test_every_run_is_merged_once(self) -> None:
        study = build_study(deciding_larger=True, beside_larger=True)
        merged = compute_scores(study).merges
        assert {merge.run for merge in merged} == set(RUNS)

    def test_every_package_is_scored(self) -> None:
        study = build_study(deciding_larger=True, beside_larger=True)
        scores = compute_scores(study)
        scored = chain(scores.deciding, scores.beside)
        names = {each.counts.package.name for each in scored}
        assert len(names) == len(DECIDING) + len(BESIDE)

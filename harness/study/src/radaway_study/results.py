"""The numbers of a study from its observations: scores, verdicts and the extra runs."""

from dataclasses import dataclass, field
from itertools import chain
from operator import attrgetter
from typing import TYPE_CHECKING, Literal

from radaway_study.decision import FormulaEvidence, PackageEvidence
from radaway_study.scores import (
    compute_adjusted_score,
    compute_rank_correlation,
    estimate_lead,
    estimate_score,
    merge_estimates,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_study.decision import DecisionOptions
    from radaway_study.packages import StudyPackage
    from radaway_study.scores import Controls, Estimate, Score, Series

type OutcomeColumn = Literal['fixes', 'churn']

FIXES: OutcomeColumn = 'fixes'
CHURN: OutcomeColumn = 'churn'


@dataclass(frozen=True, slots=True, kw_only=True)
class Measure:
    label: str
    column: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Observation:
    values: Mapping[str, float] = field(default_factory=dict)
    fixes: float
    churn: float

    @property
    def is_fixed(self) -> bool:
        return self.fixes > 0


def read_outcome(observations: Sequence[Observation], outcome: OutcomeColumn) -> Series:
    getter = attrgetter(outcome)
    return tuple(map(getter, observations))


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyDesign:
    title: str
    condition: str
    formulas: Sequence[Measure] = field(default_factory=tuple)
    controls: Sequence[Measure] = field(default_factory=tuple)
    beside: Sequence[Measure] = field(default_factory=tuple)
    pack: Measure
    options: DecisionOptions

    @property
    def headline(self) -> Measure:
        return self.formulas[0]

    @property
    def measures(self) -> Sequence[Measure]:
        return tuple(chain(self.formulas, self.controls, (self.pack,), self.beside))


@dataclass(frozen=True, slots=True, kw_only=True)
class MeasureScores:
    fixes_plain: Score
    fixes_adjusted: Score
    churn_plain: Score
    churn_adjusted: Score


@dataclass(frozen=True, slots=True, kw_only=True)
class Sample:
    package: StudyPackage
    observations: Sequence[Observation] = field(default_factory=tuple)
    design: StudyDesign

    @property
    def files(self) -> int:
        return len(self.observations)

    @property
    def fixed_files(self) -> int:
        return sum(observation.is_fixed for observation in self.observations)

    @property
    def controls(self) -> Controls:
        return tuple(self.read_series(control.column) for control in self.design.controls)

    def read_series(self, column: str) -> Series:
        return tuple(observation.values[column] for observation in self.observations)

    def count_distinct(self, measure: Measure) -> int:
        series = self.read_series(measure.column)
        return len(set(series))

    def score_plain(self, measure: Measure, outcome: OutcomeColumn) -> Score:
        return compute_rank_correlation(
            self.read_series(measure.column), read_outcome(self.observations, outcome)
        )

    def score_adjusted(self, measure: Measure, outcome: OutcomeColumn) -> Score:
        if measure in self.design.controls:
            return None

        series = self.read_series(measure.column)
        return compute_adjusted_score(
            series, read_outcome(self.observations, outcome), self.controls
        )

    def score_measure(self, measure: Measure) -> MeasureScores:
        return MeasureScores(
            fixes_plain=self.score_plain(measure, FIXES),
            fixes_adjusted=self.score_adjusted(measure, FIXES),
            churn_plain=self.score_plain(measure, CHURN),
            churn_adjusted=self.score_adjusted(measure, CHURN),
        )

    def estimate_formula(self, formula: Measure) -> Estimate | None:
        series = self.read_series(formula.column)
        return estimate_score(series, read_outcome(self.observations, FIXES), self.controls)

    def estimate_over_pack(self, formula: Measure) -> Estimate | None:
        pair = (self.read_series(formula.column), self.read_series(self.design.pack.column))
        return estimate_lead(pair, read_outcome(self.observations, FIXES), self.controls)


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageRun:
    sample: Sample
    scores: Mapping[str, MeasureScores] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class RunSamples:
    label: str
    deciding: Sequence[Sample] = field(default_factory=tuple)
    beside: Sequence[Sample] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True, kw_only=True)
class RunResult:
    label: str
    packages: Sequence[PackageRun] = field(default_factory=tuple)
    beside: Sequence[PackageRun] = field(default_factory=tuple)
    formulas: Mapping[str, FormulaEvidence] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyResults:
    main: RunResult
    extras: Sequence[RunResult] = field(default_factory=tuple)


def build_package_run(sample: Sample) -> PackageRun:
    scores = {measure.label: sample.score_measure(measure) for measure in sample.design.measures}
    return PackageRun(sample=sample, scores=scores)


def build_package_evidence(
    package_run: PackageRun, label: str, design: StudyDesign
) -> PackageEvidence:
    own = package_run.scores[label]
    pack = package_run.scores[design.pack.label]
    return PackageEvidence(
        formula_fixes=own.fixes_adjusted,
        pack_fixes=pack.fixes_adjusted,
        formula_churn=own.churn_adjusted,
        pack_churn=pack.churn_adjusted,
        fixed_files=package_run.sample.fixed_files,
        options=design.options,
    )


def build_formula_evidence(
    package_runs: Sequence[PackageRun], formula: Measure, design: StudyDesign
) -> FormulaEvidence:
    scores = tuple(package_run.sample.estimate_formula(formula) for package_run in package_runs)
    leads = tuple(package_run.sample.estimate_over_pack(formula) for package_run in package_runs)
    evidence = tuple(
        build_package_evidence(package_run, formula.label, design) for package_run in package_runs
    )
    return FormulaEvidence(
        packages=evidence,
        combined=merge_estimates(scores),
        combined_lead=merge_estimates(leads),
        options=design.options,
    )


def compute_run(samples: RunSamples, design: StudyDesign) -> RunResult:
    package_runs = tuple(map(build_package_run, samples.deciding))
    beside_runs = tuple(map(build_package_run, samples.beside))
    formulas = {
        formula.label: build_formula_evidence(package_runs, formula, design)
        for formula in design.formulas
    }
    return RunResult(
        label=samples.label, packages=package_runs, beside=beside_runs, formulas=formulas
    )


def compute_study(
    main: RunSamples, extras: Sequence[RunSamples], design: StudyDesign
) -> StudyResults:
    main_result = compute_run(main, design)
    extra_results = tuple(compute_run(samples, design) for samples in extras)
    return StudyResults(main=main_result, extras=extra_results)

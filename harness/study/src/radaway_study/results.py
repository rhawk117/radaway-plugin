"""The numbers of a study from its observations: scores, verdicts and the extra runs."""

from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import chain
from operator import attrgetter
from typing import TYPE_CHECKING, Literal

from radaway_study.decision import FormulaEvidence, PackageEvidence
from radaway_study.errors import RepeatedMeasureLabelError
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


@dataclass(frozen=True, slots=True, kw_only=True)
class Observation:
    values: Mapping[Measure, float] = field(default_factory=dict)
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
    fixes_adjusted: Score = None
    churn_plain: Score
    churn_adjusted: Score = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Sample:
    package: StudyPackage
    observations: Sequence[Observation] = field(default_factory=tuple)

    @property
    def files(self) -> int:
        return len(self.observations)

    @property
    def fixed_files(self) -> int:
        return sum(observation.is_fixed for observation in self.observations)

    def read_controls(self, design: StudyDesign) -> Controls:
        return tuple(self.read_series(control) for control in design.controls)

    def read_series(self, measure: Measure) -> Series:
        return tuple(observation.values[measure] for observation in self.observations)

    def count_distinct(self, measure: Measure) -> int:
        series = self.read_series(measure)
        return len(set(series))

    def score_plain(self, measure: Measure, outcome: OutcomeColumn) -> Score:
        return compute_rank_correlation(
            self.read_series(measure), read_outcome(self.observations, outcome)
        )

    def score_adjusted(
        self, measure: Measure, outcome: OutcomeColumn, design: StudyDesign
    ) -> Score:
        series = self.read_series(measure)
        return compute_adjusted_score(
            series, read_outcome(self.observations, outcome), self.read_controls(design)
        )

    def score_measure(self, measure: Measure, design: StudyDesign) -> MeasureScores:
        plain = MeasureScores(
            fixes_plain=self.score_plain(measure, FIXES),
            churn_plain=self.score_plain(measure, CHURN),
        )
        if measure in design.controls:
            return plain

        return replace(
            plain,
            fixes_adjusted=self.score_adjusted(measure, FIXES, design),
            churn_adjusted=self.score_adjusted(measure, CHURN, design),
        )

    def estimate_formula(self, formula: Measure, design: StudyDesign) -> Estimate | None:
        series = self.read_series(formula)
        controls = self.read_controls(design)
        return estimate_score(series, read_outcome(self.observations, FIXES), controls)

    def estimate_over_pack(self, formula: Measure, design: StudyDesign) -> Estimate | None:
        pair = (self.read_series(formula), self.read_series(design.pack))
        controls = self.read_controls(design)
        return estimate_lead(pair, read_outcome(self.observations, FIXES), controls)


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageRun:
    sample: Sample
    scores: Mapping[Measure, MeasureScores] = field(default_factory=dict)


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
    formulas: Mapping[Measure, FormulaEvidence] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyResults:
    main: RunResult
    extras: Sequence[RunResult] = field(default_factory=tuple)


def build_package_run(sample: Sample, design: StudyDesign) -> PackageRun:
    scores = {measure: sample.score_measure(measure, design) for measure in design.measures}
    return PackageRun(sample=sample, scores=scores)


def build_package_evidence(
    package_run: PackageRun, own: MeasureScores, design: StudyDesign
) -> PackageEvidence:
    pack = package_run.scores[design.pack]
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
    samples = tuple(package_run.sample for package_run in package_runs)
    scores = tuple(sample.estimate_formula(formula, design) for sample in samples)
    leads = tuple(sample.estimate_over_pack(formula, design) for sample in samples)
    evidence = tuple(
        build_package_evidence(package_run, package_run.scores[formula], design)
        for package_run in package_runs
    )
    return FormulaEvidence(
        packages=evidence,
        combined=merge_estimates(scores),
        combined_lead=merge_estimates(leads),
        options=design.options,
    )


def compute_run(samples: RunSamples, design: StudyDesign) -> RunResult:
    package_runs = tuple(build_package_run(sample, design) for sample in samples.deciding)
    beside_runs = tuple(build_package_run(sample, design) for sample in samples.beside)
    formulas = {
        formula: build_formula_evidence(package_runs, formula, design)
        for formula in design.formulas
    }
    return RunResult(
        label=samples.label, packages=package_runs, beside=beside_runs, formulas=formulas
    )


def get_label_problem(measures: Sequence[Measure]) -> RepeatedMeasureLabelError | None:
    counts = Counter(measure.label for measure in measures)
    [(label, count)] = counts.most_common(1)
    return RepeatedMeasureLabelError(label=label) if count > 1 else None


def compute_study(
    main: RunSamples, extras: Sequence[RunSamples], design: StudyDesign
) -> StudyResults:
    if problem := get_label_problem(design.measures):
        raise problem

    main_result = compute_run(main, design)
    extra_results = tuple(compute_run(samples, design) for samples in extras)
    return StudyResults(main=main_result, extras=extra_results)

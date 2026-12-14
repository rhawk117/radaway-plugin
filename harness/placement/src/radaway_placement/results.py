"""The numbers of the study from the file rows: scores, verdicts and the extra runs."""

from dataclasses import dataclass, field
from operator import attrgetter
from typing import TYPE_CHECKING, Literal

from radaway_placement.decision import FormulaEvidence, PackageEvidence
from radaway_placement.formulas import ModulePlacement
from radaway_placement.scores import (
    MIN_FILES,
    Controls,
    compute_adjusted_score,
    compute_rank_correlation,
    estimate_lead,
    estimate_score,
    merge_estimates,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_placement.rows import FileRow, PackageRows
    from radaway_placement.scores import Estimate, Score, Series
    from radaway_placement.study import StudyPackage

type MeasureColumn = Literal[
    'drift', 'move_gain', 'outside_share', 'code_lines', 'importers', 'pack_weight'
]
type OutcomeColumn = Literal['fixes', 'churn']

FIXES: OutcomeColumn = 'fixes'
CHURN: OutcomeColumn = 'churn'


@dataclass(frozen=True, slots=True, kw_only=True)
class Measure:
    label: str
    column: MeasureColumn
    is_control: bool = False


PLAIN_DRIFT = Measure(label='plain drift', column='drift')
MOVE_GAIN = Measure(label='move gain', column='move_gain')
OUTSIDE_SHARE = Measure(label='outside share', column='outside_share')
CODE_LINES = Measure(label='code lines', column='code_lines', is_control=True)
IMPORTER_COUNT = Measure(label='importer count', column='importers', is_control=True)
PACK_WEIGHT = Measure(label='pack weight', column='pack_weight')
FORMULAS = (PLAIN_DRIFT, MOVE_GAIN, OUTSIDE_SHARE)
MEASURES = (*FORMULAS, CODE_LINES, IMPORTER_COUNT, PACK_WEIGHT)

ZERO_SCORED = ModulePlacement()


@dataclass(frozen=True, slots=True, kw_only=True)
class Observation:
    drift: float
    move_gain: float
    outside_share: float
    code_lines: float
    importers: float
    pack_weight: float
    fixes: float
    churn: float

    @property
    def is_fixed(self) -> bool:
        return self.fixes > 0


def observe_row(row: FileRow, placement: ModulePlacement) -> Observation:
    scored = placement if placement.importers > 0 else ZERO_SCORED
    return Observation(
        drift=scored.drift or 0,
        move_gain=scored.move_gain or 0.0,
        outside_share=scored.outside_share or 0.0,
        code_lines=row.code_lines,
        importers=placement.importers,
        pack_weight=row.pack_weight,
        fixes=row.outcome.fixes,
        churn=row.outcome.churn,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    label: str
    unguarded: bool = False
    unlinked: bool = False
    deleted: bool = True

    def place(self, row: FileRow) -> ModulePlacement:
        return row.unguarded if self.unguarded else row.placement

    def keeps(self, row: FileRow) -> bool:
        linked = self.unlinked or self.place(row).importers > 0
        return linked and (self.deleted or not row.deleted)

    def observe(self, row: FileRow) -> Observation:
        return observe_row(row, self.place(row))

    def select(self, rows: Sequence[FileRow]) -> Sequence[Observation]:
        kept = filter(self.keeps, rows)
        return tuple(map(self.observe, kept))


MAIN_RUN = Run(label='files with at least one importer')
EXTRA_RUNS = (
    Run(label='files with no importer scored 0', unlinked=True),
    Run(label='`TYPE_CHECKING` imports left out', unguarded=True),
    Run(label='files deleted before the end commit left out', deleted=False),
)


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

    @property
    def files(self) -> int:
        return len(self.observations)

    @property
    def fixed_files(self) -> int:
        return sum(observation.is_fixed for observation in self.observations)

    @property
    def controls(self) -> Controls:
        return Controls(
            code_lines=self.read_series(CODE_LINES.column),
            importers=self.read_series(IMPORTER_COUNT.column),
        )

    def read_series(self, column: MeasureColumn | OutcomeColumn) -> Series:
        getter = attrgetter(column)
        return tuple(map(getter, self.observations))

    def count_distinct(self, measure: Measure) -> int:
        series = self.read_series(measure.column)
        return len(set(series))

    def score_plain(self, measure: Measure, outcome: OutcomeColumn) -> Score:
        return compute_rank_correlation(self.read_series(measure.column), self.read_series(outcome))

    def score_adjusted(self, measure: Measure, outcome: OutcomeColumn) -> Score:
        if measure.is_control:
            return None

        series = self.read_series(measure.column)
        return compute_adjusted_score(series, self.read_series(outcome), self.controls)

    def score_measure(self, measure: Measure) -> MeasureScores:
        return MeasureScores(
            fixes_plain=self.score_plain(measure, FIXES),
            fixes_adjusted=self.score_adjusted(measure, FIXES),
            churn_plain=self.score_plain(measure, CHURN),
            churn_adjusted=self.score_adjusted(measure, CHURN),
        )

    def estimate_formula(self, formula: Measure) -> Estimate | None:
        if self.files < MIN_FILES:
            return None

        series = self.read_series(formula.column)
        return estimate_score(series, self.read_series(FIXES), self.controls)

    def estimate_over_pack(self, formula: Measure) -> Estimate | None:
        if self.files < MIN_FILES:
            return None

        pair = (self.read_series(formula.column), self.read_series(PACK_WEIGHT.column))
        return estimate_lead(pair, self.read_series(FIXES), self.controls)


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageRun:
    sample: Sample
    scores: Mapping[str, MeasureScores] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class RunResult:
    run: Run
    packages: Sequence[PackageRun] = field(default_factory=tuple)
    formulas: Mapping[str, FormulaEvidence] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyResults:
    main: RunResult
    extras: Sequence[RunResult] = field(default_factory=tuple)


def build_package_run(run: Run, package_rows: PackageRows) -> PackageRun:
    sample = Sample(package=package_rows.package, observations=run.select(package_rows.rows))
    scores = {measure.label: sample.score_measure(measure) for measure in MEASURES}
    return PackageRun(sample=sample, scores=scores)


def build_package_evidence(package_run: PackageRun, label: str) -> PackageEvidence:
    own = package_run.scores[label]
    pack = package_run.scores[PACK_WEIGHT.label]
    return PackageEvidence(
        formula_fixes=own.fixes_adjusted,
        pack_fixes=pack.fixes_adjusted,
        formula_churn=own.churn_adjusted,
        pack_churn=pack.churn_adjusted,
        fixed_files=package_run.sample.fixed_files,
    )


def build_formula_evidence(package_runs: Sequence[PackageRun], formula: Measure) -> FormulaEvidence:
    scores = tuple(package_run.sample.estimate_formula(formula) for package_run in package_runs)
    leads = tuple(package_run.sample.estimate_over_pack(formula) for package_run in package_runs)
    evidence = tuple(build_package_evidence(run, formula.label) for run in package_runs)
    return FormulaEvidence(
        packages=evidence,
        combined=merge_estimates(scores),
        combined_lead=merge_estimates(leads),
    )


def compute_run(run: Run, rows: Sequence[PackageRows]) -> RunResult:
    package_runs = tuple(build_package_run(run, package_rows) for package_rows in rows)
    formulas = {
        formula.label: build_formula_evidence(package_runs, formula) for formula in FORMULAS
    }
    return RunResult(run=run, packages=package_runs, formulas=formulas)


def compute_study(rows: Sequence[PackageRows]) -> StudyResults:
    main = compute_run(MAIN_RUN, rows)
    extras = tuple(compute_run(run, rows) for run in EXTRA_RUNS)
    return StudyResults(main=main, extras=extras)

"""The placement measures and runs, and the study they hand to the shared package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_study.decision import DecisionOptions
from radaway_study.results import (
    Measure,
    Observation,
    RunSamples,
    Sample,
    StudyDesign,
    compute_study,
)

from radaway_placement.formulas import ModulePlacement

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import FileFacts
    from radaway_study.results import StudyResults

    from radaway_placement.rows import FileRow, PackageRows

PLAIN_DRIFT = Measure(label='plain drift', column='drift')
MOVE_GAIN = Measure(label='move gain', column='move_gain')
OUTSIDE_SHARE = Measure(label='outside share', column='outside_share')
CODE_LINES = Measure(label='code lines', column='code_lines')
IMPORTER_COUNT = Measure(label='importer count', column='importers')
PACK_WEIGHT = Measure(label='pack weight', column='pack_weight')
FORMULAS = (PLAIN_DRIFT, MOVE_GAIN, OUTSIDE_SHARE)

DESIGN = StudyDesign(
    title='Placement drift study',
    condition='an importer',
    formulas=FORMULAS,
    controls=(CODE_LINES, IMPORTER_COUNT),
    pack=PACK_WEIGHT,
    options=DecisionOptions(min_packages=3),
)
ZERO_SCORED = ModulePlacement()


def observe_row(facts: FileFacts, placement: ModulePlacement) -> Observation:
    scored = placement if placement.importers > 0 else ZERO_SCORED
    values = {
        PLAIN_DRIFT.column: scored.drift or 0,
        MOVE_GAIN.column: scored.move_gain or 0.0,
        OUTSIDE_SHARE.column: scored.outside_share or 0.0,
        CODE_LINES.column: facts.code_lines,
        IMPORTER_COUNT.column: placement.importers,
        PACK_WEIGHT.column: facts.pack_weight,
    }
    return Observation(values=values, fixes=facts.outcome.fixes, churn=facts.outcome.churn)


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
        return linked and (self.deleted or not row.facts.deleted)

    def observe(self, row: FileRow) -> Observation:
        return observe_row(row.facts, self.place(row))

    def select(self, rows: Sequence[FileRow]) -> Sequence[Observation]:
        kept = filter(self.keeps, rows)
        return tuple(map(self.observe, kept))

    def sample(self, package_rows: PackageRows) -> Sample:
        observations = self.select(package_rows.rows)
        return Sample(package=package_rows.facts.package, observations=observations, design=DESIGN)

    def collect(self, rows: Sequence[PackageRows]) -> RunSamples:
        deciding = tuple(map(self.sample, rows))
        return RunSamples(label=self.label, deciding=deciding)


MAIN_RUN = Run(label='files with at least one importer')
EXTRA_RUNS = (
    Run(label='files with no importer scored 0', unlinked=True),
    Run(label='`TYPE_CHECKING` imports left out', unguarded=True),
    Run(label='files deleted before the end commit left out', deleted=False),
)


def compute_placement(rows: Sequence[PackageRows]) -> StudyResults:
    main = MAIN_RUN.collect(rows)
    extras = tuple(run.collect(rows) for run in EXTRA_RUNS)
    return compute_study(main, extras, DESIGN)

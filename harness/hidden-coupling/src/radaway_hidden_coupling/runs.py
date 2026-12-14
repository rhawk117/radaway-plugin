"""The hidden coupling measures and runs, and the study they hand to the shared package."""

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

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import FileFacts
    from radaway_study.results import StudyResults

    from radaway_hidden_coupling.formulas import Coupling
    from radaway_hidden_coupling.rows import CouplingRow, CouplingRows

MIN_PAST_COMMITS = 3

HIDDEN_PARTNERS = Measure(label='hidden partners')
HIDDEN_STRENGTH = Measure(label='hidden strength')
HIDDEN_SHARE = Measure(label='hidden share')
UNREACHABLE_PARTNERS = Measure(label='unreachable partners')
CODE_LINES = Measure(label='code lines')
PAST_COMMITS = Measure(label='past commits')
PACK_WEIGHT = Measure(label='pack weight')
VISIBLE_PARTNERS = Measure(label='visible partners')

DESIGN = StudyDesign(
    title='Hidden coupling study',
    condition='3 or more past commits',
    formulas=(HIDDEN_PARTNERS, HIDDEN_STRENGTH, HIDDEN_SHARE, UNREACHABLE_PARTNERS),
    controls=(CODE_LINES, PAST_COMMITS),
    beside=(VISIBLE_PARTNERS,),
    pack=PACK_WEIGHT,
    options=DecisionOptions(min_packages=5),
)


def observe_row(facts: FileFacts, coupling: Coupling) -> Observation:
    values = {
        HIDDEN_PARTNERS: coupling.hidden_partners,
        HIDDEN_STRENGTH: coupling.hidden_strength,
        HIDDEN_SHARE: coupling.hidden_share,
        UNREACHABLE_PARTNERS: coupling.unreachable_partners,
        CODE_LINES: facts.code_lines,
        PAST_COMMITS: coupling.past_commits,
        PACK_WEIGHT: facts.pack_weight,
        VISIBLE_PARTNERS: coupling.visible_partners,
    }
    return Observation(values=values, fixes=facts.outcome.fixes, churn=facts.outcome.churn)


@dataclass(frozen=True, slots=True, kw_only=True)
class CouplingRun:
    label: str
    every_module: bool = False
    unguarded: bool = False
    deleted: bool = True

    def read_coupling(self, row: CouplingRow) -> Coupling:
        return row.unguarded if self.unguarded else row.coupling

    def keeps(self, row: CouplingRow) -> bool:
        judged = self.every_module or row.coupling.past_commits >= MIN_PAST_COMMITS
        return judged and (self.deleted or not row.facts.deleted)

    def observe(self, row: CouplingRow) -> Observation:
        return observe_row(row.facts, self.read_coupling(row))

    def select(self, rows: Sequence[CouplingRow]) -> Sequence[Observation]:
        kept = filter(self.keeps, rows)
        return tuple(map(self.observe, kept))

    def sample(self, package_rows: CouplingRows) -> Sample:
        observations = self.select(package_rows.rows)
        return Sample(package=package_rows.facts.package, observations=observations)


MAIN_RUN = CouplingRun(label='modules changed by at least 3 past commits')
EXTRA_RUNS = (
    CouplingRun(label='every non-test module', every_module=True),
    CouplingRun(label='`TYPE_CHECKING` imports left out', unguarded=True),
    CouplingRun(label='files deleted before the end commit left out', deleted=False),
)


def build_samples(
    run: CouplingRun, deciding: Sequence[CouplingRows], beside: Sequence[CouplingRows]
) -> RunSamples:
    sampled = tuple(map(run.sample, deciding))
    sampled_beside = tuple(map(run.sample, beside))
    return RunSamples(label=run.label, deciding=sampled, beside=sampled_beside)


def compute_coupling_study(
    deciding: Sequence[CouplingRows], beside: Sequence[CouplingRows]
) -> StudyResults:
    main = build_samples(MAIN_RUN, deciding, beside)
    extras = tuple(build_samples(run, deciding, beside) for run in EXTRA_RUNS)
    return compute_study(main, extras, DESIGN)

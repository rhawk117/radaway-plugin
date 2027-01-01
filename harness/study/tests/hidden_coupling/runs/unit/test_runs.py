"""The main run judges modules with three past commits; each extra run changes one thing."""

from dataclasses import dataclass
from pathlib import PurePosixPath

import pytest
from radaway_core.source.domain import Corpus
from radaway_study.files import FileFacts, PackageFacts
from radaway_study.hidden_coupling.formulas import Coupling, ImportMap
from radaway_study.hidden_coupling.past import Past
from radaway_study.hidden_coupling.rows import CouplingRow, CouplingRows
from radaway_study.hidden_coupling.runs import (
    DESIGN,
    EXTRA_RUNS,
    HIDDEN_PARTNERS,
    MAIN_RUN,
)
from radaway_study.outcomes import FileOutcome
from radaway_study.packages import StudyPackage
from radaway_study.sampling import build_run_samples

PACKAGE = StudyPackage(
    name='demo', folder=PurePosixPath('src/demo'), measured='a', counted_until='b'
)
SEEN = Coupling(
    past_commits=5,
    hidden_partners=3,
    visible_partners=1,
    hidden_strength=0.5,
    hidden_share=0.75,
    unreachable_partners=2,
)
SEEN_GUARDED = Coupling(
    past_commits=5,
    hidden_partners=1,
    visible_partners=3,
    hidden_strength=0.1,
    hidden_share=0.25,
    unreachable_partners=1,
)
RARE = Coupling(
    past_commits=2,
    hidden_partners=1,
    visible_partners=1,
    hidden_strength=0.2,
    hidden_share=0.5,
    unreachable_partners=1,
)
HIGH_COMMITS = 5
HIGH_FIXES = 4
LOW_FIXES = 1


@dataclass(frozen=True, slots=True, kw_only=True)
class Spec:
    name: str
    coupling: Coupling
    unguarded: Coupling
    deleted: bool = False


def build_row(spec: Spec) -> CouplingRow:
    facts = FileFacts(
        path=f'src/demo/{spec.name}.py',
        module=f'demo.{spec.name}',
        code_lines=10,
        pack_weight=7,
        outcome=FileOutcome(fixes=HIGH_FIXES, churn=9, last_name=spec.name),
        deleted=spec.deleted,
    )
    return CouplingRow(facts=facts, coupling=spec.coupling, unguarded=spec.unguarded)


@pytest.fixture
def made_up_rows() -> CouplingRows:
    specs = (
        Spec(name='kept', coupling=SEEN, unguarded=SEEN_GUARDED),
        Spec(name='gone', coupling=SEEN, unguarded=SEEN_GUARDED, deleted=True),
        Spec(name='rare', coupling=RARE, unguarded=RARE),
    )
    rows = tuple(map(build_row, specs))
    facts = PackageFacts(package=PACKAGE, corpus=Corpus(), files=tuple(row.facts for row in rows))
    return CouplingRows(facts=facts, rows=rows, past=Past(), imports=ImportMap())


class TestRuns:
    def count_main_files(self, rows: CouplingRows) -> int:
        samples = build_run_samples(MAIN_RUN, (rows,), ())
        return samples.deciding[0].files

    def test_the_main_run_judges_only_modules_with_three_past_commits(
        self, made_up_rows: CouplingRows
    ) -> None:
        assert self.count_main_files(made_up_rows) == 2

    def test_every_module_run_adds_the_modules_with_fewer_commits(
        self, made_up_rows: CouplingRows
    ) -> None:
        every = next(run for run in EXTRA_RUNS if run.every_module)

        samples = build_run_samples(every, (made_up_rows,), ())

        assert samples.deciding[0].files == 3

    def test_the_deleted_run_leaves_out_only_deleted_files(
        self, made_up_rows: CouplingRows
    ) -> None:
        kept = next(run for run in EXTRA_RUNS if not run.deleted)

        samples = build_run_samples(kept, (made_up_rows,), ())

        assert samples.deciding[0].files == 1

    def test_the_unguarded_run_reads_the_unguarded_coupling(
        self, made_up_rows: CouplingRows
    ) -> None:
        unguarded = next(run for run in EXTRA_RUNS if run.unguarded)

        samples = build_run_samples(unguarded, (made_up_rows,), ())

        assert set(samples.deciding[0].read_series(HIDDEN_PARTNERS)) == {1}

    def test_the_main_run_reads_the_plain_coupling(self, made_up_rows: CouplingRows) -> None:
        samples = build_run_samples(MAIN_RUN, (made_up_rows,), ())

        assert set(samples.deciding[0].read_series(HIDDEN_PARTNERS)) == {3}

    def test_each_extra_run_changes_one_thing_from_the_main_run(self) -> None:
        changed = {
            run.label: sum((run.every_module, run.unguarded, not run.deleted)) for run in EXTRA_RUNS
        }

        assert set(changed.values()) == {1}

    def test_the_main_run_changes_nothing(self) -> None:
        changes = (MAIN_RUN.every_module, MAIN_RUN.unguarded, not MAIN_RUN.deleted)

        assert sum(changes) == 0

    def test_beside_packages_are_sampled_apart_from_deciding_ones(
        self, made_up_rows: CouplingRows
    ) -> None:
        samples = build_run_samples(MAIN_RUN, (), (made_up_rows,))

        assert not samples.deciding
        assert samples.beside[0].files == 2


class TestDesign:
    def test_the_headline_is_hidden_partners(self) -> None:
        assert DESIGN.headline.label == 'hidden partners'

    def test_the_formulas_are_the_four_hidden_coupling_formulas(self) -> None:
        labels = {measure.label for measure in DESIGN.formulas}

        assert labels == {
            'hidden partners',
            'hidden strength',
            'hidden share',
            'unreachable partners',
        }

    def test_the_controls_are_code_lines_then_past_commits(self) -> None:
        first, second = DESIGN.controls

        assert first.label == 'code lines'
        assert second.label == 'past commits'

    def test_pack_weight_is_the_pack(self) -> None:
        assert DESIGN.pack.label == 'pack weight'

    def test_visible_partners_are_reported_beside(self) -> None:
        [visible] = DESIGN.beside

        assert visible.label == 'visible partners'

    def test_the_decision_needs_five_deciding_packages(self) -> None:
        assert DESIGN.options.min_packages == 5

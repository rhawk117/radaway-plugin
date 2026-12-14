"""The runs the placement study selects from file rows and the verdicts it gets back."""

import itertools
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_placement.formulas import ModulePlacement
from radaway_placement.results import DESIGN, FORMULAS, IMPORTER_COUNT, compute_placement
from radaway_placement.rows import FileRow, PackageRows
from radaway_radengine.corpus.domain import Corpus
from radaway_study.files import FileFacts, PackageFacts
from radaway_study.outcomes import FileOutcome
from radaway_study.packages import StudyPackage

if TYPE_CHECKING:
    from radaway_study.results import RunResult, StudyResults

PACKAGE = StudyPackage(
    name='Demo', folder=PurePosixPath('src/demo'), measured='a' * 40, counted_until='b' * 40
)
PACK_WEIGHTS = (3, 1, 4, 1, 5, 9, 2, 6)
LINKED = 8
PACKAGE_COUNT = 4
ALL_FILES = LINKED + 1
FORMULA_LABELS = tuple(formula.label for formula in FORMULAS)
SHARE_SCALE = 10
CHURN_STEP = 10
UNGUARDED_AWAY = 2
DELETED = 8


UNPLACED = ModulePlacement()


def place_module(drift: int) -> ModulePlacement:
    return ModulePlacement(
        importers=1, drift=drift, move_gain=float(drift), outside_share=drift / SHARE_SCALE
    )


def make_linked_row(index: int) -> FileRow:
    placement = place_module(index)
    unguarded = UNPLACED if index == UNGUARDED_AWAY else placement
    outcome = FileOutcome(fixes=index, churn=CHURN_STEP * index, last_name='x.py')
    facts = FileFacts(
        path=f'src/demo/m{index}.py',
        module=f'demo.m{index}',
        code_lines=10,
        pack_weight=PACK_WEIGHTS[index - 1],
        outcome=outcome,
        deleted=index == DELETED,
    )
    return FileRow(facts=facts, placement=placement, unguarded=unguarded)


def make_unlinked_row(index: int) -> FileRow:
    outcome = FileOutcome(fixes=0, churn=CHURN_STEP * index, last_name='x.py')
    facts = FileFacts(
        path=f'src/demo/m{index}.py',
        module=f'demo.m{index}',
        code_lines=10,
        pack_weight=0,
        outcome=outcome,
        deleted=False,
    )
    return FileRow(facts=facts, placement=UNPLACED, unguarded=UNPLACED)


def make_row(index: int) -> FileRow:
    if index > LINKED:
        return make_unlinked_row(index)

    return make_linked_row(index)


def build_rows(count: int) -> PackageRows:
    indexes = range(1, count + 1)
    rows = tuple(map(make_row, indexes))
    facts = PackageFacts(package=PACKAGE, corpus=Corpus(), files=tuple(row.facts for row in rows))
    return PackageRows(facts=facts, rows=rows)


def build_study(files: int, packages: int) -> StudyResults:
    package_rows = tuple(build_rows(files) for _ in range(packages))
    return compute_placement(package_rows)


@pytest.fixture(scope='module')
def single_study() -> StudyResults:
    return build_study(ALL_FILES, 1)


@pytest.fixture(scope='module')
def repeated_study() -> StudyResults:
    return build_study(ALL_FILES, PACKAGE_COUNT)


class TestRuns:
    def count_files(self, result: RunResult) -> int:
        [package] = result.packages
        return package.sample.files

    def test_the_main_run_keeps_files_with_an_importer(self, single_study: StudyResults) -> None:
        assert self.count_files(single_study.main) == LINKED

    def test_the_first_extra_run_keeps_every_file(self, single_study: StudyResults) -> None:
        first, _, _ = single_study.extras

        assert self.count_files(first) == LINKED + 1

    def test_a_file_without_an_importer_scores_zero_on_every_formula(
        self, single_study: StudyResults
    ) -> None:
        first, _, _ = single_study.extras
        [package] = first.packages
        [unlinked] = (
            item for item in package.sample.observations if not item.values[IMPORTER_COUNT.column]
        )

        scores = [unlinked.values[formula.column] for formula in FORMULAS]

        assert set(scores) == {0}

    def test_the_second_extra_run_reads_the_unguarded_placement(
        self, single_study: StudyResults
    ) -> None:
        _, second, _ = single_study.extras

        assert self.count_files(second) == LINKED - 1

    def test_the_third_extra_run_drops_deleted_files(self, single_study: StudyResults) -> None:
        _, _, third = single_study.extras

        assert self.count_files(third) == LINKED - 1


class TestVerdicts:
    def find_missing_verdicts(self, study: StudyResults) -> set[str]:
        results = (study.main, *study.extras)
        return {
            f'{result.label}: {label}'
            for result, label in itertools.product(results, FORMULA_LABELS)
            if label not in result.formulas
        }

    def test_every_formula_has_a_verdict_in_every_run(self, repeated_study: StudyResults) -> None:
        assert not self.find_missing_verdicts(repeated_study)


class TestDesign:
    def test_the_headline_is_plain_drift(self) -> None:
        assert DESIGN.headline.label == 'plain drift'

    def test_the_formulas_are_the_three_placement_formulas(self) -> None:
        labels = {measure.label for measure in DESIGN.formulas}

        assert labels == {'plain drift', 'move gain', 'outside share'}

    def test_the_controls_are_code_lines_then_importer_count(self) -> None:
        first, second = DESIGN.controls

        assert first.label == 'code lines'
        assert second.label == 'importer count'

    def test_pack_weight_is_the_pack(self) -> None:
        assert DESIGN.pack.label == 'pack weight'

    def test_the_decision_needs_three_deciding_packages(self) -> None:
        assert DESIGN.options.min_packages == 3

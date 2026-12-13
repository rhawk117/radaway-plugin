"""The runs, the scores and the verdicts the study computes from file rows."""

from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_placement.formulas import ModulePlacement
from radaway_placement.outcomes import FileOutcome
from radaway_placement.results import (
    CODE_LINES,
    FORMULAS,
    MEASURES,
    PLAIN_DRIFT,
    compute_study,
)
from radaway_placement.rows import FileRow, PackageRows
from radaway_placement.study import StudyPackage

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_placement.results import MeasureScores, RunResult, StudyResults
    from radaway_placement.scores import Score

PACKAGE = StudyPackage(
    name='Demo', folder=PurePosixPath('src/demo'), measured='a' * 40, counted_until='b' * 40
)
PACK_WEIGHTS = (3, 1, 4, 1, 5, 9, 2, 6)
LINKED = 8
PACKAGE_COUNT = 4
ALL_FILES = LINKED + 1
FEW_FILES = 3
FORMULA_LABELS = tuple(formula.label for formula in FORMULAS)
SHARE_SCALE = 10
CHURN_STEP = 10
UNGUARDED_AWAY = 2
DELETED = 8


def place_module(importers: int, drift: int | None) -> ModulePlacement:
    gain = None if drift is None else float(drift)
    share = None if drift is None else drift / SHARE_SCALE
    return ModulePlacement(importers=importers, drift=drift, move_gain=gain, outside_share=share)


def make_row(offset: int) -> FileRow:
    index = offset + 1
    linked = index <= LINKED
    placement = place_module(int(linked), index if linked else None)
    unguarded = place_module(0, None) if index == UNGUARDED_AWAY else placement
    outcome = FileOutcome(fixes=index if linked else 0, churn=CHURN_STEP * index, last_name='x.py')
    return FileRow(
        path=f'src/demo/m{index}.py',
        code_lines=10,
        pack_weight=PACK_WEIGHTS[offset] if linked else 0,
        placement=placement,
        unguarded=unguarded,
        outcome=outcome,
        deleted=index == DELETED,
    )


def build_rows(count: int) -> PackageRows:
    rows = tuple(make_row(index) for index in range(count))
    return PackageRows(package=PACKAGE, rows=rows)


def build_study(files: int) -> StudyResults:
    package_rows = tuple(build_rows(files) for _ in range(PACKAGE_COUNT))
    return compute_study(package_rows)


@pytest.fixture(scope='module')
def single_study() -> StudyResults:
    return compute_study((build_rows(LINKED + 1),))


@pytest.fixture(scope='module')
def repeated_study() -> StudyResults:
    return build_study(ALL_FILES)


def list_scores(scores: MeasureScores) -> Sequence[Score]:
    return (scores.fixes_plain, scores.fixes_adjusted, scores.churn_plain, scores.churn_adjusted)


def check_correlation(score: Score) -> bool:
    return score is None or -1.0 <= score <= 1.0


def check_bounded(scores: MeasureScores) -> bool:
    listed = list_scores(scores)
    return all(map(check_correlation, listed))


class TestRuns:
    def count_files(self, result: RunResult) -> int:
        [package] = result.packages
        return package.files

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
        [unlinked] = (item for item in package.observations if not item.importers)

        assert not unlinked.drift
        assert not unlinked.move_gain
        assert not unlinked.outside_share

    def test_the_second_extra_run_reads_the_unguarded_placement(
        self, single_study: StudyResults
    ) -> None:
        _, second, _ = single_study.extras

        assert self.count_files(second) == LINKED - 1

    def test_the_third_extra_run_drops_deleted_files(self, single_study: StudyResults) -> None:
        _, _, third = single_study.extras

        assert self.count_files(third) == LINKED - 1


class TestScores:
    def test_a_formula_that_ranks_like_the_fixes_scores_one(
        self, repeated_study: StudyResults
    ) -> None:
        [first, *_] = repeated_study.main.packages
        scores = first.scores[PLAIN_DRIFT.label]

        assert scores.fixes_plain == pytest.approx(1.0)
        assert scores.fixes_adjusted == pytest.approx(1.0)

    def test_code_lines_have_no_adjusted_score(self, repeated_study: StudyResults) -> None:
        [first, *_] = repeated_study.main.packages

        assert first.scores[CODE_LINES.label].fixes_adjusted is None

    def test_a_package_with_few_files_has_no_score(self) -> None:
        [package] = compute_study((build_rows(FEW_FILES),)).main.packages

        assert package.scores[PLAIN_DRIFT.label].fixes_plain is None

    def test_a_formula_that_beats_the_pack_in_every_package_passes(
        self, repeated_study: StudyResults
    ) -> None:
        assert repeated_study.main.formulas[PLAIN_DRIFT.label].verdict == 'passes'

    def test_packages_with_few_files_leave_the_verdict_open(self) -> None:
        study = build_study(FEW_FILES)

        assert study.main.formulas[PLAIN_DRIFT.label].verdict == 'cannot be told'

    def test_every_formula_has_a_verdict_in_every_run(self, repeated_study: StudyResults) -> None:
        results = (repeated_study.main, *repeated_study.extras)
        missing = set()
        for result in results:
            absent = {label for label in FORMULA_LABELS if label not in result.formulas}
            missing |= {(result.run.label, label) for label in absent}

        assert not missing


class TestScoreBounds:
    placements = st.builds(
        ModulePlacement,
        importers=st.integers(min_value=0, max_value=3),
        drift=st.none() | st.integers(min_value=0, max_value=4),
        move_gain=st.none() | st.floats(min_value=0, max_value=3),
        outside_share=st.none() | st.floats(min_value=0, max_value=1),
    )
    outcomes = st.builds(
        FileOutcome,
        fixes=st.integers(min_value=0, max_value=4),
        churn=st.integers(min_value=0, max_value=50),
        last_name=st.just('x.py'),
    )
    rows = st.builds(
        FileRow,
        path=st.from_regex(r'src/demo/[a-z]{1,5}\.py', fullmatch=True),
        code_lines=st.integers(min_value=0, max_value=40),
        pack_weight=st.integers(min_value=0, max_value=9),
        placement=placements,
        unguarded=placements,
        outcome=outcomes,
        deleted=st.booleans(),
    )

    def find_unbounded(self, rows: Sequence[FileRow]) -> set[str]:
        study = compute_study((PackageRows(package=PACKAGE, rows=rows),))
        out = set()
        for result in (study.main, *study.extras):
            [package] = result.packages
            out |= {
                f'{result.run.label}: {measure.label}'
                for measure in MEASURES
                if not check_bounded(package.scores[measure.label])
            }
        return out

    @given(rows=st.lists(rows, max_size=9))
    def test_every_score_is_missing_or_a_correlation(self, rows: Sequence[FileRow]) -> None:
        assert not self.find_unbounded(rows)

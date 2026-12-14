"""Properties over random file rows: scores stay correlations and report text stays stable."""

import tomllib
from typing import TYPE_CHECKING

import mdformat
from hypothesis import given
from hypothesis import strategies as st
from radaway_placement.formulas import ModulePlacement
from radaway_placement.listing import Listing
from radaway_placement.outcomes import FileOutcome
from radaway_placement.report import render_report
from radaway_placement.results import MEASURES, compute_study
from radaway_placement.rows import FileRow, MeasuredFile, PackageRows
from radaway_placement.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_placement.results import MeasureScores
    from radaway_placement.scores import Score

PACKAGE = STUDY.packages[0]
UNREADABLE = ('x_y/bad*.py',)
EMPTY_LISTING = Listing(package=PACKAGE)

placements = st.builds(
    ModulePlacement,
    importers=st.integers(min_value=0, max_value=3),
    drift=st.none() | st.integers(min_value=0, max_value=4),
    move_gain=st.none() | st.floats(min_value=0, max_value=3),
    outside_share=st.none() | st.floats(min_value=0, max_value=1),
)
files = st.builds(
    MeasuredFile,
    path=st.from_regex(r'src/[a-z_*]{1,5}\.py', fullmatch=True),
    code_lines=st.integers(min_value=0, max_value=40),
    pack_weight=st.integers(min_value=0, max_value=9),
    placement=placements,
    unguarded=placements,
)
rows = st.builds(
    FileRow,
    file=files,
    outcome=st.builds(
        FileOutcome,
        fixes=st.integers(min_value=0, max_value=4),
        churn=st.integers(min_value=0, max_value=50),
        last_name=st.just('x.py'),
    ),
    deleted=st.booleans(),
)
row_lists = st.lists(rows, max_size=9)


def read_mdformat_options(root: Path) -> dict[str, object]:
    options = tomllib.loads(root.joinpath('.mdformat.toml').read_text(encoding='utf-8'))
    options.pop('exclude')
    return options


def render_one_package(files: Sequence[FileRow]) -> str:
    package = PackageRows(package=PACKAGE, rows=files, unreadable=UNREADABLE)
    return render_report((package,), compute_study((package,)), EMPTY_LISTING)


def list_scores(scores: MeasureScores) -> Sequence[Score]:
    return (scores.fixes_plain, scores.fixes_adjusted, scores.churn_plain, scores.churn_adjusted)


def check_correlation(score: Score) -> bool:
    return score is None or -1.0 <= score <= 1.0


def check_bounded(scores: MeasureScores) -> bool:
    listed = list_scores(scores)
    return all(map(check_correlation, listed))


class TestReportProperties:
    @given(files=row_lists)
    def test_no_text_has_a_negative_zero(self, files: Sequence[FileRow]) -> None:
        text = render_one_package(files)

        assert '-0.000' not in text

    @given(files=row_lists)
    def test_mdformat_never_changes_the_text(
        self, files: Sequence[FileRow], repository_root: Path
    ) -> None:
        text = render_one_package(files)
        options = read_mdformat_options(repository_root)

        assert mdformat.text(text, options=options) == text


class TestScoreBounds:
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

    @given(rows=row_lists)
    def test_every_score_is_missing_or_a_correlation(self, rows: Sequence[FileRow]) -> None:
        assert not self.find_unbounded(rows)

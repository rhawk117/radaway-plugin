"""Properties over random file rows: scores stay correlations and report text stays stable."""

from typing import TYPE_CHECKING

import mdformat
from hypothesis import given
from hypothesis import strategies as st
from radaway_core.source.domain import Corpus
from radaway_study.files import FileFacts, PackageFacts
from radaway_study.outcomes import FileOutcome
from radaway_study.placement.formulas import ModulePlacement
from radaway_study.placement.listing import Listing
from radaway_study.placement.report import render_report
from radaway_study.placement.results import DESIGN, compute_placement
from radaway_study.placement.rows import FileRow, PackageRows
from radaway_study.placement.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.results import MeasureScores
    from radaway_study.scores import Score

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
facts = st.builds(
    FileFacts,
    path=st.from_regex(r'src/[a-z_*]{1,5}\.py', fullmatch=True),
    module=st.just('src.m'),
    code_lines=st.integers(min_value=0, max_value=40),
    pack_weight=st.integers(min_value=0, max_value=9),
    outcome=st.builds(
        FileOutcome,
        fixes=st.integers(min_value=0, max_value=4),
        churn=st.integers(min_value=0, max_value=50),
        last_name=st.just('x.py'),
    ),
    deleted=st.booleans(),
)
rows = st.builds(FileRow, facts=facts, placement=placements, unguarded=placements)
row_lists = st.lists(rows, max_size=9)


def build_package_rows(files: Sequence[FileRow]) -> PackageRows:
    read = PackageFacts(
        package=PACKAGE,
        corpus=Corpus(),
        files=tuple(row.facts for row in files),
        unreadable=UNREADABLE,
    )
    return PackageRows(facts=read, rows=files)


def render_one_package(files: Sequence[FileRow]) -> str:
    package = build_package_rows(files)
    return render_report((package.facts,), compute_placement((package,)), EMPTY_LISTING)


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
        self, files: Sequence[FileRow], mdformat_options: dict[str, object]
    ) -> None:
        text = render_one_package(files)

        assert mdformat.text(text, options=mdformat_options) == text


class TestScoreBounds:
    def find_unbounded(self, rows: Sequence[FileRow]) -> set[str]:
        study = compute_placement((build_package_rows(rows),))
        out = set()
        for result in (study.main, *study.extras):
            [package] = result.packages
            out |= {
                f'{result.label}: {measure.label}'
                for measure in DESIGN.measures
                if not check_bounded(package.scores[measure])
            }
        return out

    @given(rows=row_lists)
    def test_every_score_is_missing_or_a_correlation(self, rows: Sequence[FileRow]) -> None:
        assert not self.find_unbounded(rows)

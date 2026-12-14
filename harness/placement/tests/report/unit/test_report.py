"""The report text: its order, its wording of missing scores and its stability under mdformat."""

import itertools
import tomllib
from typing import TYPE_CHECKING

import mdformat
from hypothesis import given
from hypothesis import strategies as st
from radaway_placement.formulas import ModulePlacement
from radaway_placement.listing import ListedModule, Listing
from radaway_placement.outcomes import FileOutcome
from radaway_placement.report import render_report
from radaway_placement.results import FORMULAS, compute_study
from radaway_placement.rows import FileRow, MeasuredFile, PackageRows
from radaway_placement.study import STUDY

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

FILES = 13
IMPORTERS = (1, 2, 3)
DRIFTS = (0, 1, 2, 3)
GAINS = (0.0, 0.5, 1.25, 2.0)
SHARES = (0.0, 0.25, 1.0)
LINES = (10, 12, 15, 11, 20)
WEIGHTS = (0, 3, 1, 4, 2)
FIXES = (0, 2, 1, 3, 0, 1)
CHURNS = (0, 5, 2, 9, 1, 7)
DELETIONS = (True, False, False, False)
UNREADABLE = ('x_y/bad*.py',)
LISTING = Listing(
    package=STUDY.packages[0],
    modules=(
        ListedModule(
            path='superagi/helper_one/__init__.py',
            drift=3,
            common_folder='superagi/*',
            importer_folders={'superagi/a_b': 2, 'superagi/c': 1},
        ),
    ),
)


def read_mdformat_options(root: Path) -> dict[str, object]:
    options = tomllib.loads(root.joinpath('.mdformat.toml').read_text(encoding='utf-8'))
    options.pop('exclude')
    return options


def render_packages(packages: Sequence[PackageRows]) -> str:
    return render_report(packages, compute_study(packages), LISTING)


def render_study(rows_by_package: Sequence[Sequence[FileRow]]) -> str:
    rows = tuple(
        PackageRows(package=package, rows=package_rows, unreadable=UNREADABLE)
        for package, package_rows in zip(STUDY.packages, rows_by_package, strict=True)
    )
    return render_packages(rows)


def render_one_package(files: Sequence[FileRow]) -> str:
    first = PackageRows(package=STUDY.packages[0], rows=files, unreadable=UNREADABLE)
    return render_packages((first,))


def pick_value[T](values: Sequence[T], index: int) -> T:
    return values[index % len(values)]


def make_row(index: int) -> FileRow:
    placement = ModulePlacement(
        importers=pick_value(IMPORTERS, index),
        drift=pick_value(DRIFTS, index),
        move_gain=pick_value(GAINS, index),
        outside_share=pick_value(SHARES, index),
    )
    outcome = FileOutcome(
        fixes=pick_value(FIXES, index), churn=pick_value(CHURNS, index), last_name='x.py'
    )
    file = MeasuredFile(
        path=f'src/m_{index}.py',
        code_lines=pick_value(LINES, index),
        pack_weight=pick_value(WEIGHTS, index),
        placement=placement,
        unguarded=placement,
    )
    return FileRow(file=file, outcome=outcome, deleted=pick_value(DELETIONS, index))


def build_files() -> Sequence[FileRow]:
    return tuple(make_row(index) for index in range(FILES))


class TestReport:
    rich = tuple(build_files() for _ in STUDY.packages)
    headings = (
        '\n## Verdicts\n',
        '\n## Formulas by package\n',
        '\n## Correlations\n',
        '\n## Packages\n',
        '\n## Extra runs\n',
        '\n## Listing\n',
    )
    poor = tuple(() for _ in STUDY.packages)

    def test_the_first_line_after_the_title_gives_the_headline(self) -> None:
        title, blank, headline, *_ = render_study(self.rich).splitlines()

        assert title == '# Placement drift study'
        assert not blank
        assert headline.startswith('Headline: plain drift ')

    def test_the_sections_come_in_the_order_of_the_brief(self) -> None:
        text = render_study(self.rich)
        positions = [text.index(heading) for heading in self.headings]
        misordered = {(a, b) for a, b in itertools.pairwise(positions) if a > b}

        assert not misordered

    def test_the_three_extra_runs_say_they_do_not_decide(self) -> None:
        text = render_study(self.rich)

        assert 'These runs do not decide.' in text
        assert text.count('The rule would say:') == 3

    def test_a_missing_score_prints_no_score(self) -> None:
        assert 'no score' in render_study(self.poor)

    def test_two_renders_print_the_same_text(self) -> None:
        assert render_study(self.rich) == render_study(self.rich)

    def test_every_formula_gets_a_verdict_row(self) -> None:
        text = render_study(self.rich)
        missing = {formula.label for formula in FORMULAS if f'| {formula.label} | ' not in text}

        assert not missing

    def test_the_listing_names_the_folders_of_the_importers(self) -> None:
        text = render_study(self.rich)

        assert '`superagi/a_b` (2), `superagi/c` (1)' in text

    def test_mdformat_leaves_the_text_unchanged(self, repository_root: Path) -> None:
        text = render_study(self.rich)
        options = read_mdformat_options(repository_root)

        assert mdformat.text(text, options=options) == text


class TestReportProperties:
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

    @given(files=st.lists(rows, max_size=8))
    def test_no_text_has_a_negative_zero(self, files: Sequence[FileRow]) -> None:
        text = render_one_package(files)

        assert '-0.000' not in text

    @given(files=st.lists(rows, max_size=8))
    def test_mdformat_never_changes_the_text(
        self, files: Sequence[FileRow], repository_root: Path
    ) -> None:
        text = render_one_package(files)
        options = read_mdformat_options(repository_root)

        assert mdformat.text(text, options=options) == text

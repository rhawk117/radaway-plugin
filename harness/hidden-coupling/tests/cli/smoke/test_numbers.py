"""The study command line over a small made-up history: every printed number worked out by hand."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_OK
from radaway_hidden_coupling import main
from radaway_hidden_coupling.study import CouplingPackage, CouplingStudy
from radaway_study.packages import StudyPackage
from radaway_testkit.repositories import IDENTITY, ScratchRepository

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

DEMO_NAME = 'Demo App'
ROOT = 'src/demo'
FIRST = f'{ROOT}/a.py'
SECOND = f'{ROOT}/b.py'
THIRD = f'{ROOT}/c.py'
FOURTH = f'{ROOT}/d.py'
FIFTH = f'{ROOT}/e.py'
SEED = MappingProxyType({
    f'{ROOT}/__init__.py': '',
    FIRST: 'from demo.b import value\n',
    SECOND: 'value = "seed"\n',
    THIRD: 'value = "seed"\n',
    FOURTH: 'value = "seed"\n',
    FIFTH: 'value = "seed"\n',
})
QUIET_SEED = MappingProxyType({
    f'{ROOT}/__init__.py': '',
    FIRST: 'from demo.b import value\n',
    SECOND: 'value = "seed"\n',
})


@dataclass(frozen=True, slots=True, kw_only=True)
class Edit:
    subject: str
    paths: Sequence[str] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Scenario:
    seed: Mapping[str, str] = MappingProxyType({})
    past: Sequence[Edit] = ()
    later: Sequence[Edit] = ()


# Three commits change a, b and c; three more change c, d and e. Only a imports b.
ABC = Edit(subject='base', paths=(FIRST, SECOND, THIRD))
CDE = Edit(subject='base', paths=(THIRD, FOURTH, FIFTH))
FIRST_TWO = Edit(subject='base', paths=(FIRST, SECOND))
# A feature commit that is no fix, then three fixes: b 1, c 3, d 1, e 2 and a 0.
NUMBERED = Scenario(
    seed=SEED,
    past=(ABC, ABC, ABC, CDE, CDE, CDE),
    later=(
        Edit(subject='extend a', paths=(FIRST,)),
        Edit(subject='fix: crash', paths=(SECOND, THIRD, FOURTH, FIFTH)),
        Edit(subject='fix: crash again', paths=(THIRD, FIFTH)),
        Edit(subject='fix: crash once more', paths=(THIRD,)),
    ),
)
QUIET = Scenario(seed=QUIET_SEED, past=(FIRST_TWO, FIRST_TWO, FIRST_TWO))


@dataclass(frozen=True, slots=True, kw_only=True)
class DemoClones:
    clones: Path
    study: CouplingStudy
    measured: str
    counted_until: str


def commit_edit(repository: ScratchRepository, edit: Edit) -> None:
    marker = repository.read_head()
    texts = {path: repository.root.joinpath(path).read_text() for path in edit.paths}
    repository.write_files({path: f'{text}# {marker}\n' for path, text in texts.items()})
    repository.runner.run('git', 'add', '-A')
    repository.runner.run('git', *IDENTITY, 'commit', '-qm', edit.subject)


def build_clones(tmp_path: Path, scenario: Scenario) -> DemoClones:
    root = tmp_path.joinpath(DEMO_NAME)
    root.mkdir()
    repository = ScratchRepository(root=root)
    repository.create(scenario.seed)
    first = repository.read_head()
    for edit in scenario.past:
        commit_edit(repository, edit)

    measured = repository.read_head()
    for edit in scenario.later:
        commit_edit(repository, edit)

    counted_until = repository.read_head()
    package = StudyPackage(
        name=DEMO_NAME,
        folder=PurePosixPath(ROOT),
        measured=measured,
        counted_until=counted_until,
    )
    study = CouplingStudy(deciding=(CouplingPackage(package=package, first_commit=first),))
    return DemoClones(clones=tmp_path, study=study, measured=measured, counted_until=counted_until)


@pytest.fixture
def numbered_clones(tmp_path: Path) -> DemoClones:
    return build_clones(tmp_path, NUMBERED)


@pytest.fixture
def quiet_clones(tmp_path: Path) -> DemoClones:
    return build_clones(tmp_path, QUIET)


def print_report(clones: DemoClones, capsys: pytest.CaptureFixture[str]) -> str:
    code = main((str(clones.clones),), clones.study)
    printed = capsys.readouterr()
    assert code == EXIT_OK
    assert not printed.err
    return printed.out


def find_row(report: str, prefix: str) -> str:
    return next(line for line in report.splitlines() if line.startswith(prefix))


class TestPrintedNumbers:
    """Hand work. Files a to e have 3, 3, 6, 3 and 3 past commits. Their partners are
    a: b (imported) and c; b: a (imported) and c; c: a, b, d, e; d: c, e; e: c, d.
    So hidden partners are 1, 1, 4, 2, 2 and visible partners 1, 1, 0, 0, 0.
    Later fixes are 0, 1, 3, 1, 2. Rank scores (ties share the mean rank) give
    hidden partners 8 / sqrt(9 * 9.5) = 0.865, visible partners -6.25 / sqrt(7.5 * 9.5) = -0.740
    and past commits 5 / sqrt(5 * 9.5) = 0.725.
    """

    def test_the_hidden_partners_score_against_later_fixes(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)

        assert find_row(report, f'| {DEMO_NAME} | hidden partners | ').startswith(
            f'| {DEMO_NAME} | hidden partners | 5 | 0.865 | '
        )

    def test_the_visible_partners_score_against_later_fixes(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)

        assert find_row(report, f'| {DEMO_NAME} | visible partners | ').startswith(
            f'| {DEMO_NAME} | visible partners | 5 | -0.740 | '
        )

    def test_the_past_commits_score_against_later_fixes(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)

        assert find_row(report, f'| {DEMO_NAME} | past commits | ').startswith(
            f'| {DEMO_NAME} | past commits | 5 | 0.725 | '
        )

    def test_the_package_row_names_both_commits_beside_its_counts(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)
        row = find_row(report, f'| {DEMO_NAME} | `{ROOT}` | ')

        assert numbered_clones.measured != numbered_clones.counted_until
        assert row.startswith(
            f'| {DEMO_NAME} | `{ROOT}` | `{numbered_clones.measured}` | '
            f'`{numbered_clones.counted_until}` | 6 | 5 | 4 | '
        )

    def test_the_pairs_are_counted_up_to_the_measured_commit(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)
        _, _, pairs = report.partition('## Hidden pairs')

        assert (
            f'The 5 hidden pairs of {DEMO_NAME} that share the most commits up to '
            f'`{numbered_clones.measured}`, ties broken by path.'
        ) in pairs

    def test_the_listed_pairs_leave_out_the_imported_pair(
        self, numbered_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(numbered_clones, capsys)
        _, _, pairs = report.partition('## Hidden pairs')

        assert f'| `{FIRST}` | `{THIRD}` | 3 | no |' in pairs
        assert f'| `{FOURTH}` | `{FIFTH}` | 3 | no |' in pairs
        assert f'| `{FIRST}` | `{SECOND}` |' not in pairs

    def test_a_package_without_a_hidden_pair_says_so_with_no_table(
        self, quiet_clones: DemoClones, capsys: pytest.CaptureFixture[str]
    ) -> None:
        report = print_report(quiet_clones, capsys)
        _, _, pairs = report.partition('## Hidden pairs')

        assert f'{DEMO_NAME} has no hidden pair up to `{quiet_clones.measured}`.' in pairs
        assert 'First module' not in pairs

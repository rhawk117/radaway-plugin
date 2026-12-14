"""A commit unpacks from a clone whatever is checked out there, and the clone stays as it was."""

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import pytest
from radaway_placement.errors import CloneLacksCommitError, CloneUnreadableError
from radaway_placement.store import Snapshot, unpack_package
from radaway_placement.study import STUDY, StudyPackage
from radaway_testkit.repositories import ScratchRepository

DEMO = StudyPackage(
    name='Demo App',
    folder=PurePosixPath('src/demo'),
    measured='0' * 40,
    counted_until='1' * 40,
)
ABSENT = 'f' * 40
DATA_ROW = re.compile(
    r'^\| (\S+) \| (\S+) \| ([0-9a-f]{40})[^|]*\| ([0-9a-f]{40})[^|]*'
    r'\| (\d+) \| (\d+) \| (\d+) \|$',
    re.MULTILINE,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class TwoCommits:
    first: str
    second: str


@pytest.fixture
def demo_clone(tmp_path: Path) -> ScratchRepository:
    root = tmp_path.joinpath(DEMO.name)
    root.mkdir()
    return ScratchRepository(root=root)


@pytest.fixture
def two_commits(demo_clone: ScratchRepository) -> TwoCommits:
    demo_clone.create({'src/demo/a.py': 'one\n', 'src/demo/sub/b.py': 'bee\n', 'other.py': 'x\n'})
    first = demo_clone.read_head()
    demo_clone.commit_files({'src/demo/a.py': 'one\ntwo\n', 'src/demo/c.py': 'sea\n'})
    return TwoCommits(first=first, second=demo_clone.read_head())


def list_files(folder: Path) -> dict[str, str]:
    files = filter(Path.is_file, folder.rglob('*'))
    return {path.relative_to(folder).as_posix(): path.read_text() for path in files}


def read_readme_packages() -> dict[str, StudyPackage]:
    readme = Path(__file__).parents[3].joinpath('README.md').read_text()
    rows = DATA_ROW.findall(readme)
    return {
        name: StudyPackage(
            name=name,
            folder=PurePosixPath(folder),
            measured=measured,
            counted_until=counted_until,
            subjects_read=int(subjects_read),
            not_a_fix=int(not_a_fix),
            too_vague=int(too_vague),
        )
        for name, folder, measured, counted_until, subjects_read, not_a_fix, too_vague in rows
    }


class TestStudyPackages:
    @pytest.mark.regression
    def test_the_packages_are_the_readme_data_table(self) -> None:
        assert read_readme_packages() == {package.name: package for package in STUDY.packages}


class TestUnpack:
    def test_an_older_commit_unpacks_while_a_newer_one_is_checked_out(
        self, two_commits: TwoCommits, tmp_path: Path
    ) -> None:
        with unpack_package(tmp_path, DEMO, two_commits.first) as folder:
            assert list_files(folder) == {'a.py': 'one\n', 'sub/b.py': 'bee\n'}
            unpacked = folder

        assert not unpacked.exists()

    @pytest.mark.regression
    def test_the_package_is_unpacked_under_its_folder_name(
        self, two_commits: TwoCommits, tmp_path: Path
    ) -> None:
        with unpack_package(tmp_path, DEMO, two_commits.first) as folder:
            assert folder.name == 'demo'

    def test_either_commit_can_be_asked_for(self, two_commits: TwoCommits, tmp_path: Path) -> None:
        with unpack_package(tmp_path, DEMO, two_commits.second) as folder:
            assert list_files(folder) == {
                'a.py': 'one\ntwo\n',
                'sub/b.py': 'bee\n',
                'c.py': 'sea\n',
            }

    def test_the_clone_is_unchanged(
        self, demo_clone: ScratchRepository, two_commits: TwoCommits, tmp_path: Path
    ) -> None:
        head_before = demo_clone.read_head()
        branch_before = demo_clone.runner.run('git', 'branch', '--show-current').out
        status_before = demo_clone.runner.run('git', 'status', '--short').out
        with unpack_package(tmp_path, DEMO, two_commits.first):
            pass

        assert demo_clone.read_head() == head_before
        assert demo_clone.runner.run('git', 'branch', '--show-current').out == branch_before
        assert demo_clone.runner.run('git', 'status', '--short').out == status_before
        assert demo_clone.root.joinpath('src/demo/a.py').read_text() == 'one\ntwo\n'


class TestRefusals:
    @pytest.mark.usefixtures('two_commits')
    def test_a_missing_commit_is_named_by_package_with_its_hash(self, tmp_path: Path) -> None:
        with pytest.raises(CloneLacksCommitError) as raised, unpack_package(tmp_path, DEMO, ABSENT):
            pass

        assert raised.value.package == DEMO.name
        assert raised.value.commit == ABSENT
        assert DEMO.name in str(raised.value)
        assert ABSENT in str(raised.value)

    def test_a_missing_clone_names_the_package(self, tmp_path: Path) -> None:
        with pytest.raises(CloneUnreadableError) as raised, unpack_package(tmp_path, DEMO, ABSENT):
            pass

        assert raised.value.package == DEMO.name

    def test_listing_a_missing_clone_names_the_package(self, tmp_path: Path) -> None:
        snapshot = Snapshot(clone=tmp_path.joinpath(DEMO.name), package=DEMO, commit=ABSENT)
        with pytest.raises(CloneUnreadableError) as raised:
            snapshot.list_paths()

        assert raised.value.package == DEMO.name

    def test_writing_a_missing_clone_names_the_package(self, tmp_path: Path) -> None:
        snapshot = Snapshot(clone=tmp_path.joinpath(DEMO.name), package=DEMO, commit=ABSENT)
        with pytest.raises(CloneUnreadableError) as raised:
            snapshot.write(tmp_path.joinpath('out', 'demo'))

        assert raised.value.package == DEMO.name

"""A commit unpacks from a clone whatever is checked out there, and the clone stays as it was."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import pytest
from radaway_placement.errors import CloneLacksCommitError, CloneUnreadableError
from radaway_placement.store import unpack_package
from radaway_placement.study import STUDY_PACKAGES, StudyPackage
from radaway_testkit.repositories import ScratchRepository

DEMO = StudyPackage(
    name='demo',
    folder=PurePosixPath('src/demo'),
    measured='0' * 40,
    counted_until='1' * 40,
)
COMMIT_LENGTH = 40
ABSENT = 'f' * 40


@dataclass(frozen=True, slots=True, kw_only=True)
class TwoCommits:
    first: str
    second: str


@pytest.fixture
def demo_clone(tmp_path: Path) -> ScratchRepository:
    root = tmp_path.joinpath(DEMO.name)
    root.mkdir()
    return ScratchRepository(root=root)


def read_head(demo_clone: ScratchRepository) -> str:
    return demo_clone.runner.run('git', 'rev-parse', 'HEAD').out.strip()


@pytest.fixture
def two_commits(demo_clone: ScratchRepository) -> TwoCommits:
    demo_clone.create({'src/demo/a.py': 'one\n', 'src/demo/sub/b.py': 'bee\n', 'other.py': 'x\n'})
    first = read_head(demo_clone)
    demo_clone.commit_files({'src/demo/a.py': 'one\ntwo\n', 'src/demo/c.py': 'sea\n'})
    return TwoCommits(first=first, second=read_head(demo_clone))


def list_files(folder: Path) -> dict[str, str]:
    files = filter(Path.is_file, folder.rglob('*'))
    return {path.relative_to(folder).as_posix(): path.read_text() for path in files}


class TestStudyPackages:
    def test_four_packages_in_the_readme_order(self) -> None:
        names = ' '.join(package.name for package in STUDY_PACKAGES)
        assert names == 'superagi dagster prefect conda'

    def test_each_folder_is_the_import_root(self) -> None:
        folders = {package.name: package.folder.as_posix() for package in STUDY_PACKAGES}
        assert folders == {
            'superagi': 'superagi',
            'dagster': 'python_modules/dagster/dagster',
            'prefect': 'src/prefect',
            'conda': 'conda',
        }

    def test_every_commit_has_forty_characters(self) -> None:
        measured = {len(package.measured) for package in STUDY_PACKAGES}
        counted = {len(package.counted_until) for package in STUDY_PACKAGES}
        assert measured | counted == {COMMIT_LENGTH}


class TestUnpack:
    def test_an_older_commit_unpacks_while_a_newer_one_is_checked_out(
        self, two_commits: TwoCommits, tmp_path: Path
    ) -> None:
        with unpack_package(tmp_path, DEMO, two_commits.first) as folder:
            assert folder.name == 'demo'
            assert list_files(folder) == {'a.py': 'one\n', 'sub/b.py': 'bee\n'}
            unpacked = folder

        assert not unpacked.exists()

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
        before = (read_head(demo_clone), demo_clone.runner.run('git', 'status', '--short').out)
        with unpack_package(tmp_path, DEMO, two_commits.first):
            pass

        after = (read_head(demo_clone), demo_clone.runner.run('git', 'status', '--short').out)
        assert after == before
        assert demo_clone.root.joinpath('src/demo/a.py').read_text() == 'one\ntwo\n'


class TestRefusals:
    @pytest.mark.usefixtures('two_commits')
    def test_a_missing_commit_is_named_by_package_with_its_hash(self, tmp_path: Path) -> None:
        with pytest.raises(CloneLacksCommitError) as raised, unpack_package(tmp_path, DEMO, ABSENT):
            pass

        assert raised.value.package == 'demo'
        assert raised.value.commit == ABSENT
        assert 'demo' in str(raised.value)
        assert ABSENT in str(raised.value)

    def test_a_missing_clone_names_the_package(self, tmp_path: Path) -> None:
        with pytest.raises(CloneUnreadableError) as raised, unpack_package(tmp_path, DEMO, ABSENT):
            pass

        assert raised.value.package == 'demo'

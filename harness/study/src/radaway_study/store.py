"""Unpacks one package folder at one commit of a clone, which it only reads."""

import tarfile
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pygit2
from pygit2 import GitError
from radaway_core.measures.history.domain import WHOLE_HISTORY, ReadOptions
from radaway_core.measures.history.store import create_history_reader

from radaway_study.errors import CloneLacksCommitError, CloneUnreadableError

if TYPE_CHECKING:
    from collections.abc import Generator, Sequence

    from radaway_core.measures.history.domain import Commit, CommitRange

    from radaway_study.packages import StudyPackage

ARCHIVE_NAME = 'package.tar'
PYTHON_SUFFIXES = ('.py',)


@dataclass(frozen=True, slots=True, kw_only=True)
class Snapshot:
    clone: Path
    package: StudyPackage
    commit: str

    @contextmanager
    def translate_failures(self) -> Generator[None]:
        try:
            yield
        except (GitError, KeyError) as error:
            raise CloneUnreadableError(
                package=self.package.name, clone=self.clone, detail=str(error)
            ) from error

    def find_commit(self, git: pygit2.Repository) -> pygit2.Commit:
        found = git.get(pygit2.Oid(hex=self.commit))
        if not isinstance(found, pygit2.Commit):
            raise CloneLacksCommitError(package=self.package.name, commit=self.commit)

        return found

    def find_folder(self, git: pygit2.Repository) -> pygit2.Tree | pygit2.Blob:
        return self.find_commit(git).tree[str(self.package.folder)]

    def list_paths(self) -> frozenset[str]:
        with self.translate_failures():
            git = pygit2.Repository(self.clone)
            index = pygit2.Index()
            index.read_tree(self.find_commit(git).tree)
            return frozenset(entry.path for entry in index)

    def write(self, destination: Path) -> None:
        archive_path = destination.parent.joinpath(ARCHIVE_NAME)
        with self.translate_failures():
            git = pygit2.Repository(self.clone)
            with tarfile.open(archive_path, 'w') as archive:
                git.write_archive(self.find_folder(git), archive)

        with tarfile.open(archive_path) as archive:
            archive.extractall(destination, filter='data')


@contextmanager
def unpack_package(clones: Path, package: StudyPackage, commit: str) -> Generator[Path]:
    snapshot = Snapshot(clone=clones.joinpath(package.name), package=package, commit=commit)
    with tempfile.TemporaryDirectory(prefix='radaway-study-') as folder:
        unpacked = Path(folder).joinpath(package.folder.name)
        snapshot.write(unpacked)
        yield unpacked


def list_repository_files(clones: Path, package: StudyPackage, commit: str) -> frozenset[str]:
    snapshot = Snapshot(clone=clones.joinpath(package.name), package=package, commit=commit)
    return snapshot.list_paths()


def read_commits(clone: Path, span: CommitRange) -> Sequence[Commit]:
    options = ReadOptions(follow_renames=True, span=span)
    reader = create_history_reader(clone, PYTHON_SUFFIXES, options)
    return reader.read_history(WHOLE_HISTORY).commits

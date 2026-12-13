"""Unpacks one package folder at one commit of a clone, which it only reads."""

import tarfile
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pygit2
from pygit2 import GitError

from radaway_placement.errors import CloneLacksCommitError, CloneUnreadableError

if TYPE_CHECKING:
    from collections.abc import Generator

    from radaway_placement.study import StudyPackage

ARCHIVE_NAME = 'package.tar'


@dataclass(frozen=True, slots=True, kw_only=True)
class Snapshot:
    clone: Path
    package: StudyPackage
    commit: str

    def find_folder(self, git: pygit2.Repository) -> pygit2.Tree:
        found = git.get(pygit2.Oid(hex=self.commit))
        if not isinstance(found, pygit2.Commit):
            raise CloneLacksCommitError(package=self.package.name, commit=self.commit)

        return found.tree[str(self.package.folder)]

    def write(self, destination: Path) -> None:
        git = pygit2.Repository(self.clone)
        archive_path = destination.parent.joinpath(ARCHIVE_NAME)
        with tarfile.open(archive_path, 'w') as archive:
            git.write_archive(self.find_folder(git), archive)

        with tarfile.open(archive_path) as archive:
            archive.extractall(destination, filter='data')


@contextmanager
def unpack_package(clones: Path, package: StudyPackage, commit: str) -> Generator[Path]:
    snapshot = Snapshot(clone=clones.joinpath(package.name), package=package, commit=commit)
    with tempfile.TemporaryDirectory(prefix='radaway-placement-') as folder:
        unpacked = Path(folder).joinpath(package.folder.name)
        try:
            snapshot.write(unpacked)
        except (GitError, KeyError) as error:
            raise CloneUnreadableError(
                package=package.name, clone=snapshot.clone, detail=str(error)
            ) from error

        yield unpacked

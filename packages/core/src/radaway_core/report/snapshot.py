"""The files of the base revision that lie in the judged scopes, unpacked safely into a folder."""

import io
import os
import stat
import tarfile
from contextlib import suppress
from dataclasses import dataclass
from tarfile import AbsoluteLinkError, LinkOutsideDestinationError, TarInfo
from typing import TYPE_CHECKING

from pygit2 import Blob, Index
from pygit2.enums import FileMode

from radaway_core.report.errors import translate_git_errors

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path
    from tarfile import TarFile

    from pygit2 import IndexEntry, Repository, Tree

    from radaway_core.report.paths import ScopedPaths

NO_CONTENT = b''


def extract_member(archive: TarFile, member: TarInfo, target: Path) -> None:
    with suppress(AbsoluteLinkError, LinkOutsideDestinationError):
        archive.extract(member, target, filter='data')


@dataclass(frozen=True, slots=True, kw_only=True)
class SnapshotMember:
    header: TarInfo
    content: bytes = NO_CONTENT

    def write_to(self, archive: TarFile) -> None:
        archive.addfile(self.header, io.BytesIO(self.content))


@dataclass(frozen=True, slots=True, kw_only=True)
class Snapshot:
    git: Repository
    scoped: ScopedPaths
    entries: Sequence[IndexEntry] = ()

    def read_content(self, entry: IndexEntry) -> bytes:
        return self.git[entry.id].peel(Blob).data

    def read_member(self, entry: IndexEntry) -> SnapshotMember:
        header = TarInfo(self.scoped.relate(entry.path))
        if entry.mode is FileMode.COMMIT:
            header.type = tarfile.DIRTYPE
            return SnapshotMember(header=header)

        content = self.read_content(entry)
        if entry.mode is FileMode.LINK:
            header.type = tarfile.SYMTYPE
            header.linkname = os.fsdecode(content)
            return SnapshotMember(header=header)

        header.size = len(content)
        header.mode = stat.S_IMODE(entry.mode)
        return SnapshotMember(header=header, content=content)

    def pack(self, packed: io.BytesIO) -> None:
        with translate_git_errors(self.scoped.root), tarfile.open(fileobj=packed, mode='w') as tar:
            for entry in self.entries:
                self.read_member(entry).write_to(tar)

    def export(self, target: Path) -> None:
        packed = io.BytesIO()
        self.pack(packed)
        packed.seek(0)
        with translate_git_errors(self.scoped.root), tarfile.open(fileobj=packed) as archive:
            for member in archive:
                extract_member(archive, member, target)


def read_snapshot(git: Repository, tree: Tree, scoped: ScopedPaths) -> Snapshot:
    index = Index()
    with translate_git_errors(scoped.root):
        index.read_tree(tree)

    entries = tuple(entry for entry in index if scoped.check_inside(entry.path))
    return Snapshot(git=git, scoped=scoped, entries=entries)

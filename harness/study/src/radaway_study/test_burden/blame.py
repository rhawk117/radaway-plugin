"""Reads files and blame from git, tracing the lines of a later commit back to the measured one."""

import re
from collections import ChainMap
from dataclasses import dataclass, field
from operator import attrgetter
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from pygit2 import Blob, Repository
from pygit2.enums import SortMode
from radaway_core.util.grouping import group_pairs

from radaway_study.outcomes import check_fix_subject

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

    from pygit2 import BlameHunk, Commit, DiffHunk, DiffLine, Oid


TEST_FOLDERS = frozenset({'tests', 'test'})
TEST_FILE = re.compile(r'(test_.*|.*_test|conftest)\.py')
ADDED = '+'
REMOVED = '-'


@dataclass(frozen=True, slots=True, kw_only=True)
class Origin:
    path: str
    line: int


@dataclass(frozen=True, slots=True, kw_only=True)
class FileTrace:
    path: str
    origins: Mapping[int, Origin] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class Fix:
    parent: Commit
    commit: Commit


def map_origins(hunk: BlameHunk) -> dict[int, Origin]:
    final_lines = range(
        hunk.final_start_line_number, hunk.final_start_line_number + hunk.lines_in_hunk
    )
    shift = hunk.orig_start_line_number - hunk.final_start_line_number
    return {line: Origin(path=str(hunk.orig_path), line=line + shift) for line in final_lines}


@dataclass(frozen=True, slots=True, kw_only=True)
class History:
    repo: Repository
    measured: Oid

    @classmethod
    def open(cls, clone: Path, measured: str) -> History:
        repo = Repository(str(clone))
        return cls(repo=repo, measured=repo.revparse_single(measured).id)

    def read_source(self, commit: Commit, path: str) -> str | None:
        if path not in commit.tree:
            return None

        blob = self.repo[commit.tree[path].id]
        if not isinstance(blob, Blob):
            return None

        return blob.data.decode(errors='replace')

    def read_patch_id(self, fix: Fix) -> Oid:
        return self.repo.diff(fix.parent, fix.commit).patchid

    def drop_repeats(self, fixes: Iterable[Fix]) -> Sequence[Fix]:
        patched = ((self.read_patch_id(fix), fix) for fix in fixes)
        by_patch = group_pairs(patched)
        oldest = map(pick_oldest, by_patch.values())
        return tuple(oldest)

    def check_traced(self, hunk: BlameHunk) -> bool:
        return hunk.boundary or hunk.final_commit_id == self.measured

    def trace_file(self, path: str, newest: Commit) -> FileTrace:
        if path not in newest.tree:
            return FileTrace(path=path)

        blame = self.repo.blame(path, newest_commit=newest.id, oldest_commit=self.measured)
        traced = tuple(filter(self.check_traced, blame))
        origins = ChainMap(*map(map_origins, traced))
        home = next((str(hunk.orig_path) for hunk in traced), path)
        return FileTrace(path=home, origins=origins)


def check_fix_commit(commit: Commit) -> bool:
    subject, _, _ = commit.message.partition('\n')
    return len(commit.parents) == 1 and check_fix_subject(subject)


def make_fix(commit: Commit) -> Fix:
    return Fix(parent=commit.parents[0], commit=commit)


def list_fixes(history: History, counted_until: str) -> Iterator[Fix]:
    tip = history.repo.revparse_single(counted_until).id
    walker = history.repo.walk(tip, SortMode.TOPOLOGICAL | SortMode.REVERSE)
    walker.hide(history.measured)
    return map(make_fix, filter(check_fix_commit, walker))


def pick_oldest(repeats: Iterable[Fix]) -> Fix:
    by_hex = sorted(repeats, key=attrgetter('commit.id'))
    return min(by_hex, key=attrgetter('commit.commit_time'))


def list_lines(hunks: Iterable[DiffHunk], origin: str) -> Iterator[DiffLine]:
    for hunk in hunks:
        yield from (line for line in hunk.lines if line.origin == origin)


def count_changed(stats: Sequence[int]) -> int:
    _, added, removed = stats
    return added + removed


def check_source_path(path: str) -> bool:
    pure = PurePosixPath(path)
    in_tests = bool(TEST_FOLDERS.intersection(pure.parent.parts))
    is_test_file = TEST_FILE.fullmatch(pure.name) is not None
    return pure.suffix == '.py' and not in_tests and not is_test_file

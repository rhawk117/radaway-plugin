"""Walks the commits behind HEAD, or the commits between two commits.

Reads each commit's subject, the lines it changed in the files that matched and its renames.
"""

import itertools
import operator
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygit2
from pygit2 import GitError
from pygit2.enums import DeltaStatus, DiffFind, SortMode

from radaway_core.measures.history.domain import Commit, History, ReadOptions, Rename
from radaway_core.measures.history.errors import EmptyHistoryError, HistoryUnreadableError
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from pathlib import Path

NAME_KEY = operator.attrgetter('name')
LINES_PART = operator.attrgetter('lines')
TREE_PART = operator.attrgetter('tree')


@dataclass(frozen=True, slots=True, kw_only=True)
class FileChange:
    diff: pygit2.Diff
    position: int
    delta: pygit2.DiffDelta

    @property
    def name(self) -> str:
        return self.delta.new_file.raw_path.decode('utf-8', errors='replace')

    @property
    def lines(self) -> int:
        patch = self.diff[self.position]
        if patch is None:
            return 0

        _, added, removed = patch.line_stats
        return added + removed


def check_unmerged(parents: Sequence[pygit2.Oid]) -> bool:
    return len(parents) <= 1


def compare_with_parent(commit: pygit2.Commit) -> pygit2.Diff:
    before = map(TREE_PART, commit.parents)
    return commit.tree.diff_to_tree(*before, swap=True)


def list_file_changes(diff: pygit2.Diff) -> Iterable[FileChange]:
    return (
        FileChange(diff=diff, position=position, delta=delta)
        for position, delta in enumerate(diff.deltas)
    )


def read_rename(change: FileChange) -> Rename:
    delta = change.delta
    old = delta.old_file.raw_path.decode('utf-8', errors='replace')
    return Rename(old=old, new=change.name, lines=change.lines)


@dataclass(frozen=True, slots=True, kw_only=True)
class CommitDiff:
    commit: pygit2.Commit
    diff: pygit2.Diff

    @property
    def has_changes(self) -> bool:
        return len(self.diff) > 0

    @property
    def subject(self) -> str:
        message = self.commit.raw_message.decode('utf-8', errors='replace')
        subject, _, _ = message.partition('\n')
        return subject

    def find_renames(self) -> Iterable[Rename]:
        diff = compare_with_parent(self.commit)
        diff.find_similar(DiffFind.FIND_RENAMES)
        renamed = (
            change
            for change in list_file_changes(diff)
            if change.delta.status == DeltaStatus.RENAMED
        )
        return map(read_rename, renamed)


@dataclass(frozen=True, slots=True, kw_only=True)
class HistoryReader:
    repository: Path
    suffixes: tuple[str, ...]
    options: ReadOptions = field(default_factory=ReadOptions)

    def check_tracked(self, change: FileChange) -> bool:
        return self.check_name(change.name)

    def check_name(self, name: str) -> bool:
        return not self.suffixes or name.endswith(self.suffixes)

    def list_changes(self, diff: pygit2.Diff) -> Iterable[FileChange]:
        return filter(self.check_tracked, list_file_changes(diff))

    def list_renames(self, found: CommitDiff) -> Sequence[Rename]:
        if not self.options.follow_renames:
            return ()

        tracked = (rename for rename in found.find_renames() if self.check_name(rename.new))
        return tuple(tracked)

    def read_commit(self, found: CommitDiff) -> Commit:
        grouped = group_by(self.list_changes(found.diff), NAME_KEY)
        totals = {name: sum(map(LINES_PART, changes)) for name, changes in grouped.items()}
        return Commit(
            files=tuple(grouped),
            lines=Counter(totals),
            subject=found.subject,
            renames=self.list_renames(found),
        )

    def start_walk(self, git: pygit2.Repository) -> pygit2.Walker:
        if self.options.span is None:
            if git.head_is_unborn:
                raise EmptyHistoryError(repository=self.repository)

            return git.walk(git.head.target)

        walker = git.walk(pygit2.Oid(hex=self.options.span.tip))
        walker.hide(pygit2.Oid(hex=self.options.span.base))
        walker.sort(SortMode.TOPOLOGICAL)
        return walker

    def walk_diffs(self, git: pygit2.Repository, commits: int) -> Iterable[CommitDiff]:
        walked = self.start_walk(git)
        unmerged = (commit for commit in walked if check_unmerged(commit.parent_ids))
        limit = commits if commits >= 0 else None
        found = (
            CommitDiff(commit=commit, diff=compare_with_parent(commit))
            for commit in itertools.islice(unmerged, limit)
        )
        return filter(operator.attrgetter('has_changes'), found)

    def read_history(self, commits: int) -> History:
        try:
            diffs = self.walk_diffs(pygit2.Repository(self.repository), commits)
            read = tuple(map(self.read_commit, diffs))
        except GitError as error:
            raise HistoryUnreadableError(repository=self.repository, detail=str(error)) from error

        return History(commits=read)


def create_history_reader(
    repository: Path,
    suffixes: Sequence[str],
    options: ReadOptions | None = None,
) -> HistoryReader:
    options = options or ReadOptions()
    return HistoryReader(repository=repository, suffixes=tuple(suffixes), options=options)

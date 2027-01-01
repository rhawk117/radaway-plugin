"""What git says about the change under judgement, and the base tree it is judged against."""

import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pygit2
from pygit2 import GitError, Tree

from radaway_core.report.domain import Revision
from radaway_core.report.errors import (
    BareRepositoryError,
    UnknownRevisionError,
    translate_git_errors,
)
from radaway_core.report.paths import ScopedPaths
from radaway_core.report.snapshot import read_snapshot
from radaway_core.report.spans import read_lines
from radaway_core.report.worktree import Worktree

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.report.snapshot import Snapshot
    from radaway_core.report.spans import LineSpan

EXCLUDED = frozenset(('.radaway/', '.claude/radaway/local/'))
HEAD_REVISION = 'HEAD'
DETACHED_BRANCH = 'detached'
PYTHON_SUFFIX = '.py'
LINE_BREAK = '\n'
COMMON_DIRECTORY_FILE = 'commondir'


def locate_common_directory(git_directory: Path) -> Path:
    pointer = git_directory.joinpath(COMMON_DIRECTORY_FILE)
    try:
        located = pointer.read_text(encoding='utf-8')
    except FileNotFoundError:
        return git_directory

    return git_directory.joinpath(located.strip())


@dataclass(frozen=True, slots=True, kw_only=True)
class ResolvedRevision:
    short_id: str
    tree: Tree


@dataclass(frozen=True, slots=True, kw_only=True)
class Repository:
    root: Path
    git: pygit2.Repository
    worktree: Worktree

    def create_scope(self, scopes: Sequence[str]) -> ScopedPaths:
        located = frozenset(map(self.root.joinpath, scopes))
        return ScopedPaths(worktree=self.worktree.folder, root=self.root, scopes=located)

    def resolve_revision(self, revision: str) -> ResolvedRevision:
        try:
            found = self.git.revparse_single(revision)
            return ResolvedRevision(short_id=found.short_id, tree=found.peel(Tree))
        except GitError as error:
            raise UnknownRevisionError(root=self.root, revision=revision) from error

    def read_branch(self) -> str:
        if self.git.head_is_detached:
            return DETACHED_BRANCH

        return self.git.head.shorthand

    def read_revision(self, base: str) -> Revision:
        return Revision(
            repo=str(self.root),
            base=self.resolve_revision(base).short_id,
            head=self.resolve_revision(HEAD_REVISION).short_id,
            branch=self.read_branch(),
        )

    def list_changed(self, base: str, scopes: Sequence[str]) -> Sequence[str]:
        scoped = self.create_scope(scopes)
        tree = self.resolve_revision(base).tree
        with translate_git_errors(self.root):
            tracked = self.worktree.list_tracked(tree, scoped)
            untracked = self.worktree.list_untracked(scoped)

        changed = set(tracked).union(untracked)
        python = (path for path in changed if path.endswith(PYTHON_SUFFIX))
        return sorted(path for path in python if self.root.joinpath(path).is_file())

    def read_hunks(self, base: str, files: Sequence[str]) -> dict[str, Sequence[LineSpan]]:
        tree = self.resolve_revision(base).tree
        with translate_git_errors(self.root):
            return self.worktree.read_hunks(tree, self.create_scope(files))

    def open_snapshot(self, base: str, scopes: Sequence[str]) -> Snapshot:
        return read_snapshot(self.git, self.resolve_revision(base).tree, self.create_scope(scopes))

    def register_exclusion(self) -> None:
        exclude = locate_common_directory(Path(self.git.path)).joinpath('info', 'exclude')
        lines = read_lines(exclude)
        if not (missing := sorted(EXCLUDED.difference(lines))):
            return

        exclude.parent.mkdir(parents=True, exist_ok=True)
        content = LINE_BREAK.join(itertools.chain(lines, missing))
        exclude.write_text(content + LINE_BREAK, encoding='utf-8')


def open_repository(root: Path) -> Repository:
    located = root.resolve()
    with translate_git_errors(located):
        git = pygit2.Repository(located)

    if git.is_bare:
        raise BareRepositoryError(root=located)

    return Repository(root=located, git=git, worktree=Worktree(git=git))

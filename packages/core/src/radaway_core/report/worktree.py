"""How the files on disk differ from a base revision: the paths that changed and their lines."""

from collections import ChainMap
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pygit2.enums import DeltaStatus, DiffOption

from radaway_core.report.spans import list_file_spans, read_span

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from pygit2 import Diff, Patch, Repository, Tree

    from radaway_core.report.paths import ScopedPaths
    from radaway_core.report.spans import LineSpan

DIFF_OPTIONS = DiffOption.INDENT_HEURISTIC
UNTRACKED_OPTIONS = DiffOption.INCLUDE_UNTRACKED | DiffOption.RECURSE_UNTRACKED_DIRS


def select_patches(compared: Diff, scoped: ScopedPaths) -> Iterator[Patch]:
    kept = (
        compared[position]
        for position, delta in enumerate(compared.deltas)
        if delta.status is not DeltaStatus.DELETED and scoped.check_inside(delta.new_file.path)
    )
    return filter(None, kept)


def read_patch_spans(patch: Patch, scoped: ScopedPaths) -> Sequence[LineSpan]:
    if scoped.check_inside(patch.delta.old_file.path) or not patch.delta.new_file.size:
        return tuple(map(read_span, patch.hunks))

    return list_file_spans(scoped.worktree.joinpath(patch.delta.new_file.path))


def read_diff_hunks(compared: Diff, scoped: ScopedPaths) -> dict[str, Sequence[LineSpan]]:
    return {
        scoped.relate(patch.delta.new_file.path): spans
        for patch in select_patches(compared, scoped)
        if (spans := read_patch_spans(patch, scoped))
    }


@dataclass(frozen=True, slots=True, kw_only=True)
class Worktree:
    git: Repository

    @property
    def folder(self) -> Path:
        return Path(self.git.workdir)

    def compare_index(self) -> Diff:
        return self.git.diff(flags=DIFF_OPTIONS, context_lines=0)

    def compare_tracked(self, base: Tree) -> Diff:
        compared = base.diff_to_index(self.git.index, DIFF_OPTIONS, 0)
        compared.merge(self.compare_index())
        compared.find_similar()
        return compared

    def list_tracked(self, base: Tree, scoped: ScopedPaths) -> Sequence[str]:
        deltas = self.compare_tracked(base).deltas
        return scoped.select(delta.new_file.path for delta in deltas)

    def list_untracked(self, scoped: ScopedPaths) -> Sequence[str]:
        deltas = self.git.diff(flags=UNTRACKED_OPTIONS).deltas
        paths = (delta.new_file.path for delta in deltas if delta.status is DeltaStatus.UNTRACKED)
        return scoped.select(path for path in paths if self.folder.joinpath(path).is_file())

    def read_hunks(self, base: Tree, scoped: ScopedPaths) -> dict[str, Sequence[LineSpan]]:
        paths = self.list_untracked(scoped)
        untracked = {path: list_file_spans(scoped.root.joinpath(path)) for path in paths}
        tracked = read_diff_hunks(self.compare_tracked(base), scoped)
        on_disk = read_diff_hunks(base.diff_to_workdir(DIFF_OPTIONS, 0), scoped)
        return dict(ChainMap(untracked, tracked, on_disk))

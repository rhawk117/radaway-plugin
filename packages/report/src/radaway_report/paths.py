"""Which paths of a git worktree lie in the judged scopes, named from the folder that was opened."""

import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from os import PathLike
    from pathlib import Path

type TrackedPath = str | PathLike[str]


def decode_path(path: TrackedPath) -> str:
    return os.fsencode(path).decode('utf-8', errors='replace')


@dataclass(frozen=True, slots=True, kw_only=True)
class ScopedPaths:
    worktree: Path
    root: Path
    scopes: frozenset[Path] = field(default_factory=frozenset)

    def check_inside(self, path: TrackedPath) -> bool:
        located = self.worktree.joinpath(path)
        return located in self.scopes or not self.scopes.isdisjoint(located.parents)

    def relate(self, path: TrackedPath) -> str:
        located = self.worktree.joinpath(decode_path(path))
        return located.relative_to(self.root).as_posix()

    def select(self, paths: Iterable[TrackedPath]) -> Sequence[str]:
        inside = filter(self.check_inside, paths)
        return tuple(map(self.relate, inside))

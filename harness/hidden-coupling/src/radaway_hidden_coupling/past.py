"""The past commits of each measured file and the files it changed together with.

Commits are walked newest to oldest, so a file is followed back through its renames.
"""

import itertools
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_history.domain import WHOLE_HISTORY, ReadOptions
from radaway_history.store import create_history_reader

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from radaway_history.domain import Commit, CommitRange, Rename

PAIR_SIZE = 2
SUFFIXES = ('.py',)


@dataclass(slots=True, kw_only=True, frozen=True)
class PartnerOptions:
    min_together: int = 3
    widest_commit: int = 12


@dataclass(slots=True, kw_only=True, frozen=True)
class Past:
    commits: Mapping[str, int] = field(default_factory=dict)
    shared: Mapping[str, Mapping[str, int]] = field(default_factory=dict)


@dataclass(slots=True, kw_only=True, frozen=True)
class Changes:
    touched: frozenset[str] = frozenset()
    width: int = 0


def list_held_names(commit: Commit) -> frozenset[str]:
    olds = {rename.old for rename in commit.renames}
    news = {rename.new for rename in commit.renames}
    return frozenset(commit.files).difference(olds.difference(news))


def list_changed_names(commit: Commit) -> frozenset[str]:
    olds = {rename.old for rename in commit.renames}
    news = {rename.new for rename in commit.renames}
    edited = {rename.new for rename in commit.renames if rename.lines}
    unchanged = news.difference(edited)
    gone = olds.difference(news).union(unchanged)
    return frozenset(commit.files).difference(gone)


@dataclass(slots=True, kw_only=True, frozen=True)
class Lineage:
    names: dict[str, str] = field(default_factory=dict)

    def read_changes(self, commit: Commit) -> Changes:
        changed = list_changed_names(commit)
        touched = frozenset(self.names[name] for name in changed if name in self.names)
        width = len(list_held_names(commit))
        return Changes(touched=touched, width=width)

    def follow(self, renames: Iterable[Rename]) -> None:
        renames = tuple(renames)
        origins = {
            rename.old: self.names[rename.new] for rename in renames if rename.new in self.names
        }
        for rename in renames:
            self.names.pop(rename.new, None)
            self.names.pop(rename.old, None)

        self.names.update(origins)


def pick_partners(
    pairs: Mapping[tuple[str, str], int], min_together: int
) -> dict[str, dict[str, int]]:
    frequent = {pair: together for pair, together in pairs.items() if together >= min_together}
    shared = defaultdict[str, dict[str, int]](dict)
    for (first, second), together in frequent.items():
        shared[first][second] = together
        shared[second][first] = together

    return dict(shared)


def tally_past(
    commits: Sequence[Commit], paths: Iterable[str], options: PartnerOptions | None = None
) -> Past:
    options = options or PartnerOptions()
    measured = tuple(paths)
    lineage = Lineage(names={path: path for path in measured})
    touches = Counter(dict.fromkeys(measured, 0))
    pairs = Counter[tuple[str, str]]()
    for commit in commits:
        changes = lineage.read_changes(commit)
        touches.update(changes.touched)
        if changes.width <= options.widest_commit:
            ordered = sorted(changes.touched)
            pairs.update(itertools.combinations(ordered, PAIR_SIZE))

        lineage.follow(commit.renames)

    return Past(commits=dict(touches), shared=pick_partners(pairs, options.min_together))


def read_past(clone: Path, span: CommitRange, paths: Iterable[str]) -> Past:
    options = ReadOptions(follow_renames=True, span=span)
    reader = create_history_reader(clone, SUFFIXES, options)
    return tally_past(reader.read_history(WHOLE_HISTORY).commits, paths)

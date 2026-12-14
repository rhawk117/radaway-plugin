"""Later fixes and later churn per measured file, following renames through the commits read."""

import itertools
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from radaway_history.domain import Commit, Rename

FIX_WORDS = (
    'fix',
    'fixes',
    'fixed',
    'fixing',
    'bug',
    'bugs',
    'bugfix',
    'bugfixes',
    'revert',
    'reverts',
    'reverted',
)
EXCLUDED_WORDS = (
    'test',
    'tests',
    'testing',
    'flake',
    'flakes',
    'flaky',
    'doc',
    'docs',
    'docstring',
    'docstrings',
    'comment',
    'comments',
    'typo',
    'typos',
    'lint',
    'linting',
    'ruff',
    'pyright',
    'mypy',
    'ty',
    'typing',
    'types',
    r'type\s+hints?',
)
FIX_ALTERNATIVES = '|'.join(FIX_WORDS)
EXCLUDED_ALTERNATIVES = '|'.join(EXCLUDED_WORDS)
FIX_PATTERN = re.compile(rf'(?<![\w-])(?:{FIX_ALTERNATIVES})(?!\w)', re.IGNORECASE)
EXCLUDED_PATTERN = re.compile(rf'\b(?:{EXCLUDED_ALTERNATIVES})\b', re.IGNORECASE)


@dataclass(frozen=True, slots=True, kw_only=True)
class FileOutcome:
    fixes: int
    churn: int
    last_name: str


def check_fix_subject(subject: str) -> bool:
    labelled = FIX_PATTERN.search(subject) is not None
    excluded = EXCLUDED_PATTERN.search(subject) is not None
    return labelled and not excluded


def read_renamed_names(renames: Iterable[Rename]) -> set[str]:
    pairs = ((rename.old, rename.new) for rename in renames)
    return set(itertools.chain.from_iterable(pairs))


@dataclass(slots=True, kw_only=True, frozen=True)
class OutcomeTally:
    names: dict[str, str] = field(default_factory=dict)
    last_names: dict[str, str] = field(default_factory=dict)
    fixes: Counter[str] = field(default_factory=Counter)
    churn: Counter[str] = field(default_factory=Counter)

    def check_known(self, rename: Rename) -> bool:
        return rename.old in self.names

    def track_renames(self, commit: Commit) -> None:
        known = tuple(filter(self.check_known, commit.renames))
        origins = {rename.new: self.names[rename.old] for rename in known}
        for rename in known:
            self.names.pop(rename.old, None)

        self.names.update(origins)
        for name, path in origins.items():
            self.last_names[path] = name

    def sum_lines(self, commit: Commit) -> Counter[str]:
        renamed = read_renamed_names(commit.renames)
        edits = {name: lines for name, lines in commit.lines.items() if name not in renamed}
        moves = {rename.old: rename.lines for rename in commit.renames}
        merged = {**edits, **moves}
        known = {name: lines for name, lines in merged.items() if name in self.names}
        return Counter(known)

    def count_lines(self, commit: Commit) -> None:
        for name, lines in self.sum_lines(commit).items():
            self.churn[self.names[name]] += lines

    def find_touched(self, commit: Commit) -> set[str]:
        renamed = read_renamed_names(commit.renames)
        edited = (name for name in commit.files if name not in renamed)
        moved = (rename.old for rename in commit.renames if rename.lines)
        changed = itertools.chain(edited, moved)
        return {self.names[name] for name in changed if name in self.names}

    def record(self, commit: Commit) -> None:
        touched = self.find_touched(commit)
        self.count_lines(commit)
        self.track_renames(commit)
        if check_fix_subject(commit.subject):
            self.fixes.update(touched)

    def build_outcome(self, path: str) -> FileOutcome:
        return FileOutcome(
            fixes=self.fixes[path], churn=self.churn[path], last_name=self.last_names[path]
        )


def count_outcomes(commits: Sequence[Commit], paths: Iterable[str]) -> dict[str, FileOutcome]:
    measured = tuple(paths)
    identity = {path: path for path in measured}
    tally = OutcomeTally(names=dict(identity), last_names=dict(identity))
    for commit in reversed(commits):
        tally.record(commit)
    return {path: tally.build_outcome(path) for path in measured}

"""Reads `git log --numstat` and turns it into commits of the files that matched."""

import operator
import os
import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.grouping import group_by
from radaway_core.util import check_exit_succeeded

from radaway_history.domain import Commit, History
from radaway_history.errors import GitLogError, GitMissingError

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

COMMIT_MARK = '@@commit'
COLUMN_SEPARATOR = '\t'
NUMSTAT_SPLITS = 2
NAME_KEY = operator.attrgetter('name')
LINES_PART = operator.attrgetter('lines')


@dataclass(frozen=True, slots=True, kw_only=True)
class FileChange:
    name: str
    lines: int


def run_git(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, 'LC_ALL': 'C'}
    return subprocess.run(command, capture_output=True, text=True, check=False, env=environment)  # noqa: S603  the command is git's resolved path with fixed arguments and the repository as data


def split_commits(log: str) -> Iterator[list[str]]:
    blocks = (
        [row for row in block.splitlines() if row.strip()] for block in log.split(COMMIT_MARK)
    )
    return filter(None, blocks)


def count_changed_lines(added: str, removed: str) -> int:
    if not (added.isdigit() and removed.isdigit()):
        return 0

    return int(added) + int(removed)


def read_change(row: str) -> FileChange:
    added, removed, name = row.split(COLUMN_SEPARATOR, NUMSTAT_SPLITS)
    return FileChange(name=name, lines=count_changed_lines(added, removed))


@dataclass(frozen=True, slots=True, kw_only=True)
class HistoryReader:
    git: str
    repository: Path
    suffixes: tuple[str, ...]

    def read_log(self, commits: int) -> str:
        command = [self.git, '-C', str(self.repository), 'log', '--no-merges', '--no-renames']
        command.extend((f'-n{commits}', f'--format=tformat:{COMMIT_MARK}', '--numstat'))
        finished = run_git(command)
        if not check_exit_succeeded(finished.returncode):
            raise GitLogError(repository=self.repository, detail=finished.stderr.strip())

        return finished.stdout

    def check_tracked(self, change: FileChange) -> bool:
        return not self.suffixes or change.name.endswith(self.suffixes)

    def read_commit(self, rows: Iterable[str]) -> Commit:
        changes = filter(self.check_tracked, map(read_change, rows))
        grouped = group_by(changes, NAME_KEY)
        totals = {name: sum(map(LINES_PART, found)) for name, found in grouped.items()}
        return Commit(files=tuple(grouped), lines=Counter(totals))

    def read_history(self, commits: int) -> History:
        blocks = split_commits(self.read_log(commits))
        parsed = tuple(map(self.read_commit, blocks))
        return History(commits=parsed)


def create_history_reader(repository: Path, suffixes: Sequence[str]) -> HistoryReader:
    git = shutil.which('git')
    if git is None:
        raise GitMissingError

    return HistoryReader(git=git, repository=repository, suffixes=tuple(suffixes))

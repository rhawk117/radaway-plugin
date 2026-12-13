"""What git says about the change under judgement, and the base tree it is judged against."""

import io
import itertools
import os
import re
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.util import check_exit_succeeded

from radaway_report.domain import FIRST_LINE, Revision
from radaway_report.errors import GitCommandError, GitMissingError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(?P<start>\d+)(?:,(?P<count>\d+))? @@', re.MULTILINE)
NEW_PATH = re.compile(r'^\+\+\+ b/(?P<path>.+)$', re.MULTILINE)
EXCLUDED = ('.radaway/', '.claude/radaway/local/')
PATH_GROUP = 'path'
HEAD_REVISION = 'HEAD'
DETACHED_BRANCH = 'detached'
PYTHON_SUFFIX = '.py'
DIFF_SEPARATOR = '\ndiff --git '
LINE_BREAK = '\n'


def run_git(command: Sequence[str]) -> subprocess.CompletedProcess[bytes]:
    environment = {**os.environ, 'LC_ALL': 'C'}
    return subprocess.run(command, capture_output=True, check=False, env=environment)  # noqa: S603  the command is git's resolved path with fixed arguments and repository paths as data


@dataclass(frozen=True, slots=True, kw_only=True)
class LineSpan:
    start: int
    end: int

    def check_covers(self, first: int, last: int) -> bool:
        return self.start <= last and first <= self.end


def read_span(found: re.Match[str]) -> LineSpan:
    start = int(found.group('start'))
    count = int(found.group('count') or 1)
    return LineSpan(start=start, end=start + max(count, 1) - 1)


def read_file_hunks(block: str) -> dict[str, Sequence[LineSpan]]:
    path = NEW_PATH.search(block)
    if path is None:
        return {}

    found = HUNK.finditer(block)
    spans = tuple(map(read_span, found))
    return {path.group(PATH_GROUP): spans}


def read_lines(path: Path) -> Sequence[str]:
    try:
        return path.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return ()


def list_file_spans(path: Path) -> Sequence[LineSpan]:
    length = len(read_lines(path))
    return (LineSpan(start=FIRST_LINE, end=max(length, FIRST_LINE)),)


@dataclass(frozen=True, slots=True, kw_only=True)
class Repository:
    root: Path
    git: str

    def run_command(self, arguments: Sequence[str]) -> bytes:
        finished = run_git((self.git, '-C', str(self.root), *arguments))
        if not check_exit_succeeded(finished.returncode):
            detail = finished.stderr.decode('utf-8', errors='replace').strip()
            raise GitCommandError(arguments=arguments, detail=detail)

        return finished.stdout

    def read_output(self, arguments: Sequence[str]) -> str:
        return self.run_command(arguments).decode('utf-8', errors='surrogateescape')

    def read_revision(self, base: str) -> Revision:
        branch = self.read_output(('branch', '--show-current')).strip()
        return Revision(
            repo=str(self.root),
            base=self.read_output(('rev-parse', '--short', base)).strip(),
            head=self.read_output(('rev-parse', '--short', HEAD_REVISION)).strip(),
            branch=branch or DETACHED_BRANCH,
        )

    def list_untracked(self, scopes: Sequence[str]) -> list[str]:
        return self.read_output((
            'ls-files',
            '--others',
            '--exclude-standard',
            '--',
            *scopes,
        )).split()

    def list_changed(self, base: str, scopes: Sequence[str]) -> Sequence[str]:
        tracked = set(self.read_output(('diff', '--name-only', base, '--', *scopes)).split())
        changed = tracked.union(self.list_untracked(scopes))
        python = (path for path in changed if path.endswith(PYTHON_SUFFIX))
        return sorted(path for path in python if self.root.joinpath(path).is_file())

    def list_existing(self, base: str, paths: Sequence[str]) -> Sequence[str]:
        if not paths:
            return ()

        return self.read_output(('ls-tree', '-r', '--name-only', base, '--', *paths)).split()

    def read_hunks(self, base: str, files: Sequence[str]) -> dict[str, Sequence[LineSpan]]:
        diff = self.read_output(('diff', '-U0', base, '--', *files))
        hunks: dict[str, Sequence[LineSpan]] = {}
        for block in diff.split(DIFF_SEPARATOR):
            hunks.update(read_file_hunks(block))
        untracked = self.list_untracked(files)
        spans = {path: list_file_spans(self.root.joinpath(path)) for path in untracked}
        hunks.update(spans)
        return hunks

    def export_tree(self, base: str, scopes: Sequence[str], target: Path) -> None:
        present = tuple(scope for scope in scopes if self.list_existing(base, (scope,)))
        if not present:
            return

        archived = self.run_command(('archive', '--format=tar', base, '--', *present))
        with tarfile.open(fileobj=io.BytesIO(archived)) as archive:
            archive.extractall(target, filter='data')

    def register_exclusion(self) -> None:
        relative = self.read_output(['rev-parse', '--git-path', 'info/exclude']).strip()
        exclude = self.root.joinpath(relative)
        lines = read_lines(exclude)
        missing = tuple(entry for entry in EXCLUDED if entry not in lines)
        if not missing:
            return

        exclude.parent.mkdir(parents=True, exist_ok=True)
        content = LINE_BREAK.join(itertools.chain(lines, missing))
        exclude.write_text(content + LINE_BREAK, encoding='utf-8')


def open_repository(root: Path) -> Repository:
    git = shutil.which('git')
    if git is None:
        raise GitMissingError

    return Repository(root=root.resolve(), git=git)

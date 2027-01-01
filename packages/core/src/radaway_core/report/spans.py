"""The lines of a file that a change covers, read from its hunks or from the whole file."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.report.domain import FIRST_LINE

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from pygit2 import DiffHunk


@dataclass(frozen=True, slots=True, kw_only=True)
class LineSpan:
    start: int
    end: int

    def check_covers(self, first: int, last: int) -> bool:
        return self.start <= last and first <= self.end


def read_span(hunk: DiffHunk) -> LineSpan:
    return LineSpan(start=hunk.new_start, end=hunk.new_start + max(hunk.new_lines, 1) - 1)


def read_lines(path: Path) -> Sequence[str]:
    try:
        return path.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        return ()


def list_file_spans(path: Path) -> Sequence[LineSpan]:
    length = len(read_lines(path))
    return (LineSpan(start=FIRST_LINE, end=max(length, FIRST_LINE)),)

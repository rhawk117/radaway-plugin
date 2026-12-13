"""Counts code lines the same way in every package: not blank, not a comment."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


def check_code_line(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith('#')


def count_code_lines(path: Path) -> int:
    lines = path.read_text(encoding='utf-8').splitlines()
    return sum(map(check_code_line, lines))


def count_files_lines(paths: Iterable[Path]) -> int:
    return sum(map(count_code_lines, paths))

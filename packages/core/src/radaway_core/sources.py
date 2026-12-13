"""Finds the Python files under a folder; a dangling link or a folder named like one is neither."""

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

PYTHON_GLOB = '*.py'


def find_python_files(root: Path) -> Iterator[Path]:
    return filter(Path.is_file, root.rglob(PYTHON_GLOB))

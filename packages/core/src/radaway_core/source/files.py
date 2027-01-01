"""Finds the Python files at a path; a dangling link or a folder named like one is neither."""

import itertools
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

PYTHON_GLOB = '*.py'
PYTHON_SUFFIX = '.py'


def check_python_file(path: Path) -> bool:
    return path.suffix == PYTHON_SUFFIX and path.is_file()


def find_python_files(root: Path) -> Iterator[Path]:
    found = itertools.chain((root,), root.rglob(PYTHON_GLOB))
    return filter(check_python_file, found)


@dataclass(slots=True, kw_only=True, frozen=True)
class SourceRoot:
    path: Path
    base: Path

    def name_file(self, file: Path) -> str:
        return file.relative_to(self.base).as_posix()


def open_source_roots(paths: Sequence[Path]) -> Sequence[SourceRoot]:
    names = {path.name for path in paths}
    if len(names) == len(paths):
        return tuple(SourceRoot(path=path, base=path.parent) for path in paths)

    shared = Path(os.path.commonpath(path.parent for path in paths))
    return tuple(SourceRoot(path=path, base=shared) for path in paths)

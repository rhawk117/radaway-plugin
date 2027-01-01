"""Weighs a package from its roots, optionally only the functions in some of its files."""

from typing import TYPE_CHECKING

from radaway_core.measures.fallout.weigh import build_fallout
from radaway_core.source import load_corpus
from radaway_core.source.files import open_source_roots

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.measures.fallout.weigh import FalloutReport
    from radaway_core.source.files import SourceRoot


def name_scoped_file(path: Path, roots: Sequence[SourceRoot]) -> str:
    resolved = path.resolve()
    owning = next((root for root in roots if resolved.is_relative_to(root.path)), None)
    return owning.name_file(resolved) if owning else resolved.as_posix()


def weigh_package(roots: Sequence[Path], files: Sequence[Path] = ()) -> FalloutReport:
    resolved = tuple(root.resolve() for root in roots)
    opened = open_source_roots(resolved)
    scoped = frozenset(name_scoped_file(path, opened) for path in files)
    fallout = build_fallout(load_corpus(resolved))
    return fallout.build_report(files=scoped)

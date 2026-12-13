"""Weighs a package from its roots, optionally only the functions in some of its files."""

from typing import TYPE_CHECKING

from radaway_radengine.corpus import load_corpus

from radaway_fallout.weigh import build_fallout

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_fallout.weigh import FalloutReport


def relate_file(path: Path, roots: Sequence[Path]) -> str:
    resolved = path.resolve()
    owning = next((root for root in roots if resolved.is_relative_to(root.parent)), None)
    return resolved.relative_to(owning.parent).as_posix() if owning else resolved.as_posix()


def weigh_package(roots: Sequence[Path], files: Sequence[Path] = ()) -> FalloutReport:
    resolved = tuple(root.resolve() for root in roots)
    scoped = frozenset(relate_file(path, resolved) for path in files)
    fallout = build_fallout(load_corpus(resolved))
    return fallout.build_report(files=scoped)

"""What a reading judges and what it counts: every file under the roots, or only the named ones."""

import collections
import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.sources import find_python_files

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from radaway_radengine.corpus import Site


@dataclass(frozen=True, slots=True, kw_only=True)
class Scope:
    roots: Sequence[Path] = ()
    files: frozenset[Path] = frozenset()
    sites: Mapping[str, Path] = field(default_factory=dict)

    def check_counted(self, path: Path) -> bool:
        return not self.files or path in self.files

    def check_site_counted(self, site: Site) -> bool:
        return site.file in self.sites and self.check_counted(self.sites[site.file])

    def pick_counted_site(self, sites: Sequence[Site]) -> Site | None:
        return next(filter(self.check_site_counted, sites), None)

    def list_code_files(self) -> list[Path]:
        found = itertools.chain.from_iterable(map(find_python_files, self.roots))
        scanned = {path.resolve() for path in found}
        return sorted(filter(self.check_counted, scanned))

    def list_files(self) -> list[str]:
        return sorted(map(str, self.files))


def resolve_paths(paths: Iterable[Path]) -> Sequence[Path]:
    return tuple(path.resolve() for path in paths)


def list_outermost(roots: Iterable[Path]) -> Sequence[Path]:
    known = dict.fromkeys(roots)
    return tuple(root for root in known if known.keys().isdisjoint(root.parents))


def map_root_sites(root: Path) -> dict[str, Path]:
    found = find_python_files(root)
    return {path.relative_to(root.parent).as_posix(): path.resolve() for path in found}


def map_sites(roots: Sequence[Path]) -> dict[str, Path]:
    mapped = map(map_root_sites, roots)
    return dict(collections.ChainMap(*mapped))


def build_reading_scope(
    *, packages: Sequence[Path], tests: Sequence[Path], files: Sequence[Path] = ()
) -> Scope:
    resolved = resolve_paths(itertools.chain(packages, tests))
    judged = list_outermost(resolved)
    counted = frozenset(resolve_paths(files))
    return Scope(roots=judged, files=counted, sites=map_sites(judged))

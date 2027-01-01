"""What a reading judges and what it counts: every file at the roots, or only the named ones."""

import collections
import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.source.files import find_python_files, open_source_roots

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from radaway_core.source import Site
    from radaway_core.source.files import SourceRoot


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

    def name_files(self) -> frozenset[str]:
        names = {path: name for name, path in self.sites.items()}
        named = (names.get(path, str(path)) for path in self.files)
        return frozenset(named)


def resolve_paths(paths: Iterable[Path]) -> Sequence[Path]:
    return tuple(path.resolve() for path in paths)


def list_outermost(roots: Iterable[Path]) -> Sequence[Path]:
    known = dict.fromkeys(roots)
    return tuple(root for root in known if known.keys().isdisjoint(root.parents))


def map_root_sites(root: SourceRoot) -> dict[str, Path]:
    found = find_python_files(root.path)
    return {root.name_file(path): path.resolve() for path in found}


def map_sites(roots: Sequence[Path]) -> dict[str, Path]:
    mapped = map(map_root_sites, open_source_roots(roots))
    return dict(collections.ChainMap(*mapped))


def build_reading_scope(paths: Sequence[Path], files: Sequence[Path] = ()) -> Scope:
    judged = list_outermost(resolve_paths(paths))
    counted = frozenset(resolve_paths(files))
    return Scope(roots=judged, files=counted, sites=map_sites(judged))

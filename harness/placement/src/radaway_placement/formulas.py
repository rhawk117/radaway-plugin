"""The three placement formulas for every non-test module of a package."""

from collections import Counter
from dataclasses import dataclass, field
from itertools import chain, product
from operator import attrgetter
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from radaway_core.grouping import group_by

from radaway_placement.folders import find_deepest_common_folder, measure_folder_distance

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from radaway_radengine.corpus.domain import SourceFile

    from radaway_placement.links import Link

IMPORTER = attrgetter('importer')
IMPORTED = attrgetter('imported')

type FolderPair = tuple[PurePosixPath, PurePosixPath]


@dataclass(frozen=True, slots=True, kw_only=True)
class ModulePlacement:
    importers: int = 0
    drift: int | None = None
    move_gain: float | None = None
    outside_share: float | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Layout:
    folders: Mapping[str, PurePosixPath] = field(default_factory=dict)
    candidates: Collection[PurePosixPath] = field(default_factory=tuple)
    distances: Mapping[FolderPair, int] = field(default_factory=dict)
    importers: Mapping[str, Sequence[Link]] = field(default_factory=dict)
    imports: Mapping[str, Sequence[Link]] = field(default_factory=dict)

    def sum_distances(self, candidate: PurePosixPath, counts: Counter[PurePosixPath]) -> int:
        weighted = (self.distances[candidate, folder] * count for folder, count in counts.items())
        return sum(weighted)

    def read_importers(self, module: str) -> list[str]:
        links = self.importers.get(module, ())
        return list(map(IMPORTER, links))

    def read_neighbours(self, module: str) -> list[str]:
        inbound = map(IMPORTER, self.importers.get(module, ()))
        outbound = map(IMPORTED, self.imports.get(module, ()))
        return list(chain(inbound, outbound))

    def count_importer_folders(self, module: str) -> Counter[PurePosixPath]:
        return Counter(self.folders[importer] for importer in self.read_importers(module))

    def measure_drift(self, module: str) -> int | None:
        importers = self.read_importers(module)
        if not importers:
            return None

        first, *others = {self.folders[importer] for importer in importers}
        deepest = find_deepest_common_folder(first, *others)
        return measure_folder_distance(self.folders[module], deepest)

    def measure_move_gain(self, module: str) -> float | None:
        importers = self.read_importers(module)
        if not importers:
            return None

        counts = self.count_importer_folders(module)
        current = self.sum_distances(self.folders[module], counts)
        best = min(self.sum_distances(candidate, counts) for candidate in self.candidates)
        return (current - best) / len(importers)

    def measure_outside_share(self, module: str) -> float | None:
        others = self.read_neighbours(module)
        if not others:
            return None

        own = self.folders[module]
        outside = sum(self.folders[other] != own for other in others)
        return outside / len(others)

    def place(self, module: str) -> ModulePlacement:
        importers = self.read_importers(module)
        return ModulePlacement(
            importers=len(importers),
            drift=self.measure_drift(module),
            move_gain=self.measure_move_gain(module),
            outside_share=self.measure_outside_share(module),
        )


def read_candidate_folders(folders: Collection[PurePosixPath]) -> set[PurePosixPath]:
    first, *others = folders
    root = find_deepest_common_folder(first, *others)
    chains = ((folder, *folder.parents) for folder in folders)
    held = set(chain.from_iterable(chains))
    return {holder for holder in held if holder.is_relative_to(root)}


def check_link_between(link: Link, known: Collection[str]) -> bool:
    if link.importer == link.imported:
        return False

    return link.importer in known and link.imported in known


def measure_folder_pairs(
    candidates: Collection[PurePosixPath], folders: Iterable[PurePosixPath]
) -> dict[FolderPair, int]:
    pairs = product(candidates, set(folders))
    return {pair: measure_folder_distance(*pair) for pair in pairs}


def create_layout(sources: Collection[SourceFile], links: Iterable[Link]) -> Layout:
    folders = {source.module: PurePosixPath(source.path).parent for source in sources}
    kept = frozenset(link for link in links if check_link_between(link, folders))
    module_folders = set(folders.values())
    candidates = read_candidate_folders(module_folders)
    return Layout(
        folders=folders,
        candidates=candidates,
        distances=measure_folder_pairs(candidates, module_folders),
        importers=group_by(kept, IMPORTED),
        imports=group_by(kept, IMPORTER),
    )


def measure_placements(
    sources: Collection[SourceFile], links: Collection[Link]
) -> dict[str, ModulePlacement]:
    if not sources:
        return {}

    layout = create_layout(sources, links)
    return {module: layout.place(module) for module in layout.folders}

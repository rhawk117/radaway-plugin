"""The modules whose importers sit furthest from them, with the folders those importers are in."""

import heapq
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from radaway_radengine.corpus import load_corpus

from radaway_placement.folders import find_deepest_common_folder
from radaway_placement.formulas import create_layout
from radaway_placement.links import read_links
from radaway_placement.store import unpack_package

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from radaway_radengine.corpus.domain import SourceFile

    from radaway_placement.formulas import Layout
    from radaway_placement.study import StudyPackage

LISTING_SIZE = 10


@dataclass(frozen=True, slots=True, kw_only=True)
class ListedModule:
    path: str
    drift: int
    common_folder: str
    importer_folders: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class Listing:
    package: StudyPackage
    modules: Sequence[ListedModule] = ()


@dataclass(frozen=True, order=True, slots=True, kw_only=True)
class ModuleRank:
    negative_drift: int
    path: str


def rank_module(module: ListedModule) -> ModuleRank:
    return ModuleRank(negative_drift=-module.drift, path=module.path)


@dataclass(frozen=True, slots=True, kw_only=True)
class Lister:
    root: PurePosixPath
    layout: Layout
    sources: Sequence[SourceFile] = field(default_factory=tuple)

    def locate(self, corpus_path: PurePosixPath) -> str:
        return self.root.joinpath(corpus_path).as_posix()

    def describe(self, source: SourceFile) -> ListedModule | None:
        drift = self.layout.measure_drift(source.module)
        if drift is None:
            return None

        importers = self.layout.read_importers(source.module)
        counts = Counter(self.layout.folders[importer] for importer in importers)
        common = find_deepest_common_folder(*counts)
        path = self.locate(PurePosixPath(source.path))
        return ListedModule(
            path=path,
            drift=drift,
            common_folder=self.locate(common),
            importer_folders={self.locate(folder): counts[folder] for folder in sorted(counts)},
        )

    def list_modules(self) -> Sequence[ListedModule]:
        found = filter(None, map(self.describe, self.sources))
        return tuple(heapq.nsmallest(LISTING_SIZE, found, key=rank_module))


def build_listing(clones: Path, package: StudyPackage) -> Listing:
    with unpack_package(clones, package, package.counted_until) as folder:
        corpus = load_corpus((folder,))
        sources = corpus.code_files
        if not sources:
            return Listing(package=package)

        folders = {source.module: PurePosixPath(source.path).parent for source in sources}
        layout = create_layout(folders, read_links(corpus))
        lister = Lister(root=package.folder.parent, layout=layout, sources=sources)
        return Listing(package=package, modules=lister.list_modules())

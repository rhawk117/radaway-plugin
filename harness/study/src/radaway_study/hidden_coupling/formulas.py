"""The four hidden coupling formulas and the visible partner count of each measured file."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.util.graphs import AdjacencyEdges, walk_reachable
from radaway_core.util.grouping import group_pairs

from radaway_study.links import Link

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from radaway_study.hidden_coupling.past import Past


@dataclass(slots=True, kw_only=True, frozen=True)
class Coupling:
    past_commits: int
    hidden_partners: int
    visible_partners: int
    hidden_strength: float
    hidden_share: float
    unreachable_partners: int


@dataclass(slots=True, kw_only=True, frozen=True)
class ImportMap:
    direct: Mapping[str, Collection[str]] = field(default_factory=dict)
    reachable: Mapping[str, Collection[str]] = field(default_factory=dict)


def list_reachable_from(path: str, adjacency: Mapping[str, Collection[str]]) -> set[str]:
    reached = walk_reachable((path,), AdjacencyEdges(adjacency=adjacency))
    reached.discard(path)
    return reached


def select_links(links: Iterable[Link], paths: Mapping[str, str]) -> set[Link]:
    return {
        Link(importer=paths[link.importer], imported=paths[link.imported])
        for link in links
        if link.importer in paths and link.imported in paths and link.importer != link.imported
    }


def flip_link(link: Link) -> Link:
    return Link(importer=link.imported, imported=link.importer)


def read_adjacency(links: Iterable[Link]) -> dict[str, Sequence[str]]:
    return group_pairs((link.importer, link.imported) for link in links)


def create_import_map(links: Iterable[Link], paths: Mapping[str, str]) -> ImportMap:
    chosen = select_links(links, paths)
    flipped = set(map(flip_link, chosen))
    importing = read_adjacency(chosen)
    imported_by = read_adjacency(flipped)
    reachable = {
        path: list_reachable_from(path, importing).union(list_reachable_from(path, imported_by))
        for path in set(paths.values())
    }
    direct = read_adjacency(chosen.union(flipped))
    return ImportMap(direct=direct, reachable=reachable)


@dataclass(slots=True, kw_only=True, frozen=True)
class PartnerReading:
    past: Past
    imports: ImportMap
    path: str

    @property
    def partners(self) -> Mapping[str, int]:
        return self.past.shared.get(self.path) or dict[str, int]()

    @property
    def hidden(self) -> dict[str, int]:
        visible = self.imports.direct.get(self.path, ())
        return {
            partner: together
            for partner, together in self.partners.items()
            if partner not in visible
        }

    @property
    def unreachable(self) -> set[str]:
        reachable = self.imports.reachable.get(self.path, ())
        return {partner for partner in self.partners if partner not in reachable}

    @property
    def hidden_strength(self) -> float:
        own = self.past.commits[self.path]
        return sum(self.hidden.values()) / own if own else 0.0

    @property
    def hidden_share(self) -> float:
        return len(self.hidden) / len(self.partners) if self.partners else 0.0

    def measure(self) -> Coupling:
        return Coupling(
            past_commits=self.past.commits[self.path],
            hidden_partners=len(self.hidden),
            visible_partners=len(self.partners) - len(self.hidden),
            hidden_strength=self.hidden_strength,
            hidden_share=self.hidden_share,
            unreachable_partners=len(self.unreachable),
        )


def measure_coupling(past: Past, imports: ImportMap) -> dict[str, Coupling]:
    readings = (PartnerReading(past=past, imports=imports, path=path) for path in past.commits)
    return {reading.path: reading.measure() for reading in readings}


def list_hidden_partners(past: Past, imports: ImportMap, path: str) -> dict[str, int]:
    return PartnerReading(past=past, imports=imports, path=path).hidden

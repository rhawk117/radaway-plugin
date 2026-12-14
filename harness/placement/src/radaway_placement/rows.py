"""One row per non-test file of a study package: its file facts and its placement."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_study.links import read_links, read_runtime_links

from radaway_placement.formulas import measure_placements

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_radengine.corpus.domain import Corpus
    from radaway_study.files import FileFacts, PackageFacts
    from radaway_study.packages import StudyPackage

    from radaway_placement.formulas import ModulePlacement


@dataclass(frozen=True, slots=True, kw_only=True)
class FileRow:
    facts: FileFacts
    placement: ModulePlacement
    unguarded: ModulePlacement


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageRows:
    package: StudyPackage
    rows: Sequence[FileRow] = ()
    unreadable: Sequence[str] = ()

    @property
    def deleted_files(self) -> int:
        return sum(row.facts.deleted for row in self.rows)


@dataclass(frozen=True, slots=True, kw_only=True)
class PlacementTable:
    placements: Mapping[str, ModulePlacement] = field(default_factory=dict)
    unguarded: Mapping[str, ModulePlacement] = field(default_factory=dict)

    def build_row(self, facts: FileFacts) -> FileRow:
        return FileRow(
            facts=facts,
            placement=self.placements[facts.module],
            unguarded=self.unguarded[facts.module],
        )


def measure_package_placements(corpus: Corpus) -> PlacementTable:
    sources = corpus.code_files
    links = read_links(corpus)
    runtime_links = read_runtime_links(corpus)
    return PlacementTable(
        placements=measure_placements(sources, links),
        unguarded=measure_placements(sources, runtime_links),
    )


def build_package_rows(package_facts: PackageFacts) -> PackageRows:
    table = measure_package_placements(package_facts.corpus)
    built = map(table.build_row, package_facts.files)
    rows = tuple(built)
    return PackageRows(
        package=package_facts.package, rows=rows, unreadable=package_facts.unreadable
    )

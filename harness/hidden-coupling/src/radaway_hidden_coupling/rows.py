"""One row per non-test module of a study package: its file facts and its hidden coupling."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_study.files import read_package_facts
from radaway_study.links import read_links, read_runtime_links

from radaway_hidden_coupling.formulas import create_import_map, measure_coupling
from radaway_hidden_coupling.past import read_past

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from pathlib import Path

    from radaway_study.files import FileFacts, PackageFacts

    from radaway_hidden_coupling.formulas import Coupling, ImportMap
    from radaway_hidden_coupling.past import Past
    from radaway_hidden_coupling.study import CouplingPackage


@dataclass(frozen=True, slots=True, kw_only=True)
class CouplingRow:
    facts: FileFacts
    coupling: Coupling
    unguarded: Coupling


@dataclass(frozen=True, slots=True, kw_only=True)
class CouplingRows:
    facts: PackageFacts
    rows: Sequence[CouplingRow] = ()
    past: Past
    imports: ImportMap


def map_paths(files: Iterable[FileFacts]) -> dict[str, str]:
    return {file.module: file.path for file in files}


@dataclass(frozen=True, slots=True, kw_only=True)
class PastReading:
    facts: PackageFacts
    past: Past
    imports: ImportMap

    @property
    def runtime_imports(self) -> ImportMap:
        return create_import_map(read_runtime_links(self.facts.corpus), map_paths(self.facts.files))

    def build_rows(self) -> Sequence[CouplingRow]:
        coupling = measure_coupling(self.past, self.imports)
        unguarded = measure_coupling(self.past, self.runtime_imports)
        return tuple(
            CouplingRow(facts=file, coupling=coupling[file.path], unguarded=unguarded[file.path])
            for file in self.facts.files
        )


def build_coupling_rows(clones: Path, package: CouplingPackage) -> CouplingRows:
    facts = read_package_facts(clones, package.package)
    paths = (file.path for file in facts.files)
    past = read_past(clones.joinpath(package.package.name), package.span, paths)
    imports = create_import_map(read_links(facts.corpus), map_paths(facts.files))
    reading = PastReading(facts=facts, past=past, imports=imports)
    return CouplingRows(facts=facts, rows=reading.build_rows(), past=past, imports=imports)

"""The facts every study needs about each non-test file of a pinned package."""

from collections import Counter
from dataclasses import dataclass
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING

from radaway_astgrep import RuleScanner
from radaway_core.lines import count_code_lines
from radaway_dosimeter.scope import Scope, map_sites, resolve_paths
from radaway_dosimeter.services import create_dosimeter
from radaway_history.domain import WHOLE_HISTORY, CommitRange, ReadOptions
from radaway_history.store import create_history_reader
from radaway_radengine.corpus import load_corpus

from radaway_study.outcomes import count_outcomes
from radaway_study.store import list_repository_files, unpack_package

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from pathlib import PurePosixPath

    from radaway_radengine.corpus.domain import Corpus, SourceFile

    from radaway_study.outcomes import FileOutcome
    from radaway_study.packages import StudyPackage

PATH_KEY = attrgetter('path')
PYTHON_SUFFIXES = ('.py',)


@dataclass(frozen=True, slots=True, kw_only=True)
class MeasuredFile:
    path: str
    module: str
    code_lines: int
    pack_weight: int


@dataclass(frozen=True, slots=True, kw_only=True)
class FileFacts:
    path: str
    module: str
    code_lines: int
    pack_weight: int
    outcome: FileOutcome
    deleted: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageFacts:
    package: StudyPackage
    corpus: Corpus
    files: Sequence[FileFacts] = ()
    unreadable: Sequence[str] = ()

    @property
    def deleted_files(self) -> int:
        return sum(file.deleted for file in self.files)


@dataclass(frozen=True, slots=True, kw_only=True)
class UnpackedPackage:
    root: PurePosixPath
    folder: Path
    corpus: Corpus
    weights: Counter[str]

    def locate(self, corpus_path: str) -> str:
        return self.root.joinpath(corpus_path).as_posix()

    def measure_file(self, source: SourceFile) -> MeasuredFile:
        file = self.folder.parent.joinpath(source.path)
        return MeasuredFile(
            path=self.locate(source.path),
            module=source.module,
            code_lines=count_code_lines(file),
            pack_weight=self.weights[source.path],
        )

    def measure_files(self) -> Sequence[MeasuredFile]:
        return tuple(map(self.measure_file, self.corpus.code_files))

    def list_unreadable(self) -> Sequence[str]:
        base = self.folder.parent
        skipped = map(Path, self.corpus.skipped)
        relative = (path.relative_to(base).as_posix() for path in skipped)
        located = map(self.locate, relative)
        return tuple(sorted(located))


def read_pack_weights(folder: Path) -> Counter[str]:
    roots = resolve_paths((folder,))
    scope = Scope(roots=roots, sites=map_sites(roots))
    dosimeter = create_dosimeter(scanner=RuleScanner(), scope=scope, packages=roots)
    base = folder.resolve().parent
    weights: Counter[str] = Counter()
    for item in dosimeter.take_reading().items:
        weights[Path(item.file).relative_to(base).as_posix()] += item.weight
    return weights


def unpack_measurements(root: PurePosixPath, folder: Path) -> UnpackedPackage:
    return UnpackedPackage(
        root=root, folder=folder, corpus=load_corpus((folder,)), weights=read_pack_weights(folder)
    )


def read_outcomes(
    clones: Path, package: StudyPackage, paths: Sequence[str]
) -> dict[str, FileOutcome]:
    span = CommitRange(base=package.measured, tip=package.counted_until)
    options = ReadOptions(follow_renames=True, span=span)
    reader = create_history_reader(clones.joinpath(package.name), PYTHON_SUFFIXES, options)
    return count_outcomes(reader.read_history(WHOLE_HISTORY).commits, paths)


def build_facts(file: MeasuredFile, outcome: FileOutcome, kept: Collection[str]) -> FileFacts:
    return FileFacts(
        path=file.path,
        module=file.module,
        code_lines=file.code_lines,
        pack_weight=file.pack_weight,
        outcome=outcome,
        deleted=outcome.last_name not in kept,
    )


def read_package_facts(clones: Path, package: StudyPackage) -> PackageFacts:
    with unpack_package(clones, package, package.measured) as folder:
        unpacked = unpack_measurements(package.folder.parent, folder)
        files = sorted(unpacked.measure_files(), key=PATH_KEY)
        unreadable = unpacked.list_unreadable()

    outcomes = read_outcomes(clones, package, tuple(file.path for file in files))
    kept = list_repository_files(clones, package, package.counted_until)
    facts = tuple(build_facts(file, outcomes[file.path], kept) for file in files)
    return PackageFacts(package=package, corpus=unpacked.corpus, files=facts, unreadable=unreadable)

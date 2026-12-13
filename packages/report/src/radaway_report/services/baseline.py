"""The base revision measured the same way, so a judgement can tell new sources from old ones."""

import dataclasses
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from radaway_report.services.instruments import Scope, summarize_reading
from radaway_report.services.subject import relate_path

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_astgrep import RuleScanner
    from radaway_dosimeter.domain import Source

    from radaway_report.domain import FunctionWeight, ReadingSummary
    from radaway_report.services.subject import Subject


@dataclass(frozen=True, slots=True, kw_only=True)
class SourceKey:
    kind: str
    file: str
    summary: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Baseline:
    reading: ReadingSummary | None = None
    sources: frozenset[SourceKey] = field(default_factory=frozenset)
    functions: frozenset[str] = field(default_factory=frozenset)

    def check_new(self, weight: FunctionWeight) -> bool:
        return weight.function not in self.functions


def read_source_key(source: Source, root: Path) -> SourceKey:
    file = relate_path(Path(source.file), root)
    return SourceKey(kind=source.kind, file=file, summary=source.summary)


def move_scanner_root(scanner: RuleScanner, root: Path) -> RuleScanner:
    configuration = scanner.configuration.move_root(root)
    return dataclasses.replace(scanner, configuration=configuration)


def measure_snapshot(subject: Subject, root: Path, existing: Sequence[str]) -> Baseline:
    files = tuple(root.joinpath(file) for file in existing)
    scope = Scope(
        package=root.joinpath(subject.package_scope),
        tests=root.joinpath(subject.tests_scope),
        files=files,
    )
    reading = scope.take_reading(move_scanner_root(subject.scanner, root))
    sources = frozenset(read_source_key(source, root) for source in reading.items)
    functions = frozenset(weight.function for weight in scope.weigh_functions())
    return Baseline(reading=summarize_reading(reading), sources=sources, functions=functions)


def read_baseline(subject: Subject, files: Sequence[str]) -> Baseline:
    existing = subject.repository.list_existing(subject.base, files)
    if not existing:
        return Baseline()

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        subject.repository.export_tree(subject.base, subject.scopes, root)
        return measure_snapshot(subject, root, existing)

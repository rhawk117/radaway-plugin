"""What is judged: a package and its tests inside a repository, against a base revision."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.report.services.instruments import Scope
from radaway_core.source.files import open_source_roots

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.checks.rules.scan import RuleScanner
    from radaway_core.report.repository import Repository


def relate_path(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def name_test_module(path: Path, base: Path) -> str:
    return path.relative_to(base).with_suffix('').as_posix().replace('/', '.')


@dataclass(frozen=True, slots=True, kw_only=True)
class Subject:
    repository: Repository
    scanner: RuleScanner
    package: Path
    tests: Path
    base: str

    @property
    def package_scope(self) -> str:
        return relate_path(self.package, self.repository.root)

    @property
    def tests_scope(self) -> str:
        return relate_path(self.tests, self.repository.root)

    @property
    def scopes(self) -> Sequence[str]:
        return (self.package_scope, self.tests_scope)

    def relate_weight(self, file: str) -> str:
        package, _ = open_source_roots((self.package.resolve(), self.tests.resolve()))
        return relate_path(package.base.joinpath(file), self.repository.root)

    def list_test_modules(self, files: Sequence[str]) -> set[str]:
        tests = self.repository.root.joinpath(self.tests_scope)
        located = tuple(self.repository.root.joinpath(file) for file in files)
        within = tuple(path for path in located if path.is_relative_to(tests))
        return {name_test_module(path, tests.parent) for path in within}

    def build_scope(self, files: Sequence[str]) -> Scope:
        located = tuple(self.repository.root.joinpath(file) for file in files)
        return Scope(package=self.package, tests=self.tests, files=located)

    def load_notes(self) -> dict[str, str]:
        return self.scanner.load_notes()

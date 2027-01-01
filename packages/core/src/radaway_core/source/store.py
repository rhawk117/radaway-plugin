"""Reads a package and its tests from disk into a corpus of parsed files, functions and calls."""

import ast
import itertools
import operator
import warnings
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.settings import Configuration
from radaway_core.source.domain import (
    CallSite,
    ClassInfo,
    Corpus,
    FunctionInfo,
    SourceFile,
)
from radaway_core.source.files import find_python_files, open_source_roots
from radaway_core.source.scope import check_function_node, list_calls
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path

    from radaway_core.source.files import SourceRoot

TEST_DIRECTORIES = frozenset(('tests', 'test'))
BRANCH_TYPES = ast.If | ast.While | ast.IfExp


PACKAGE_INIT = '__init__'
CALLEE_KEY = operator.attrgetter('callee')


def name_module(relative: Path) -> str:
    module = relative.with_suffix('')
    kept = module.parent if module.name == PACKAGE_INIT else module
    return '.'.join(kept.parts)


def detect_test(relative: Path) -> bool:
    named_test = relative.name.startswith('test_') or relative.stem.endswith('_test')
    in_tests = bool(TEST_DIRECTORIES.intersection(relative.parts))
    return named_test or in_tests or relative.name == 'conftest.py'


def parse_quietly(text: str, path: Path) -> ast.Module:
    with warnings.catch_warnings(action='ignore', category=SyntaxWarning):
        return ast.parse(text, filename=str(path))


def parse_source(root: SourceRoot, path: Path) -> SourceFile:
    relative = path.relative_to(root.path.parent)
    text = path.read_text(encoding='utf-8')
    return SourceFile(
        path=root.name_file(path),
        module=name_module(relative),
        tree=parse_quietly(text, path),
        text=text,
        is_test=detect_test(relative),
    )


@dataclass(slots=True, kw_only=True, frozen=True)
class ParsedTree:
    files: list[SourceFile] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def add_source(self, root: SourceRoot, path: Path) -> None:
        try:
            self.files.append(parse_source(root, path))
        except SyntaxError, UnicodeDecodeError:
            self.skipped.append(path.as_posix())


def list_kept_sources(root: Path, exclusion: Configuration) -> Iterator[Path]:
    found = sorted(find_python_files(root))
    return (path for path in found if not exclusion.check_excluded(path))


def parse_sources(roots: Sequence[SourceRoot], exclusion: Configuration) -> ParsedTree:
    parsed = ParsedTree()
    for root in roots:
        for path in list_kept_sources(root.path, exclusion):
            parsed.add_source(root, path)
    return parsed


def map_owners(classes: Iterable[ast.ClassDef]) -> dict[ast.stmt, ast.ClassDef]:
    owners: dict[ast.stmt, ast.ClassDef] = {}
    for owner in classes:
        owners.update(dict.fromkeys(owner.body, owner))
    return owners


def collect_functions(source: SourceFile) -> Iterator[FunctionInfo]:
    nodes = tuple(ast.walk(source.tree))
    owners = map_owners(node for node in nodes if isinstance(node, ast.ClassDef))
    functions = filter(check_function_node, nodes)
    return (FunctionInfo(source=source, node=node, owner=owners.get(node)) for node in functions)


def collect_classes(source: SourceFile) -> Iterator[ClassInfo]:
    nodes = (node for node in ast.walk(source.tree) if isinstance(node, ast.ClassDef))
    return (ClassInfo(source=source, node=node) for node in nodes)


def collect_condition_calls(tree: ast.Module) -> set[ast.AST]:
    tests = (node.test for node in ast.walk(tree) if isinstance(node, BRANCH_TYPES))
    calls = map(list_calls, tests)
    return set(itertools.chain.from_iterable(calls))


def list_call_sites(source: SourceFile) -> Iterator[CallSite]:
    conditional = collect_condition_calls(source.tree)
    calls = list_calls(source.tree)
    return (CallSite(source=source, node=node, in_condition=node in conditional) for node in calls)


def index_calls(files: Sequence[SourceFile]) -> dict[str, Sequence[CallSite]]:
    sites = itertools.chain.from_iterable(map(list_call_sites, files))
    return group_by(sites, CALLEE_KEY)


def load_corpus(roots: Sequence[Path], exclusion: Configuration | None = None) -> Corpus:
    parsed = parse_sources(open_source_roots(roots), exclusion or Configuration())
    functions = itertools.chain.from_iterable(map(collect_functions, parsed.files))
    classes = itertools.chain.from_iterable(map(collect_classes, parsed.files))
    return Corpus(
        files=parsed.files,
        functions=tuple(functions),
        classes=tuple(classes),
        calls=index_calls(parsed.files),
        skipped=parsed.skipped,
    )

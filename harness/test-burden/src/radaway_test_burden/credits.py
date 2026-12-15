"""Credits each later fix commit to the measured functions it changed."""

import ast
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import chain
from operator import attrgetter
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Literal

from radaway_core.grouping import group_by

from radaway_test_burden.blame import (
    ADDED,
    REMOVED,
    History,
    check_source_path,
    count_changed,
    drop_repeats,
    list_fixes,
    list_lines,
)
from radaway_test_burden.functions import (
    find_first_line,
    find_last_line,
    measure_source,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

    from pygit2 import DiffHunk, Patch
    from radaway_study.packages import StudyPackage

    from radaway_test_burden.blame import FileTrace, Fix, Origin
    from radaway_test_burden.functions import FunctionMeasure

type How = Literal['blame', 'name']

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
ANNOTATABLE = (ast.Name, ast.Attribute, ast.Subscript)


@dataclass(frozen=True, slots=True, kw_only=True)
class FixCredit:
    commit: str
    path: str
    name: str
    how: How
    share: float


@dataclass(frozen=True, slots=True, kw_only=True)
class Hit:
    path: str
    name: str
    how: How


@dataclass(frozen=True, slots=True, kw_only=True)
class Side:
    functions: Sequence[FunctionMeasure] = ()
    nodes: Mapping[str, ast.AST] = field(default_factory=dict)


def measure_span(function: FunctionMeasure) -> int:
    return function.last - function.first


def find_innermost(functions: Iterable[FunctionMeasure], line: int) -> FunctionMeasure | None:
    holding = (function for function in functions if function.first <= line <= function.last)
    return min(holding, key=measure_span, default=None)


def check_kept(statement: object) -> bool:
    return not (isinstance(statement, ast.AnnAssign) and statement.value is None)


def reset_annotation(statement: ast.AnnAssign) -> ast.AnnAssign:
    statement.annotation = ast.Constant(value=None)
    statement.simple = 1
    return statement


def convert_assignment(statement: ast.Assign) -> ast.stmt:
    [target, *rest] = statement.targets
    if rest or not isinstance(target, ANNOTATABLE):
        return statement

    placeholder = ast.Constant(value=None)
    return ast.AnnAssign(target=target, annotation=placeholder, value=statement.value, simple=1)


def normalize_assignment(statement: object) -> object:
    if isinstance(statement, ast.AnnAssign):
        return reset_annotation(statement)

    if isinstance(statement, ast.Assign):
        return convert_assignment(statement)

    return statement


def normalize_block(block: Iterable[object]) -> Sequence[object]:
    kept = filter(check_kept, block)
    return list(map(normalize_assignment, kept))


def strip_node(node: ast.AST) -> None:
    if isinstance(node, ast.arg):
        node.annotation = None

    if isinstance(node, FUNCTIONS):
        node.returns = None

    blocks = {name: value for name, value in ast.iter_fields(node) if isinstance(value, list)}
    for name, block in blocks.items():
        setattr(node, name, normalize_block(block))


def strip_annotations(node: ast.AST) -> ast.AST:
    copy = deepcopy(node)
    for child in ast.walk(copy):
        strip_node(child)

    return copy


def check_annotation_only(old: ast.AST, new: ast.AST) -> bool:
    if ast.dump(old) == ast.dump(new):
        return False

    old_form = ast.dump(strip_annotations(old))
    return old_form == ast.dump(strip_annotations(new))


def check_silent_name(old: Mapping[str, ast.AST], new: Mapping[str, ast.AST], name: str) -> bool:
    return check_annotation_only(old[name], new[name])


def find_silent(old: Mapping[str, ast.AST], new: Mapping[str, ast.AST]) -> Collection[str]:
    shared = old.keys() & new.keys()
    return {name for name in shared if check_silent_name(old, new, name)}


def read_side(source: str | None, path: str) -> Side:
    if source is None:
        return Side()

    try:
        measures = measure_source(source, path)
        tree = ast.parse(source)
    except SyntaxError:
        return Side()

    spans = {
        (find_first_line(node), find_last_line(node)): node
        for node in ast.walk(tree)
        if isinstance(node, FUNCTIONS)
    }
    nodes = {measure.name: spans[measure.first, measure.last] for measure in measures}
    return Side(functions=measures, nodes=nodes)


@dataclass(frozen=True, slots=True, kw_only=True)
class MeasuredIndex:
    by_path: Mapping[str, Sequence[FunctionMeasure]] = field(default_factory=dict)

    def find_at(self, path: str, line: int) -> FunctionMeasure | None:
        return find_innermost(self.by_path.get(path, ()), line)

    def find_named(self, path: str, name: str) -> FunctionMeasure | None:
        functions = self.by_path.get(path, ())
        return next((function for function in functions if function.name == name), None)


@dataclass(frozen=True, slots=True, kw_only=True)
class PatchView:
    old: Side
    new: Side
    silent: Collection[str]
    trace: FileTrace
    index: MeasuredIndex

    def find_name_hit(self, touched: FunctionMeasure | None) -> Hit | None:
        if touched is None:
            return None

        found = self.index.find_named(self.trace.path, touched.name)
        if found is None:
            return None

        return Hit(path=found.path, name=found.name, how='name')

    def find_traced(self, origin: Origin | None) -> FunctionMeasure | None:
        if origin is None:
            return None

        return self.index.find_at(origin.path, origin.line)

    def find_removed_hit(self, line: int) -> Hit | None:
        touched = find_innermost(self.old.functions, line)
        if touched and touched.name in self.silent:
            return None

        traced = self.find_traced(self.trace.origins.get(line))
        if traced is not None:
            return Hit(path=traced.path, name=traced.name, how='blame')

        return self.find_name_hit(touched)

    def find_added_hit(self, line: int) -> Hit | None:
        touched = find_innermost(self.new.functions, line)
        if touched and touched.name in self.silent:
            return None

        return self.find_name_hit(touched)


def list_patch_hits(view: PatchView, hunks: Sequence[DiffHunk]) -> Iterator[Hit]:
    removed = map(attrgetter('old_lineno'), list_lines(hunks, REMOVED))
    added = map(attrgetter('new_lineno'), list_lines(hunks, ADDED))
    hits = chain(map(view.find_removed_hit, removed), map(view.find_added_hit, added))
    return filter(None, hits)


def pick_how(hits: Iterable[Hit]) -> How:
    blamed = 'blame' in map(attrgetter('how'), hits)
    return 'blame' if blamed else 'name'


@dataclass(frozen=True, slots=True, kw_only=True)
class CreditBuilder:
    commit: str
    total: int

    def build_credit(self, hits: Sequence[Hit]) -> FixCredit:
        [first, *_] = hits
        share = len(hits) / self.total
        return FixCredit(
            commit=self.commit, path=first.path, name=first.name, how=pick_how(hits), share=share
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class CommitReader:
    history: History
    index: MeasuredIndex
    folder: PurePosixPath

    def check_counted(self, patch: Patch) -> bool:
        path = patch.delta.new_file.path
        return PurePosixPath(path).is_relative_to(self.folder) and check_source_path(path)

    def read_patch(self, fix: Fix, patch: Patch) -> PatchView:
        old_path = patch.delta.old_file.path
        new_path = patch.delta.new_file.path
        old = read_side(self.history.read_source(fix.parent, old_path), old_path)
        new = read_side(self.history.read_source(fix.commit, new_path), new_path)
        trace = self.history.trace_file(old_path, fix.parent)
        silent = find_silent(old.nodes, new.nodes)
        return PatchView(old=old, new=new, silent=silent, trace=trace, index=self.index)

    def list_patches(self, fix: Fix) -> Sequence[Patch]:
        diff = self.history.repo.diff(fix.parent, fix.commit)
        diff.find_similar()
        present = filter(None, diff)
        return tuple(filter(self.check_counted, present))

    def list_hits(self, fix: Fix, patches: Sequence[Patch]) -> Iterator[Hit]:
        views = (self.read_patch(fix, patch) for patch in patches)
        hunks = map(attrgetter('hunks'), patches)
        return chain.from_iterable(map(list_patch_hits, views, hunks, strict=True))

    def list_credits(self, fixes: Iterable[Fix]) -> Sequence[FixCredit]:
        credits_by_fix = map(self.list_commit_credits, fixes)
        return tuple(chain.from_iterable(credits_by_fix))

    def list_commit_credits(self, fix: Fix) -> Iterator[FixCredit]:
        patches = self.list_patches(fix)
        grouped = group_by(self.list_hits(fix, patches), attrgetter('path', 'name'))
        stats = map(attrgetter('line_stats'), patches)
        total = sum(map(count_changed, stats))
        builder = CreditBuilder(commit=str(fix.commit.id), total=total)
        return map(builder.build_credit, grouped.values())


def list_fix_credits(
    clone: Path, package: StudyPackage, measures: Sequence[FunctionMeasure]
) -> Sequence[FixCredit]:
    history = History.open(clone, package.measured)
    by_path = group_by(measures, attrgetter('path'))
    reader = CommitReader(
        history=history, index=MeasuredIndex(by_path=by_path), folder=package.folder
    )
    fixes = drop_repeats(history, list_fixes(history, package.counted_until))
    return reader.list_credits(fixes)

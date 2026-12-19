"""Detectors for the same knowledge written down more than once."""

import ast
import itertools
import operator
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeGuard

from radaway_core.grouping import group_by
from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.domain import Site
from radaway_radengine.corpus.scope import read_tail_name, walk_statements
from radaway_radengine.detectors.domain import Finding, keep_crowded

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_radengine.corpus.domain import Corpus, FunctionInfo, SourceFile
    from radaway_radengine.detectors.domain import Limits


COMPREHENSION_TYPES = ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp


PATH_PATCHERS = ('patch', 'monkeypatch.setattr')


OBJECT_PATCHERS = ('patch.object', 'monkeypatch.setattr')
PATCH_ARGUMENTS = 2
SINGLE_ARGUMENT = 1
SINGLE_GENERATOR = 1
SHARED = 2
QUOTES = '\'"'
ATTRIBUTE_JOIN = '.'
NAME_JOIN = ', '
NOTHING_RAISED = ''
EVERYTHING_CAUGHT = 'everything'
TRANSLATION_KEY = operator.attrgetter('translation')
TARGET_KEY = operator.attrgetter('target')
PATH_PART = operator.attrgetter('path')
SITE_PART = operator.attrgetter('site')


@dataclass(frozen=True, slots=True, kw_only=True, order=True)
class Translation:
    caught: str
    raised: str
    arguments: str


@dataclass(frozen=True, slots=True, kw_only=True)
class TranslationSite:
    translation: Translation
    site: Site


def read_raised_name(node: ast.AST) -> str:
    if not isinstance(node, ast.Raise):
        return NOTHING_RAISED

    raised = node.exc
    return read_tail_name(raised.func) if isinstance(raised, ast.Call) else NOTHING_RAISED


def read_raised_arguments(node: ast.AST) -> str:
    if not isinstance(node, ast.Raise):
        return NOTHING_RAISED

    raised = node.exc
    if not isinstance(raised, ast.Call):
        return NOTHING_RAISED
    arguments = itertools.chain(raised.args, raised.keywords)
    return NAME_JOIN.join(map(ast.unparse, arguments))


def read_translations(handler: ast.ExceptHandler) -> Iterator[Translation]:
    caught = ast.unparse(handler.type) if handler.type else EVERYTHING_CAUGHT
    nodes = tuple(walk_statements(handler.body))
    names = map(read_raised_name, nodes)
    arguments = map(read_raised_arguments, nodes)
    pairs = zip(names, arguments, strict=True)
    translated = ((name, text) for name, text in pairs if name and not caught.endswith(name))
    return (Translation(caught=caught, raised=name, arguments=text) for name, text in translated)


def list_translation_sites(source: SourceFile) -> Iterator[TranslationSite]:
    handlers = (node for node in ast.walk(source.tree) if isinstance(node, ast.ExceptHandler))
    for handler in handlers:
        site = source.locate_node(handler)
        for translation in read_translations(handler):
            yield TranslationSite(translation=translation, site=site)


@dataclass(frozen=True, slots=True, kw_only=True)
class RepeatedErrorMapping:
    limits: Limits

    name: str = 'repeated-error-mapping'
    principle: Principle = Principle.DRY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        found = itertools.chain.from_iterable(map(list_translation_sites, corpus.code_files))
        grouped = group_by(found, TRANSLATION_KEY)
        repeated = keep_crowded(grouped, self.limits.mapping_sites)
        return itertools.starmap(self.describe_mapping, repeated.items())

    def describe_mapping(
        self, translation: Translation, found: Sequence[TranslationSite]
    ) -> Finding:
        summary = (
            f'{translation.caught} is translated into {translation.raised} at '
            f'{len(found)} sites instead of one layer'
        )
        sites = tuple(map(SITE_PART, found))
        return Finding(detector=self.name, summary=summary, measure=len(found), sites=sites)


def check_compared_attribute(test: ast.expr) -> TypeGuard[ast.Compare]:
    return isinstance(test, ast.Compare) and isinstance(test.left, ast.Attribute)


def read_partition_key(node: ast.AST) -> str | None:
    if not isinstance(node, COMPREHENSION_TYPES):
        return None

    if len(node.generators) != SINGLE_GENERATOR:
        return None
    [source] = node.generators
    compared = next(filter(check_compared_attribute, source.ifs), None)
    if compared is None:
        return None
    return f'{ast.unparse(source.iter)} by {ast.unparse(compared.left)}'


def count_partitions(body: Sequence[ast.stmt]) -> Counter[str]:
    keys = map(read_partition_key, walk_statements(body))
    return Counter(filter(None, keys))


@dataclass(frozen=True, slots=True, kw_only=True)
class PartitionTwice:
    limits: Limits

    name: str = 'partition-twice'
    principle: Principle = Principle.DRY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        return itertools.chain.from_iterable(map(self.inspect_function, corpus.code_functions))

    def inspect_function(self, function: FunctionInfo) -> Iterator[Finding]:
        partitions = count_partitions(function.node.body)
        repeated = {key: count for key, count in partitions.items() if count >= SHARED}
        for key, count in repeated.items():
            summary = (
                f'{function.qualified_name} filters {key} {count} times: group it once into a dict'
            )
            yield Finding(
                detector=self.name, summary=summary, measure=count, sites=(function.site,)
            )


def read_constant_index(node: ast.AST) -> str | None:
    loaded = isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load)
    indexed = loaded and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant)
    return ast.unparse(node) if indexed else None


def count_indexes(body: Sequence[ast.stmt]) -> Counter[str]:
    texts = map(read_constant_index, walk_statements(body))
    return Counter(filter(None, texts))


@dataclass(frozen=True, slots=True, kw_only=True)
class RepeatedIndex:
    limits: Limits

    name: str = 'repeated-index'
    principle: Principle = Principle.INTENTION_REVEALING_NAMES

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        return filter(None, map(self.inspect_function, corpus.code_functions))

    def inspect_function(self, function: FunctionInfo) -> Finding | None:
        least = self.limits.index_repeats
        indexes = count_indexes(function.node.body)
        repeated = sorted(text for text, count in indexes.items() if count >= least)
        if not repeated:
            return None
        listed = NAME_JOIN.join(repeated)
        summary = f'{function.qualified_name} reaches for {listed} repeatedly: name the item'
        return Finding(
            detector=self.name, summary=summary, measure=len(repeated), sites=(function.site,)
        )


def read_patch_target(call: ast.Call) -> str | None:
    function = ast.unparse(call.func)
    named = itertools.islice(call.args, PATCH_ARGUMENTS)
    arguments = tuple(ast.unparse(argument).strip(QUOTES) for argument in named)
    first = next(iter(call.args), None)
    if function.endswith(PATH_PATCHERS) and isinstance(first, ast.Constant):
        target, *_ = arguments
        return target

    if function.endswith(OBJECT_PATCHERS) and len(arguments) > SINGLE_ARGUMENT:
        return ATTRIBUTE_JOIN.join(arguments)

    return None


def read_patch_targets(tree: ast.Module) -> Sequence[str]:
    calls = (node for node in ast.walk(tree) if isinstance(node, ast.Call))
    targets = map(read_patch_target, calls)
    return tuple(filter(None, targets))


@dataclass(frozen=True, slots=True, kw_only=True)
class Patch:
    target: str
    path: str


def list_patches(source: SourceFile) -> Iterator[Patch]:
    return (Patch(target=target, path=source.path) for target in read_patch_targets(source.tree))


@dataclass(frozen=True, slots=True, kw_only=True)
class TestSeamGaps:
    limits: Limits

    name: str = 'test-seam-gap'
    principle: Principle = Principle.TESTABILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        patches = itertools.chain.from_iterable(map(list_patches, corpus.test_files))
        grouped = group_by(patches, TARGET_KEY)
        files = {target: frozenset(map(PATH_PART, found)) for target, found in grouped.items()}
        patched = keep_crowded(files, self.limits.seam_files)
        return itertools.starmap(self.describe_seam, patched.items())

    def describe_seam(self, target: str, paths: frozenset[str]) -> Finding:
        summary = (
            f'{target} is patched in {len(paths)} test files: the code has no seam to inject it'
        )
        sites = tuple(Site(file=path) for path in sorted(paths))
        return Finding(detector=self.name, summary=summary, measure=len(paths), sites=sites)

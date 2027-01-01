"""Detector for a function that builds one object by copying the fields of another by name."""

import ast
import itertools
import operator
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.domain import Finding
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.scope import read_tail_name

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import Corpus, FunctionInfo

NO_SOURCE = ''
DICT_BUILDER = 'dict'
BUILDER_NAME = re.compile(r'cls|dict|_*[A-Z]\w*')
COUNT_PART = operator.itemgetter(1)


@dataclass(frozen=True, slots=True, kw_only=True)
class BuiltObject:
    target: str
    size: int
    fields: Mapping[str, ast.expr] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class FieldCopy:
    function: FunctionInfo
    built: BuiltObject
    source: str
    copied: int

    @property
    def is_mostly_copied(self) -> bool:
        return self.copied * 2 >= self.built.size

    @property
    def summary(self) -> str:
        return (
            f'{self.function.qualified_name} copies {self.copied} of the {self.built.size} fields '
            f'of {self.built.target} from {self.source}, each by name'
        )


def read_display(display: ast.Dict) -> BuiltObject:
    entries = zip(display.keys, display.values, strict=True)
    constants = ((key, value) for key, value in entries if isinstance(key, ast.Constant))
    fields = {key.value: value for key, value in constants if isinstance(key.value, str)}
    return BuiltObject(target=DICT_BUILDER, size=len(display.keys), fields=fields)


def read_builder_call(call: ast.Call) -> BuiltObject | None:
    if not BUILDER_NAME.fullmatch(read_tail_name(call.func)):
        return None

    return BuiltObject(
        target=ast.unparse(call.func),
        size=len(call.args) + len(call.keywords),
        fields={keyword.arg: keyword.value for keyword in call.keywords if keyword.arg is not None},
    )


def read_built_object(returned: ast.expr | None) -> BuiltObject | None:
    if isinstance(returned, ast.Dict):
        return read_display(returned)

    return read_builder_call(returned) if isinstance(returned, ast.Call) else None


def read_copy_source(name: str, value: ast.expr) -> str:
    if isinstance(value, ast.Attribute):
        return ast.unparse(value.value) if value.attr == name else NO_SOURCE

    if not isinstance(value, ast.Subscript):
        return NO_SOURCE

    key = ast.unparse(value.slice)
    return ast.unparse(value.value) if key == repr(name) else NO_SOURCE


def read_returned(statements: Sequence[ast.stmt]) -> ast.expr | None:
    last = next(reversed(statements), None)
    return last.value if isinstance(last, ast.Return) else None


def find_field_copy(function: FunctionInfo) -> FieldCopy | None:
    if not (built := read_built_object(read_returned(function.statements))):
        return None

    sources = itertools.starmap(read_copy_source, built.fields.items())
    modules = function.source.imported_modules
    counted = Counter(source for source in sources if source and source not in modules)
    if not counted:
        return None

    source, copied = max(counted.items(), key=COUNT_PART)
    return FieldCopy(function=function, built=built, source=source, copied=copied)


@dataclass(frozen=True, slots=True, kw_only=True)
class FieldCopies:
    limits: Limits

    name: str = 'field-by-field-copy'
    principle: Principle = Principle.DRY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        copies = filter(None, map(find_field_copy, corpus.code_functions))
        return map(self.describe_copy, filter(self.check_reported, copies))

    def check_reported(self, copy: FieldCopy) -> bool:
        return copy.is_mostly_copied and copy.copied >= self.limits.copied_fields

    def describe_copy(self, copy: FieldCopy) -> Finding:
        sites = (copy.function.site,)
        return Finding(detector=self.name, summary=copy.summary, measure=copy.copied, sites=sites)

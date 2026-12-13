"""An instruction file split into passages: one per list item, one per paragraph."""

import itertools
import operator
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import msgspec

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

type LineKind = Literal['blank', 'heading', 'listed', 'text']

FENCES = ('```', '~~~')
LIST_MARKER = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(?P<text>.+)$')
HEADING = re.compile(r'^#{1,6}\s+(?P<text>.+)$')
TAG_ONLY = re.compile(r'^\s*</?[\w-]+>\s*$')
APPLY_TO = re.compile(r'^(?:applyTo|globs|paths):\s*(?P<value>.+)$')
FRONTMATTER_MARK = '---'
NO_APPLY_TO = ''
VALUE_GROUP = 'value'
LINE_ORDER = operator.attrgetter('line')
TEXT_RUN = operator.attrgetter('is_text')


class Item(msgspec.Struct, frozen=True, kw_only=True):
    identifier: str
    file: str
    line: int
    heading: str
    text: str
    apply_to: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Passage:
    line: int
    heading: str
    text: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Frontmatter:
    apply_to: str = NO_APPLY_TO
    body_start: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class MarkedLine:
    number: int
    kind: LineKind
    text: str

    @property
    def is_heading(self) -> bool:
        return self.kind == 'heading'

    @property
    def is_listed(self) -> bool:
        return self.kind == 'listed'

    @property
    def is_text(self) -> bool:
        return self.kind == 'text'


@dataclass(frozen=True, slots=True, kw_only=True)
class PlacedLine:
    line: MarkedLine
    heading: str

    @property
    def is_text(self) -> bool:
        return self.line.is_text

    @property
    def is_listed(self) -> bool:
        return self.line.is_listed

    def build_passage(self) -> Passage:
        return Passage(line=self.line.number, heading=self.heading, text=self.line.text)


def check_fence(raw: str) -> bool:
    return raw.strip().startswith(FENCES)


def mark_line(number: int, raw: str) -> MarkedLine:
    stripped = raw.strip()
    heading = HEADING.match(stripped)
    if heading is not None:
        return MarkedLine(number=number, kind='heading', text=heading.group('text'))

    listed = LIST_MARKER.match(stripped)
    if listed is not None:
        return MarkedLine(number=number, kind='listed', text=listed.group('text'))

    kind: LineKind = 'text' if stripped else 'blank'
    return MarkedLine(number=number, kind=kind, text=stripped)


def list_readable_lines(lines: Sequence[str], start: int) -> Iterator[MarkedLine]:
    numbered = enumerate(itertools.islice(lines, start, None), start + 1)
    fenced = False
    for number, raw in numbered:
        fence = check_fence(raw)
        hidden = fence or fenced or TAG_ONLY.match(raw) is not None
        fenced = fenced != fence
        if hidden:
            continue
        yield mark_line(number, raw)


def update_heading(current: str, line: MarkedLine) -> str:
    return line.text if line.is_heading else current


def join_paragraph(run: Sequence[PlacedLine]) -> Passage:
    first = run[0]
    text = ' '.join(placed.line.text for placed in run)
    return Passage(line=first.line.number, heading=first.heading, text=text)


def read_passages(lines: Sequence[str], start: int) -> list[Passage]:
    placed: list[PlacedLine] = []
    heading = ''
    for line in list_readable_lines(lines, start):
        placed.append(PlacedLine(line=line, heading=heading))
        heading = update_heading(heading, line)
    listed = tuple(line.build_passage() for line in placed if line.is_listed)
    runs = tuple(list(run) for is_text, run in itertools.groupby(placed, key=TEXT_RUN) if is_text)
    passages = itertools.chain(listed, map(join_paragraph, runs))
    return sorted(passages, key=LINE_ORDER)


def find_closing(lines: Sequence[str]) -> int:
    body = enumerate(itertools.islice(lines, 1, None), 1)
    marks = (index for index, line in body if line.strip() == FRONTMATTER_MARK)
    return next(marks, 0)


def read_apply_to(lines: Sequence[str]) -> str:
    found = (APPLY_TO.match(line.strip()) for line in lines)
    match = next(filter(None, found), None)
    if match is None:
        return NO_APPLY_TO

    value = str(match.group(VALUE_GROUP))
    return value.strip('\'" ')


def read_frontmatter(lines: Sequence[str]) -> Frontmatter:
    opening = next(iter(lines), NO_APPLY_TO).strip()
    if opening != FRONTMATTER_MARK:
        return Frontmatter()

    closing = find_closing(lines)
    header = lines[1:closing]
    return Frontmatter(apply_to=read_apply_to(header), body_start=closing + 1)

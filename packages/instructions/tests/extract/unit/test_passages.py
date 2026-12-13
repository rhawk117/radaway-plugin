"""An instruction file splits into one passage per list item and one per paragraph."""

import itertools
from dataclasses import dataclass, field

from hypothesis import given
from hypothesis import strategies as st
from radaway_instructions.extract.domain import read_frontmatter, read_passages

PHRASES = st.from_regex(r'[a-z]{2,8}( [a-z]{2,8}){0,3}', fullmatch=True)
MARKERS = st.sampled_from(('-', '*', '+', '1.', '2)'))
FENCE = '```'
BLANK = ''
NO_HEADING = ''
WORD_JOIN = ' '

type Passage = tuple[int, str, str]


@dataclass(slots=True, kw_only=True)
class DocumentWriter:
    lines: list[str] = field(default_factory=list)
    expected: set[Passage] = field(default_factory=set)
    hidden: set[int] = field(default_factory=set)
    heading: str = NO_HEADING

    @property
    def next_line(self) -> int:
        return len(self.lines) + 1

    def write_heading(self, text: str) -> None:
        self.lines.extend((f'# {text}', BLANK))
        self.heading = text

    def write_item(self, marker: str, text: str) -> None:
        self.expected.add((self.next_line, self.heading, text))
        self.lines.extend((f'{marker} {text}', BLANK))

    def write_paragraph(self, texts: list[str]) -> None:
        self.expected.add((self.next_line, self.heading, WORD_JOIN.join(texts)))
        self.lines.extend((*texts, BLANK))

    def write_fence(self, texts: list[str]) -> None:
        inside = self.next_line + 1
        self.hidden.update(range(inside, inside + len(texts)))
        self.lines.extend((FENCE, *(f'- {text}' for text in texts), FENCE, BLANK))

    def write_tag(self, name: str) -> None:
        self.lines.extend((f'<{name}>', BLANK))


@dataclass(frozen=True, slots=True, kw_only=True)
class Document:
    lines: tuple[str, ...]
    expected: frozenset[Passage] = frozenset()
    hidden: frozenset[int] = frozenset()


@st.composite
def write_documents(draw: st.DrawFn) -> Document:
    writer = DocumentWriter()
    blocks = draw(st.lists(st.integers(min_value=0, max_value=4), max_size=8))
    for block in blocks:
        match block:
            case 0:
                writer.write_heading(draw(PHRASES))
            case 1:
                writer.write_item(draw(MARKERS), draw(PHRASES))
            case 2:
                writer.write_paragraph(draw(st.lists(PHRASES, min_size=1, max_size=3)))
            case 3:
                writer.write_fence(draw(st.lists(PHRASES, min_size=1, max_size=2)))
            case _:
                writer.write_tag(draw(st.from_regex(r'/?[a-z]{2,6}', fullmatch=True)))
    return Document(
        lines=tuple(writer.lines),
        expected=frozenset(writer.expected),
        hidden=frozenset(writer.hidden),
    )


def read_found(lines: tuple[str, ...]) -> set[Passage]:
    return {(passage.line, passage.heading, passage.text) for passage in read_passages(lines, 0)}


class TestReadPassages:
    @given(document=write_documents())
    def test_every_item_and_paragraph_is_a_passage_under_its_heading(
        self, document: Document
    ) -> None:
        assert read_found(document.lines) == document.expected

    @given(document=write_documents())
    def test_nothing_inside_a_fence_is_a_passage(self, document: Document) -> None:
        lines = {line for line, _, _ in read_found(document.lines)}
        assert not lines.intersection(document.hidden)

    @given(document=write_documents())
    def test_passages_come_in_line_order(self, document: Document) -> None:
        lines = (passage.line for passage in read_passages(document.lines, 0))
        backwards = {
            (first, second) for first, second in itertools.pairwise(lines) if first >= second
        }
        assert not backwards

    def test_a_paragraph_ends_where_a_list_starts(self) -> None:
        lines = ('Fakes over mocks.', '* classes with fixtures')
        assert read_found(lines) == {
            (1, NO_HEADING, 'Fakes over mocks.'),
            (2, NO_HEADING, 'classes with fixtures'),
        }


class TestReadFrontmatter:
    lines = ('---', "applyTo: 'src/**'", '---', '- only in src')

    def test_the_scope_is_read_without_quotes(self) -> None:
        assert read_frontmatter(self.lines).apply_to == 'src/**'

    def test_the_body_starts_after_the_closing_mark(self) -> None:
        start = read_frontmatter(self.lines).body_start
        [passage] = read_passages(self.lines, start)
        assert passage.text == 'only in src'

    def test_a_file_without_frontmatter_starts_at_the_top(self) -> None:
        assert read_frontmatter(('- an item',)).body_start == 0

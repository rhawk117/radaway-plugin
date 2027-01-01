"""An instruction file splits into one passage per list item and one per paragraph."""

import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.instructions.extract.domain import Passage, read_frontmatter, read_passages

if TYPE_CHECKING:
    from collections.abc import Sequence

PHRASES = st.from_regex(r'[a-z]{2,8}( [a-z]{2,8}){0,3}', fullmatch=True)
MARKERS = st.sampled_from(('-', '*', '+', '1.', '2)'))
PARAGRAPHS = st.lists(PHRASES, min_size=1, max_size=3)
FENCED_ITEMS = st.lists(PHRASES, min_size=1, max_size=2)
TAG_NAMES = st.from_regex(r'/?[a-z]{2,6}', fullmatch=True)
FENCE = '```'
BLANK = ''
NO_HEADING = ''
WORD_JOIN = ' '


@dataclass(slots=True, kw_only=True)
class DocumentWriter:
    draw: st.DrawFn
    lines: list[str] = field(default_factory=list)
    expected: set[Passage] = field(default_factory=set)
    hidden: set[int] = field(default_factory=set)
    heading: str = NO_HEADING

    @property
    def next_line(self) -> int:
        return len(self.lines) + 1

    def expect_passage(self, text: str) -> None:
        self.expected.add(Passage(line=self.next_line, heading=self.heading, text=text))

    def write_heading(self) -> None:
        self.heading = self.draw(PHRASES)
        self.lines.extend((f'# {self.heading}', BLANK))

    def write_item(self) -> None:
        marker = self.draw(MARKERS)
        text = self.draw(PHRASES)
        self.expect_passage(text)
        self.lines.extend((f'{marker} {text}', BLANK))

    def write_paragraph(self) -> None:
        texts = self.draw(PARAGRAPHS)
        self.expect_passage(WORD_JOIN.join(texts))
        self.lines.extend((*texts, BLANK))

    def write_fence(self) -> None:
        texts = self.draw(FENCED_ITEMS)
        inside = self.next_line + 1
        closing = inside + len(texts)
        self.hidden.update(range(inside, closing))
        self.lines.extend((FENCE, *(f'- {text}' for text in texts), FENCE, BLANK))

    def write_tag(self) -> None:
        name = self.draw(TAG_NAMES)
        self.lines.extend((f'<{name}>', BLANK))


@dataclass(frozen=True, slots=True, kw_only=True)
class Document:
    lines: Sequence[str] = ()
    expected: frozenset[Passage] = frozenset()
    hidden: frozenset[int] = frozenset()


@st.composite
def write_documents(draw: st.DrawFn) -> Document:
    writer = DocumentWriter(draw=draw)
    blocks = st.sampled_from((
        writer.write_heading,
        writer.write_item,
        writer.write_paragraph,
        writer.write_fence,
        writer.write_tag,
    ))
    drawn = draw(st.lists(blocks, max_size=8))
    for write_block in drawn:
        write_block()
    return Document(
        lines=tuple(writer.lines),
        expected=frozenset(writer.expected),
        hidden=frozenset(writer.hidden),
    )


class TestReadPassages:
    @given(document=write_documents())
    def test_every_written_passage_is_found_under_its_heading(self, document: Document) -> None:
        assert set(read_passages(document.lines, 0)) == document.expected

    @given(document=write_documents())
    def test_nothing_inside_a_fence_is_a_passage(self, document: Document) -> None:
        passages = read_passages(document.lines, 0)
        lines = {passage.line for passage in passages}
        assert not lines.intersection(document.hidden)

    @given(document=write_documents())
    def test_passages_come_in_line_order(self, document: Document) -> None:
        passages = read_passages(document.lines, 0)
        lines = (passage.line for passage in passages)
        backwards = {
            (first, second) for first, second in itertools.pairwise(lines) if first >= second
        }
        assert not backwards

    def test_a_paragraph_ends_where_a_list_starts(self) -> None:
        lines = ('Fakes over mocks.', '* classes with fixtures')
        assert set(read_passages(lines, 0)) == {
            Passage(line=1, heading=NO_HEADING, text='Fakes over mocks.'),
            Passage(line=2, heading=NO_HEADING, text='classes with fixtures'),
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

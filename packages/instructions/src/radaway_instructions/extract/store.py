"""Finds the agent instruction files in a repository and reads them into numbered items."""

import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_instructions.extract.domain import Item, read_frontmatter, read_passages

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_instructions.extract.domain import Passage

INSTRUCTION_GLOBS = (
    '.github/copilot-instructions.md',
    '.github/instructions/**/*.instructions.md',
    '**/AGENTS.md',
    '**/CLAUDE.md',
    '**/GEMINI.md',
    '.claude/rules/**/*.md',
    '.cursorrules',
    '.cursor/rules/**/*.mdc',
    '.windsurfrules',
    '.clinerules',
)
FIRST_ITEM = 1
SKIPPED_PARTS = frozenset(('node_modules', '.venv', '.git', 'vendor', 'site-packages'))


@dataclass(frozen=True, slots=True, kw_only=True)
class FilePassage:
    file: str
    apply_to: str
    passage: Passage

    def build_item(self, number: int) -> Item:
        return Item(
            identifier=f'I{number}',
            file=self.file,
            line=self.passage.line,
            heading=self.passage.heading,
            text=self.passage.text,
            apply_to=self.apply_to,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class InstructionFile:
    path: Path
    name: str

    def list_passages(self) -> Sequence[FilePassage]:
        lines = self.path.read_text(encoding='utf-8').splitlines()
        frontmatter = read_frontmatter(lines)
        passages = read_passages(lines, frontmatter.body_start)
        return tuple(
            FilePassage(file=self.name, apply_to=frontmatter.apply_to, passage=passage)
            for passage in passages
        )


def check_kept(path: Path, root: Path) -> bool:
    relative = path.relative_to(root)
    return path.is_file() and not SKIPPED_PARTS.intersection(relative.parts)


def open_instruction_file(path: Path, root: Path) -> InstructionFile:
    return InstructionFile(path=path, name=path.relative_to(root).as_posix())


def find_instruction_files(root: Path) -> Sequence[InstructionFile]:
    globbed = map(root.glob, INSTRUCTION_GLOBS)
    found = set(itertools.chain.from_iterable(globbed))
    kept = sorted(path for path in found if check_kept(path, root))
    return tuple(open_instruction_file(path, root) for path in kept)


def extract_items(root: Path) -> Sequence[Item]:
    sources = find_instruction_files(root)
    passages = itertools.chain.from_iterable(source.list_passages() for source in sources)
    numbered = enumerate(passages, FIRST_ITEM)
    return tuple(passage.build_item(number) for number, passage in numbered)

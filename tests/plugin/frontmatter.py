"""Reads the YAML frontmatter of an agent or skill file into the fields the tests judge."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import msgspec

if TYPE_CHECKING:
    from pathlib import Path

FENCE = '---'


class Frontmatter(msgspec.Struct, frozen=True, kw_only=True):
    name: str = ''
    model: str = ''
    tools: str = ''
    skills: Sequence[str] = ()

    @property
    def tool_names(self) -> set[str]:
        names = self.tools.split(',')
        return set(map(str.strip, names))


def read_frontmatter(file: Path) -> Frontmatter:
    opening, *lines = file.read_text(encoding='utf-8').splitlines()
    assert opening == FENCE
    closing = lines.index(FENCE)
    header = '\n'.join(lines[:closing])
    return msgspec.yaml.decode(header, type=Frontmatter)

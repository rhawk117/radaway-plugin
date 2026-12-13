"""What the plugin ships: its agents, skills and launchers, and what their text refers to."""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from tests.plugin.frontmatter import read_frontmatter_lines, read_scalar

if TYPE_CHECKING:
    from pathlib import Path

PLUGIN_AGENT = re.compile(r'radaway:([a-z-]+)')
LAUNCHER = re.compile(r'bin/(radaway-[a-z]+)')
REPORT_COMMAND = re.compile(r'`REPORT_TOOL (\w+)')
LIBRARY = 'radaway-lib'


@dataclass(slots=True, kw_only=True, frozen=True)
class Component:
    path: Path

    @property
    def frontmatter(self) -> tuple[str, ...]:
        return read_frontmatter_lines(self.path)

    @property
    def text(self) -> str:
        return self.path.read_text(encoding='utf-8')

    def read_field(self, key: str) -> str:
        return read_scalar(self.frontmatter, key) or ''


@dataclass(slots=True, kw_only=True, frozen=True)
class PluginCatalog:
    root: Path

    @property
    def agents(self) -> dict[str, Component]:
        files = sorted(self.root.joinpath('agents').glob('*.md'))
        return {path.stem: Component(path=path) for path in files}

    @property
    def skills(self) -> dict[str, Component]:
        files = sorted(self.root.joinpath('skills').rglob('SKILL.md'))
        return {path.parent.name: Component(path=path) for path in files}

    @property
    def launchers(self) -> set[str]:
        files = self.root.joinpath('bin').iterdir()
        return {path.name for path in files if path.name != LIBRARY}

    @property
    def components(self) -> dict[str, Component]:
        return {**self.agents, **self.skills}

    def list_mentions(self, pattern: re.Pattern[str]) -> set[str]:
        texts = [component.text for component in self.components.values()]
        return {mention for text in texts for mention in pattern.findall(text)}

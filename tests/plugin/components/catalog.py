"""What the plugin ships: its agents, skills and launchers, and what their text refers to."""

import itertools
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from tests.plugin.frontmatter import read_frontmatter

if TYPE_CHECKING:
    from pathlib import Path

    from tests.plugin.frontmatter import Frontmatter

PLUGIN_AGENT = re.compile(r'radaway:([a-z-]+)')
LAUNCHER = re.compile(r'bin/(radaway-[a-z]+)')
REPORT_COMMAND = re.compile(r'`REPORT_TOOL (\w+)')
LIBRARY = 'radaway-lib'
LAUNCHER_CALL = '/radaway-'
FAILURE_ADVICE = 'exits non-zero'


@dataclass(slots=True, kw_only=True, frozen=True)
class Component:
    path: Path

    @property
    def frontmatter(self) -> Frontmatter:
        return read_frontmatter(self.path)

    @property
    def text(self) -> str:
        return self.path.read_text(encoding='utf-8')

    @property
    def runs_launcher(self) -> bool:
        return LAUNCHER_CALL in self.text

    @property
    def explains_failure(self) -> bool:
        return FAILURE_ADVICE in self.text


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
    def launchers(self) -> dict[str, Path]:
        files = self.root.joinpath('bin').iterdir()
        return {path.name: path for path in files if path.name != LIBRARY}

    @property
    def components(self) -> dict[str, Component]:
        return {**self.agents, **self.skills}

    def list_mentions(self, pattern: re.Pattern[str]) -> set[str]:
        texts = (component.text for component in self.components.values())
        mentions = map(pattern.findall, texts)
        return set(itertools.chain.from_iterable(mentions))

"""What the plugin ships: its agents, skills and launchers, and what their text refers to."""

import itertools
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from tests.plugin.frontmatter import read_frontmatter

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.plugin.frontmatter import Frontmatter

PLUGIN_AGENT = re.compile(r'radaway:([a-z-]+)')
COMMAND = re.compile(r'(?:bin|BIN)/radaway ([a-z]+)')
REPORT_COMMAND = re.compile(r'`REPORT_TOOL (\w+)')
CALL = re.compile(r'(?:bin|BIN)/radaway ((?:report )?[a-z]+)([^`|\n]*)')
FLAG = re.compile(r'--[a-z][a-z-]*')
REPORT_ALIAS = '`REPORT_TOOL '
INSTRUCTIONS_ALIAS = '`INSTRUCTIONS '
LAUNCHER_CALL = '/radaway '
FAILURE_ADVICE = 'exits non-zero'


@dataclass(slots=True, kw_only=True, frozen=True)
class CommandCall:
    command: str
    flags: frozenset[str] = frozenset()


def read_calls(path: Path) -> Iterator[CommandCall]:
    text = path.read_text(encoding='utf-8').replace(REPORT_ALIAS, '`BIN/radaway report ')
    spelled_out = text.replace(INSTRUCTIONS_ALIAS, '`BIN/radaway instructions ')
    for command, arguments in CALL.findall(spelled_out):
        flags = FLAG.findall(arguments)
        yield CommandCall(command=command, flags=frozenset(flags))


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
        return {path.name: path for path in files}

    @property
    def components(self) -> dict[str, Component]:
        return {**self.agents, **self.skills}

    def list_calls(self) -> Iterator[CommandCall]:
        agents = self.root.joinpath('agents').glob('*.md')
        skills = self.root.joinpath('skills').rglob('*.md')
        documents = itertools.chain(agents, skills)
        return itertools.chain.from_iterable(map(read_calls, documents))

    def list_mentions(self, pattern: re.Pattern[str]) -> set[str]:
        texts = (component.text for component in self.components.values())
        mentions = map(pattern.findall, texts)
        return set(itertools.chain.from_iterable(mentions))

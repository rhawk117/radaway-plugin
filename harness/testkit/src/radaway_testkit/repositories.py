"""A throwaway git repository whose files a test writes and commits."""

import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_testkit.children import ChildRunner
from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

IDENTITY = ('-c', 'user.email=test@example.com', '-c', 'user.name=test')


@dataclass(slots=True, kw_only=True, frozen=True)
class ScratchRepository:
    root: Path

    @property
    def runner(self) -> ChildRunner:
        return ChildRunner(cwd=self.root)

    def write_files(self, files: Mapping[str, str]) -> None:
        for name, text in files.items():
            write_file(self.root.joinpath(name), textwrap.dedent(text).lstrip())

    def read_head(self) -> str:
        return self.runner.run('git', 'rev-parse', 'HEAD').out.strip()

    def commit_all(self, subject: str = 'base') -> None:
        self.runner.run('git', 'add', '-A')
        self.runner.run('git', *IDENTITY, 'commit', '-qm', subject)

    def commit_files(self, files: Mapping[str, str], subject: str = 'base') -> None:
        self.write_files(files)
        self.runner.run('git', 'add', '-A')
        self.runner.run('git', *IDENTITY, 'commit', '-qm', subject)

    def create(self, files: Mapping[str, str]) -> ScratchRepository:
        self.runner.run('git', 'init', '-q', '-b', 'main')
        self.write_files(files)
        self.commit_all()
        return self


def make_clone_folder(*, clones: Path, name: str) -> ScratchRepository:
    root = clones.joinpath(name)
    root.mkdir()
    return ScratchRepository(root=root)

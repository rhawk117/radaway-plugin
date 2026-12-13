"""Writes a small package and its tests to disk, so a detector can read them as a corpus."""

import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_radengine.corpus import load_corpus

from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from radaway_radengine.corpus import Corpus


@dataclass(slots=True, kw_only=True, frozen=True)
class SourceTree:
    root: Path

    @property
    def package(self) -> Path:
        return self.root.joinpath('pkg')

    @property
    def tests(self) -> Path:
        return self.root.joinpath('tests')

    def write_files(self, files: Mapping[str, str]) -> None:
        for name, text in files.items():
            write_file(self.root.joinpath(name), textwrap.dedent(text))

    def load(self, files: Mapping[str, str]) -> Corpus:
        self.write_files({'pkg/__init__.py': '', 'tests/__init__.py': '', **files})
        return load_corpus((self.package, self.tests))

"""Builds a corpus in memory from path and text pairs, so a test reads no disk."""

import ast
import textwrap
from pathlib import Path
from typing import TYPE_CHECKING

from radaway_radengine.corpus.domain import Corpus, SourceFile
from radaway_radengine.corpus.store import detect_test, name_module

if TYPE_CHECKING:
    from collections.abc import Mapping


def build_source(path: str, text: str) -> SourceFile:
    relative = Path(path)
    code = textwrap.dedent(text)
    return SourceFile(
        path=path,
        module=name_module(relative),
        tree=ast.parse(code),
        text=code,
        is_test=detect_test(relative),
    )


def build_corpus(files: Mapping[str, str]) -> Corpus:
    sources = (build_source(path, text) for path, text in files.items())
    return Corpus(files=tuple(sources))

"""Builds a corpus in memory from path and text pairs, so a test reads no disk."""

import ast
import itertools
import textwrap
from pathlib import Path
from typing import TYPE_CHECKING

from hypothesis import strategies as st
from radaway_radengine.corpus.domain import Corpus, SourceFile
from radaway_radengine.corpus.store import (
    collect_classes,
    collect_functions,
    detect_test,
    name_module,
)
from radaway_radengine.detectors.discriminator import ScatteredDiscriminator
from radaway_radengine.detectors.domain import Limits

if TYPE_CHECKING:
    from collections.abc import Mapping

    from radaway_radengine.detectors.domain import Finding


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


def build_indexed_corpus(source: str) -> Corpus:
    corpus = build_corpus({'pkg/checks.py': source})
    functions = itertools.chain.from_iterable(map(collect_functions, corpus.files))
    classes = itertools.chain.from_iterable(map(collect_classes, corpus.files))
    return Corpus(files=corpus.files, functions=tuple(functions), classes=tuple(classes))


def find_in(source: str) -> list[Finding]:
    detector = ScatteredDiscriminator(limits=Limits())
    corpus = build_indexed_corpus(source)
    return list(detector.find_problems(corpus))


SITES_REPORTED = st.integers(min_value=3, max_value=8)
SITES_QUIET = st.integers(min_value=1, max_value=2)


SUBCLASS = 'class Special(Invoice):\n    pass\n\n\n'
TYPED_CHECK = "def check_{name}_{index}(item: {typename}):\n    return item.status == 'open'\n\n\n"


def build_typed_checks(count: int, typename: str) -> str:
    name = typename.lower()
    return ''.join(
        TYPED_CHECK.format(name=name, index=index, typename=typename) for index in range(count)
    )


def build_order_checks(count: int) -> str:
    return ''.join(
        f"def check_{index}(order):\n    return order.status == 'open'\n\n\n"
        for index in range(count)
    )

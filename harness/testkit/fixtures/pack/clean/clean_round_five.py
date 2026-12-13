"""The round-five smells written the right way: none of these may fire."""

import argparse
import ast
import heapq
import itertools
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, auto

import msgspec

TOP_LEVEL = '.'
QUOTES = '\'"'
FIRST_LINE = 1
SITE_ORDER = ast.unparse


class Reach(StrEnum):
    ALPHA = auto()
    BETA = auto()


class Grade(StrEnum):
    SEVERE = 'severe dose'
    LETHAL = 'lethal dose'


@dataclass(frozen=True, kw_only=True)
class Report:
    kind: str
    files: list[str] = field(default_factory=list)
    readings: dict[str, int] = field(default_factory=dict)
    findings: Sequence[str] = ()


class Site(msgspec.Struct, frozen=True, kw_only=True):
    file: str
    line: int = FIRST_LINE
    notes: list[str] = msgspec.field(default_factory=list)


def read_package(module: str) -> str:
    package, _, _ = module.partition(TOP_LEVEL)
    return package


def collect_functions(sources: Iterable[ast.Module]) -> Iterator[ast.stmt]:
    bodies = (source.body for source in sources)
    return itertools.chain.from_iterable(bodies)


def keep_targets(targets: Iterable[str | None]) -> Sequence[str]:
    return tuple(filter(None, targets))


def read_arguments(named: Iterable[ast.expr]) -> Sequence[str]:
    return tuple(ast.unparse(argument).strip(QUOTES) for argument in named)


def check_literal(call: ast.Call) -> bool:
    first = next(iter(call.args), None)
    return isinstance(first, ast.Constant)


def place_files(files: Iterable[str]) -> Sequence[Site]:
    return tuple(Site(file=path) for path in files)


def open_report(kind: str) -> Report:
    return Report(kind=kind)


def build_parser(program: str) -> argparse.ArgumentParser:
    return argparse.ArgumentParser(prog=program, add_help=False, allow_abbrev=False)


def rank_loads(loads: Iterable[Site], top: int) -> Sequence[Site]:
    return heapq.nsmallest(top, loads, key=SITE_ORDER)

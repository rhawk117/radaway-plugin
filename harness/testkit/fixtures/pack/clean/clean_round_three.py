import itertools
import sys
import typing
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

PYTHON_GLOB = '*.py'
COMMENT_MARK = '#'
SPACE = ' '
TAG_SEPARATOR = '-'


@dataclass(frozen=True, slots=True, kw_only=True)
class Reading:
    slop: float
    band: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Message:
    target: str
    subject: str
    body: str


def send_report(message: Message, *, retries: int) -> str:
    return f'{message.target}{message.subject}{message.body}{retries}'


def list_files(roots: Iterable[Path]) -> list[Path]:
    found = itertools.chain.from_iterable(root.rglob(PYTHON_GLOB) for root in roots)
    return sorted({path.resolve() for path in found})


def count_code(lines: Iterable[str]) -> int:
    return sum(bool(line) and not line.startswith(COMMENT_MARK) for line in lines)


def pick_names(names: Iterable[str]) -> list[str]:
    picked: list[str] = []
    for name in names:
        if not name.isalpha():
            continue
        picked.append(name.upper())
    return picked


def chain_names(first: Sequence[str], second: Sequence[str]) -> list[str]:
    return list(itertools.chain(first, second))


def write_output(text: str) -> None:
    sys.stdout.write(text)


def total_tagged(first: int, second: int, third: int, *rest: int, scale: int = 1) -> int:
    return scale * (first + second + third + sum(rest))


def label_tagged(first: str, second: str, third: str, **extra: str) -> str:
    return SPACE.join((first, second, third, *extra.values()))


class Tally:
    def add_counts(self, first: int, second: int, /, *rest: int, scale: int) -> int:
        return scale * (first + second + sum(rest))


def main() -> int:
    write_output('done')
    return 0


def index_tags(names: Sequence[str]) -> dict[str, tuple[str, ...]]:
    return {name: tuple(name.split(TAG_SEPARATOR)) for name in names}


def stream_tags(names: Sequence[str]) -> typing.Iterator[tuple[str, ...]]:
    return (tuple(name.split(TAG_SEPARATOR)) for name in names)

import json
import typing
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Reading:
    slop: float
    band: str


@dataclass
class Plain:
    name: str


def send_report(target, subject, body, retries):
    return f'{target}{subject}{body}{retries}'


class Mailer:
    def send_mail(self, target, subject, body, retries, *, urgent=False):
        return f'{target}{subject}{body}{retries}{urgent}'


def list_files(roots: list[Path]) -> list[Path]:
    scanned = (path.resolve() for root in roots for path in root.rglob('*.py'))
    unique = set(scanned)
    return sorted(set(path for path in unique if path.suffix))


def count_code(lines: list[str]) -> int:
    return sum(1 for line in lines if line and not line.startswith('#'))


def split_pairs(text: str) -> tuple[list[str], list[str]]:
    return text.split(), text.split()


def read_pairs(text: str) -> Iterator[tuple[str, int]]:
    yield text, len(text)


def pick_names(names: list[str]) -> list[str]:
    visible = (name for name in names if name)
    upper = (name.upper() for name in visible)
    return [name for name in (item for item in upper if item.isalpha())]


def load_compare(path: str, reading: Reading) -> str:
    return describe_change(json.loads(Path(path).read_text(encoding='utf-8')), reading)


def describe_change(before: dict[str, str], after: Reading) -> str:
    return f'{before} {after}'


def run_tool(argv: list[str]) -> None:
    roots = [Path(item) for item in argv]
    files = list_files(roots)
    texts = [path.read_text(encoding='utf-8') for path in files]
    lines = [line for text in texts for line in text.splitlines()]
    total = count_code(lines)
    reading = Reading(slop=float(total), band='none')
    summary = load_compare('before.json', reading)
    output = f'{summary}\n'
    sys.stdout.write(output)


if __name__ == '__main__':
    run_tool(sys.argv[1:])


def list_spans(lines: list[str]) -> list[tuple[int, int]]:
    return [(number, len(line)) for number, line in enumerate(lines)]


def pair_lines(lines: list[str]) -> typing.Iterator[tuple[int, str]]:
    return iter(enumerate(lines))

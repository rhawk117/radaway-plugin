import copy
import os
import time
from datetime import datetime
from typing import Literal, get_args

type Level = Literal['fail', 'suspect', 'ok']
REGISTRY: list[str] = []


def load_and_save(path: str) -> None:
    return None


def size_of(items: list[int]) -> int:
    return len(items)


def configuration(xs: list[int]) -> int:
    return sum(xs)


def run(fn: str) -> str:
    return fn


def levels() -> tuple[str, ...]:
    return get_args(Level.__value__)


def collect_results(results: list[str]) -> list[str]:
    kept = []
    for result in results:
        if result in {'fail', 'suspect'}:
            kept.append(result)
    if results[0] in ('a', 'b'):
        kept.append('x')
    return kept


def walk_tree(depth: int) -> int:
    if depth:
        return walk_tree(depth - 1)
    return 0


def handle_rows(rows: list[dict[str, int]]) -> int:
    total = 0
    for row in rows:
        value = row['size']
        if value > 10:
            total += value
        elif value < 0:
            total -= value
        if row['flag']:
            total += 1
    return total


def process_payload(payload: dict[str, int]) -> int:
    if payload:
        first = payload['a']
        second = payload['b']
        third = first + second
        return third * 3
    return 0


def route_event(event: str | int | None) -> str:
    match event:
        case str() if event.startswith('x'):
            return 'x'
        case _:
            return 'other'


def deadline_passed(started: datetime) -> bool:
    return datetime.now() > started or time.time() == 0


def read_config(path: str) -> str:
    if os.path.exists(path):
        with open(path) as handle:
            return handle.read()
    return ''


def parse_number(raw: str) -> int | None:
    try:
        return int(raw)
    except ValueError:
        raise
    except KeyError:
        return None


def nested_types(data: dict[str, list[tuple[int, str]]]) -> None:
    return None


def sort_things(items: list[int]) -> int:
    smallest = sorted(items)[0]
    unique = set(sorted(items))
    return smallest + len(unique) + len(sorted(items))


def copy_things(items: list[int]) -> list[int]:
    again = list(sorted(items))
    clone = [item for item in items]
    deep = copy.deepcopy(items)
    for item in list(items):
        deep.append(item)
    return again + clone + deep


def first_token(text: str) -> str:
    return text.strip().lower().split(' ')[0]


def index_walk(items: list[int]) -> int:
    total = 0
    for index in range(len(items)):
        total += items[index]
    return total + items[len(items) - 1]


def scale_value(value: float) -> float:
    return value * 3.7 + 42


class Session:
    def __init__(self, user: str, token: str) -> None:
        self.user = user
        self.token = token
        self.is_ready = bool(user) and len(token) > 8


def pick_key(names: list[str]) -> str:
    return max(names, key=lambda name: len(name))


def read_session(session: Session) -> dict[str, str]:
    fields = vars(session)
    return {'user': session.__dict__['user'], **fields}


def read_locals() -> dict[str, object]:
    return vars()

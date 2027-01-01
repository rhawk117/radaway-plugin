"""Standard library calls that look hand-written and are not: none of these may fire."""

import contextlib
import functools
import json
import logging
import re
import subprocess
import time
from collections import OrderedDict
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path
    from typing import TextIO

try:
    import tomllib
except ImportError:
    import tomli as tomllib

try:
    from contextlib import chdir
except ImportError:
    from contextlib_chdir import chdir

try:
    from html.parser import HTMLParseError
except ImportError:
    HTMLParseError = ValueError

try:
    import resource
except ImportError:
    resource = None

logger = logging.getLogger(__name__)

ORDER_LINE = re.compile(r'order (?P<number>[0-9]+)')


class Shipment:
    def __init__(self, path: Path, *, saved_at: float) -> None:
        self.path = path
        self.saved_at = saved_at
        self._region: str | None = None

    @functools.cached_property
    def label(self) -> str:
        return self.path.read_text()

    @property
    def region(self) -> str:
        if self._region is None:
            self._region = self.path.name
        return self._region

    @region.setter
    def region(self, region: str) -> None:
        self._region = region

    def measure_age(self) -> float:
        return time.time() - self.saved_at


def measure_export(export: Callable[[], None]) -> float:
    start = time.perf_counter()
    export()
    return time.perf_counter() - start


def check_sku(sku: str) -> bool:
    return re.fullmatch(r'[A-Z]{3}-[0-9]+', sku) is not None


def check_last_line(text: str) -> bool:
    return re.search(r'^total$', text, re.MULTILINE) is not None


def check_region(text: str) -> bool:
    return re.match(r'north|south$', text) is not None


def trace_calls[**P, R](func: Callable[P, R]) -> Callable[P, R]:
    @functools.wraps(func)
    def call_traced(*args: P.args, **kwargs: P.kwargs) -> R:
        logger.info('calling %s', func)
        return func(*args, **kwargs)

    return call_traced


def build_filter(check_order: Callable[[str], bool]) -> Callable[[str], bool]:
    def check_refused(order: str) -> bool:
        return not check_order(order)

    return check_refused


def merge_settings(defaults: dict[str, str], overrides: dict[str, str]) -> dict[str, str]:
    return {**defaults, **overrides}


def read_manifest(path: Path) -> str:
    with contextlib.suppress(FileNotFoundError):
        return path.read_text()

    return ''


def store_orders(stream: TextIO, orders: Sequence[str]) -> None:
    json.dump(orders, stream)
    stream.write(json.dumps(orders) + '\n')


def decode_latin(payload: bytes) -> Mapping[str, str]:
    return json.loads(payload.decode('latin-1'))


def convert_label(command: Sequence[str], label: bytes) -> bytes:
    finished = subprocess.run(command, input=label, capture_output=True, check=True)
    return finished.stdout


def start_server(command: Sequence[str]) -> subprocess.Popen[bytes]:
    server = subprocess.Popen(command)
    logger.info('started %s', server.pid)
    return server


def export_orders(export: Callable[[], None]) -> None:
    try:
        export()
    except ValueError:
        logger.exception('the export failed')


def update_recent(recent: OrderedDict[str, str], sku: str) -> None:
    recent.move_to_end(sku)


def start_recent() -> OrderedDict[str, str]:
    return OrderedDict()


def read_order_number(text: str) -> str:
    found = ORDER_LINE.search(text)
    if found is None:
        raise ValueError(text)

    return found['number']


def parse_due_date(text: str) -> datetime:
    return datetime.fromisoformat(text)


def parse_printed_date(text: str) -> datetime:
    return datetime.strptime(text, '%d %B %Y')


def name_module(filename: str) -> str:
    return filename.removesuffix('.py')


def check_comment(line: str) -> bool:
    return '#' in line


def find_comment(line: str) -> int:
    return line.find('#')


def read_body(text: str) -> str:
    return text[text.index('{') : text.rindex('}')]


__all__ = ('HTMLParseError', 'chdir', 'resource', 'tomllib')

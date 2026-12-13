"""Saves a reading as JSON and loads an earlier one to compare against."""

from typing import TYPE_CHECKING

import msgspec
from radaway_core.util import format_json

from radaway_dosimeter.domain import Reading

if TYPE_CHECKING:
    from pathlib import Path

READING_DECODER = msgspec.json.Decoder(Reading)


def save_reading(reading: Reading, path: Path) -> None:
    path.write_text(format_json(reading), encoding='utf-8')


def load_reading(path: Path) -> Reading:
    return READING_DECODER.decode(path.read_bytes())

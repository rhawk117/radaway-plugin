"""Saves a reading as JSON and loads an earlier one to compare against."""

from typing import TYPE_CHECKING

import msgspec

from radaway_core.measures.dosimeter.domain import Reading
from radaway_core.util.encoding import format_json

if TYPE_CHECKING:
    from pathlib import Path

READING_DECODER = msgspec.json.Decoder(Reading)


def save_reading(reading: Reading, path: Path) -> None:
    path.write_text(format_json(reading), encoding='utf-8')


def load_reading(path: Path) -> Reading:
    return READING_DECODER.decode(path.read_bytes())

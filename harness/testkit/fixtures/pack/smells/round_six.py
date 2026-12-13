"""The round-six smells: collection fields that every caller has to fill in."""

from dataclasses import dataclass

import msgspec


@dataclass
class Basket:
    items: list[str]


class Order(msgspec.Struct):
    lines: dict[str, int]

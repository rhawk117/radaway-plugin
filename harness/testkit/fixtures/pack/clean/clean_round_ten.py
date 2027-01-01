"""Stored values, merged dicts and built objects that are fine as they are: none may fire."""

from collections import ChainMap
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


@dataclass(frozen=True, slots=True, kw_only=True)
class Order:
    sku: str
    region: str
    weight: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Label:
    sku: str
    region: str
    weight: int
    price: int = 0
    lines: Sequence[str] = ()


def find_region(regions: Mapping[str, str], sku: str) -> str | None:
    if (region := regions.get(sku)) is None:
        return None

    return region.upper()


def read_region(regions: Mapping[str, str], sku: str) -> str:
    region = regions.get(sku)
    if region is None:
        region = sku
    return region


def list_heavy(orders: Sequence[Order], limit: int) -> Sequence[str]:
    heavy = tuple(order.sku for order in orders if order.weight > limit and order.region)
    if not heavy:
        return ()

    return heavy


def check_regional(order: Order) -> bool:
    region = order.region
    if not region:
        return False

    return region.isupper()


def merge_layers(
    defaults: dict[str, str], shop: dict[str, str], *, customer: dict[str, str]
) -> dict[str, str]:
    return dict(ChainMap(customer, shop, defaults))


def merge_settings(defaults: Mapping[str, str], overrides: Mapping[str, str]) -> dict[str, str]:
    return {**defaults, **overrides}


def merge_named(first: Mapping[str, str], second: Mapping[str, str], name: str) -> dict[str, str]:
    return {**first, **second, 'name': name}


def convert_order(order: Order, price: int) -> Label:
    return Label(price=price, **asdict(order))


def raise_price(label: Label, price: int) -> Label:
    return replace(label, price=price)


def describe_order(order: Order, prices: Mapping[str, int]) -> Label:
    return Label(
        sku=order.sku,
        region=order.region.upper(),
        weight=abs(order.weight),
        price=prices[order.sku],
        lines=(order.sku, order.region),
    )

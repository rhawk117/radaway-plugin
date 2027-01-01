"""Ledger tallies: collection operators, a never-changed list, and loose accumulators."""

from collections import Counter


def list_new_skus(stocked: set[str], ordered: set[str]) -> set[str]:
    return ordered - stocked


def total_lines(lines: list[str]) -> int:
    widths = [len(line) for line in lines]
    return sum(widths)


def tally_orders(orders: list[dict[str, str]]) -> dict[str, object]:
    skus = []
    regions = set()
    counts = Counter()
    for order in orders:
        skus.append(order['sku'])
        regions.add(order['region'])
        counts[order['sku']] += 1
    return {'skus': skus, 'regions': regions, 'counts': counts}


def describe_region(sku: str) -> str:
    from shop.settings import REGION

    return f'{REGION}/{sku}'

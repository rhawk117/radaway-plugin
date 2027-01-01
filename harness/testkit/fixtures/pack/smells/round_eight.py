"""The round-eight smells, which sit beside the quiet cases of the same rules: every one fires."""

from datetime import datetime


def group_orders(orders):
    by_region = {}
    for order in orders:
        by_region.setdefault(order.region, []).append(order)
    return by_region


def index_skus(orders):
    regions = {}
    for order in orders:
        regions.setdefault(order.sku, set()).add(order.region)
    return regions


def check_expired(order, moment: datetime):
    return order.expires_at <= moment


def check_late(moment: datetime):
    return Limits.DEADLINE < moment


def open_client(connect, host):
    return connect(host, prefix='', retries=0, timeout=None)

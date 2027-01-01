"""The round-eight smells, which sit beside the quiet cases of the same rules: every one fires."""

import os
import time
from datetime import date, datetime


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


def check_expired(order):
    return order.expires_at <= datetime.now()


def check_late(order):
    return order.due_on < date.today()


def check_timed_out(started):
    return time.time() - started > Limits.TIMEOUT


def create_folder(folder):
    if not folder.exists():
        folder.mkdir()


def read_order(path, fallback):
    if not fallback.is_dir() and not os.path.isfile(path):
        return None

    return open(path).read()


def name_flag(flag):
    if flag.startswith('--'):
        return flag[2:]

    return flag


def name_module(filename, suffix):
    if filename.endswith(suffix):
        return filename[: -len(suffix)]

    return filename


def open_client(connect, host):
    return connect(host, prefix='', retries=0, timeout=None)

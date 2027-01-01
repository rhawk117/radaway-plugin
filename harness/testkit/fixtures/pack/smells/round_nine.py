"""Hand-written code the standard library already does, in every form the stdlib rules know."""

import collections
import copy
import errno
import json
import logging
import re
import subprocess
import sys
import time
import traceback
from collections import OrderedDict
from datetime import datetime

try:
    from collections.abc import Mapping
except ImportError:
    from collections import Mapping

try:
    import configparser
    from urllib.parse import urlparse
except ImportError:
    import ConfigParser as configparser
    from urlparse import urlparse

logger = logging.getLogger(__name__)


class Shipment:
    def __init__(self, path):
        self.path = path
        self.started = time.time()
        self._label = None

    @property
    def label(self):
        """The printed label."""
        if self._label is None:
            self._label = self.path.read_text()
        return self._label

    def measure_age(self):
        return time.time() - self.started


def measure_export(export):
    start = time.time()
    export()
    return time.time() - start


def check_sku(sku):
    if not re.match(r'^[A-Z]{3}-[0-9]+$', sku):
        raise ValueError(sku)

    return re.search('^[A-Z]+$', sku) is not None


def trace_calls(func):
    def call_traced(*args, **kwargs):
        logger.info(func)
        return func(*args, **kwargs)

    return call_traced


def merge_settings(defaults, overrides):
    merged = defaults.copy()
    merged.update(overrides)
    return merged


def merge_shallow(defaults, overrides):
    merged = copy.copy(defaults)
    merged.update(overrides)
    return merged


def merge_pairs(defaults, overrides):
    merged = dict(defaults)
    merged.update((name, value) for name, value in overrides)
    return merged


def merge_items(defaults, overrides):
    return dict(list(defaults.items()) + list(overrides.items()))


def merge_keywords(defaults, overrides):
    return dict(defaults, **overrides)


def read_manifest(path):
    try:
        return path.read_text()
    except OSError as error:
        if error.errno == errno.ENOENT:
            return ''
        raise


def store_manifest(path, text):
    try:
        path.write_text(text)
    except OSError as error:
        if error.errno not in (errno.EACCES, errno.EPERM):
            raise


def store_orders(stream, orders):
    stream.write(json.dumps(orders))


def load_orders(stream):
    return json.loads(stream.read())


def decode_orders(payload):
    return json.loads(payload.decode('utf-8'))


def convert_label(command, label):
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    output, _ = process.communicate(label)
    if process.returncode != 0:
        raise RuntimeError(command)

    return output


def export_orders(export):
    try:
        export()
    except ValueError:
        logger.error(traceback.format_exc())
        report = sys.exc_info()[1]
        print(report)


def count_orders(orders):
    totals = OrderedDict()
    regions = collections.OrderedDict()
    for order in orders:
        totals[order.sku] = order.total
        regions[order.sku] = order.region
    return totals, regions


def read_order_number(text):
    found = re.search(r'order (?P<number>[0-9]+)', text)
    if found:
        return found.group('number')

    return None


def parse_due_date(text):
    return datetime.strptime(text, '%Y-%m-%d')


def parse_shipped_at(text):
    return datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ')


def name_module(filename):
    return filename[: filename.find('.py')]


def read_address_domain(address):
    return address[address.index('@') + 1 :]


def check_comment(line):
    return line.find('#') >= 0


def check_bare(line):
    return line.find('#') == -1

"""Values stored only to be tested, dicts unpacked into one, and objects copied field by field."""

import re


class Label:
    def __init__(self, *, sku, region, weight, price=0):
        self.sku = sku
        self.region = region
        self.weight = weight
        self.price = price

    def to_dict(self):
        return {'sku': self.sku, 'region': self.region, 'weight': self.weight}


def find_region(regions, order):
    region = regions.get(order)
    if region is None:
        return None

    return region.upper()


def read_order_number(text):
    found = re.search(r'order (?P<number>[0-9]+)', text)
    if found:
        return found.group('number')

    return None


async def read_reply(channel):
    reply = await channel.get()
    if not reply:
        raise ValueError(channel)

    return reply


def merge_layers(defaults, shop, customer):
    return {**defaults, **shop, **customer}


def merge_sources(read, folder, paths):
    return {
        **read(folder),
        **read(folder.parent),
        **{path: read(path) for path in paths},
    }


def convert_order(order, price):
    return Label(sku=order.sku, region=order.region, weight=order.weight, price=price)


def load_label(saved):
    return Label(sku=saved['sku'], region=saved['region'], weight=saved['weight'])

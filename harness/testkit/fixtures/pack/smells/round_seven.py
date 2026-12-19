"""The round-seven quiet cases: comparisons and error translations no detector reports."""

from dataclasses import dataclass
from typing import Literal

import msgspec


class LookupFailed(LookupError):
    pass


@dataclass(kw_only=True)
class Order:
    status: int | None


@dataclass(kw_only=True)
class Invoice:
    kind: str


@dataclass(kw_only=True)
class Shipment:
    kind: str


class Ticket(msgspec.Struct):
    state: Literal['open', 'closed']


def is_ready(order: Order) -> bool:
    return isinstance(order, Order) and order.status == 200


def is_missing(order: Order) -> bool:
    return isinstance(order, Order) and order.status is None


def is_failed(order: Order) -> bool:
    return isinstance(order, Order) and order.status == 500


def is_paid(invoice: Invoice) -> bool:
    return isinstance(invoice, Invoice) and invoice.kind == 'paid'


def is_refund(invoice: Invoice) -> bool:
    return isinstance(invoice, Invoice) and invoice.kind == 'refund'


def is_split(shipment: Shipment) -> bool:
    return isinstance(shipment, Shipment) and shipment.kind == 'split'


def is_bulk(shipment: Shipment) -> bool:
    return isinstance(shipment, Shipment) and shipment.kind == 'bulk'


def is_open(ticket: Ticket) -> bool:
    return isinstance(ticket, Ticket) and ticket.state == 'open'


def is_closed(ticket: Ticket) -> bool:
    return isinstance(ticket, Ticket) and ticket.state == 'closed'


def is_reopened(ticket: Ticket) -> bool:
    return isinstance(ticket, Ticket) and ticket.state == 'open'


def find_user(text: str) -> int:
    try:
        return int(text)
    except ValueError as error:
        raise LookupFailed('user not found') from error


def find_order(text: str) -> int:
    try:
        return int(text)
    except ValueError as error:
        raise LookupFailed('order not found') from error

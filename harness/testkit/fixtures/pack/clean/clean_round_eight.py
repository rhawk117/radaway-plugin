"""Names, times and arguments that look like a smell and are not one: none of these may fire."""

from datetime import datetime
from typing import Protocol


class Query(Protocol):
    def where(self, condition: bool) -> Query: ...


class Order:
    created_at: datetime
    expires_at: datetime | None = None


def check_expiring(order: Order) -> bool:
    return order.expires_at is not None


def check_unlimited(order: Order) -> bool:
    return order.expires_at is None


def select_recent(query: Query, cutoff: datetime) -> Query:
    return query.where(Order.created_at >= cutoff)


def open_client(connect: type[Query], host: str) -> Query:
    return connect(host, timeout=None, retries=None)


def follow_redirect(address: str) -> str:
    return address.strip()


def upsert_order(order: Order) -> Order:
    return order


def hold_lock(name: str) -> str:
    return name.lower()


def interpret_status(status: str) -> str:
    return status.title()


def forget_session(token: str) -> str:
    return token.upper()

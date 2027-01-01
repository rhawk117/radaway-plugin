"""Names, times and arguments that look like a smell and are not one: none of these may fire."""

import os.path
import time
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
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


def check_expired(order: Order, moment: datetime) -> bool:
    return order.created_at <= moment


def check_timed_out(started: float, limit: float) -> bool:
    return time.monotonic() - started > limit


def select_today(query: Query) -> Query:
    return query.where(Order.created_at >= datetime.now())


def find_folder(path: Path) -> Path:
    if path.is_file():
        return path.parent

    return path


def normalize_address(address: str) -> str:
    return os.path.normpath(address)


def extend_row(row: list[str], columns: Sequence[str], blank: str) -> list[str]:
    while len(row) < len(columns):
        row.append(blank)

    return row


def name_flag(flag: str) -> str:
    return flag.removeprefix('--')


def strip_quote(text: str) -> str:
    if text.startswith(('"', "'")):
        return text[1:]

    return text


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

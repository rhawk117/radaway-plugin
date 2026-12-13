"""None tests that truthiness could not replace, and guards that cannot move: none may fire."""

from dataclasses import dataclass
from typing import Protocol


class Store(Protocol):
    def read(self, key: str) -> str | None: ...


@dataclass(frozen=True, kw_only=True)
class Window:
    port: int | None = None
    label: str | None = None


def check_reserved(window: Window) -> bool:
    return window.port is not None and window.port < 1024


def check_blank(window: Window) -> bool:
    return window.label is not None and not window.label


def check_readable(store: Store | None, *, ready: bool) -> bool:
    return store is not None and ready


def read_long(store: Store, key: str) -> str | None:
    found = store.read(key)
    if not found:
        return None

    if found.isspace():
        return None

    return found

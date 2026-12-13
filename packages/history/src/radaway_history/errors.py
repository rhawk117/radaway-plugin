"""Why history cannot be read: a branch with no commits yet, or an unreadable repository."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from pathlib import Path


class HistoryError(RadawayError):
    pass


class EmptyHistoryError(HistoryError):
    def __init__(self, *, repository: Path) -> None:
        self.repository = repository
        super().__init__(f'{repository} has no commits yet')


class HistoryUnreadableError(HistoryError):
    def __init__(self, *, repository: Path, detail: str) -> None:
        self.repository = repository
        self.detail = detail
        super().__init__(f'cannot read the history of {repository}: {detail}')

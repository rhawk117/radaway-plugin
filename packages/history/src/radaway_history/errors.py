"""What can stop history from being read: no git, or a log git refused to give."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from pathlib import Path


class HistoryError(RadawayError):
    pass


class GitMissingError(HistoryError):
    def __init__(self) -> None:
        super().__init__('git is not on PATH')


class GitLogError(HistoryError):
    def __init__(self, *, repository: Path, detail: str) -> None:
        self.repository = repository
        self.detail = detail
        super().__init__(f'git log failed in {repository}: {detail}')

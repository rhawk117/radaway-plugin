"""Why a study package cannot be unpacked: an unreadable clone, or one without the commit."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from pathlib import Path


class StudyError(RadawayError):
    pass


class CloneUnreadableError(StudyError):
    def __init__(self, *, package: str, clone: Path, detail: str) -> None:
        self.package = package
        self.clone = clone
        self.detail = detail
        super().__init__(f'cannot read the clone of {package} at {clone}: {detail}')


class CloneLacksCommitError(StudyError):
    def __init__(self, *, package: str, commit: str) -> None:
        self.package = package
        self.commit = commit
        super().__init__(f'the clone of {package} lacks commit {commit}')

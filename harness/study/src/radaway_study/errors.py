"""Why a study cannot run: an unreadable clone, one without the commit, or a repeated measure label."""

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


class RepeatedMeasureLabelError(StudyError):
    def __init__(self, *, label: str) -> None:
        self.label = label
        super().__init__(f'the study design names more than one measure {label!r}')

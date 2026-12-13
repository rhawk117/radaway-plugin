"""Why a report command refuses, and the problems that keep a report from being signed off."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


class ReportError(RadawayError):
    pass


class ReportMissingError(ReportError):
    def __init__(self, *, path: Path) -> None:
        self.path = path
        super().__init__(f'no report at {path}')


class UnknownFindingError(ReportError):
    def __init__(self, *, identifiers: Sequence[str]) -> None:
        self.identifiers = list(identifiers)
        super().__init__(f'no finding with id {", ".join(self.identifiers)} in this report')


class GateMissingError(ReportError):
    def __init__(self) -> None:
        super().__init__('a fix needs --gate: the command that proves it, such as the test suite')


class GateFailedError(ReportError):
    def __init__(self, *, code: int, output: str) -> None:
        self.code = code
        self.output = output
        super().__init__(f'gate failed (exit {code}), not recorded:\n{output}')


class GitMissingError(ReportError):
    def __init__(self) -> None:
        super().__init__('git is not on PATH')


class GitCommandError(ReportError):
    def __init__(self, *, arguments: Sequence[str], detail: str) -> None:
        self.arguments = list(arguments)
        self.detail = detail
        super().__init__(f'git {" ".join(self.arguments)} failed: {detail}')


class UnfinishedReportError(ReportError):
    pass


class PendingFindingError(UnfinishedReportError):
    def __init__(self, *, identifier: str) -> None:
        self.identifier = identifier
        super().__init__(f'{identifier} is still pending: decide it')


class EmptySectionError(UnfinishedReportError):
    def __init__(self, *, name: str) -> None:
        self.name = name
        super().__init__(f'section "{name}" is empty: record it')


class OpenCorrectnessRowError(UnfinishedReportError):
    def __init__(self, *, row: str) -> None:
        self.row = row
        super().__init__(f'unresolved correctness row (add the test, fix it, or record why): {row}')


class UngatedFixError(UnfinishedReportError):
    def __init__(self, *, identifier: str) -> None:
        self.identifier = identifier
        super().__init__(f'{identifier} is fixed without a passing gate: decide with --gate')


class MissingFinalReadingError(UnfinishedReportError):
    def __init__(self) -> None:
        super().__init__('findings were fixed but no final reading exists: reread')


class StillFiringError(UnfinishedReportError):
    def __init__(self, *, identifier: str) -> None:
        self.identifier = identifier
        super().__init__(f'{identifier} is marked fixed but still fires: reopen it or fix it')

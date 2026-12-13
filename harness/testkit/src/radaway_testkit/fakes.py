"""Commands that do nothing but succeed, fail or break, to drive the shared command line."""

from dataclasses import dataclass

from radaway_core.errors import RadawayError


@dataclass(slots=True, kw_only=True, frozen=True)
class FixedCommand:
    name: str
    summary: str = 'returns a fixed exit code'
    outcome: int = 0

    def run(self) -> int:
        return self.outcome


class InstrumentBrokenError(RadawayError):
    def __init__(self) -> None:
        super().__init__('the instrument broke')


@dataclass(slots=True, kw_only=True, frozen=True)
class BrokenCommand:
    name: str = 'broken'
    summary: str = 'raises a radaway failure'

    def run(self) -> int:
        raise InstrumentBrokenError

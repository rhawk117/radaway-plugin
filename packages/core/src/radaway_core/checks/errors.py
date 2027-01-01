"""A check asked for by a name that no rule and no detector has."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Sequence


class UnknownCheckError(RadawayError):
    def __init__(self, *, names: Sequence[str]) -> None:
        self.names = names
        super().__init__(f'no rule or detector is called {", ".join(names)}')

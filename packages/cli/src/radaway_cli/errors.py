"""What the command line refuses before any command runs."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Sequence


def join_choices(names: Sequence[str]) -> str:
    *rest, last = names
    if not rest:
        return last
    return f'{", ".join(rest)} or {last}'


class MissingPathError(RadawayError):
    def __init__(self) -> None:
        super().__init__('check needs a path: a package, its tests or a file')


class SubjectMissingError(RadawayError):
    def __init__(self, *, kind: str) -> None:
        self.kind = kind
        super().__init__(f'a {kind} report needs --package and --tests')


class CommandChoiceError(RadawayError):
    def __init__(self, tokens: Sequence[str], choices: Sequence[str]) -> None:
        problem = f'unknown command "{tokens[0]}"' if tokens else 'a command is required'
        super().__init__(f'{problem}; choose from {join_choices(choices)}')

"""Why the lint catalog could not answer: the linter is not installed, or it failed."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Sequence


class CatalogError(RadawayError):
    pass


class LinterMissingError(CatalogError):
    def __init__(self, *, tool: str) -> None:
        self.tool = tool
        super().__init__(f'{tool} is not on PATH, so the installed rules cannot be read')


class LinterFailedError(CatalogError):
    def __init__(self, *, arguments: Sequence[str], code: int, detail: str) -> None:
        self.arguments = list(arguments)
        self.code = code
        self.detail = detail
        lines = tuple(line for line in detail.splitlines() if line.strip())
        last = lines[-1] if lines else 'no error output'
        super().__init__(f'{self.arguments[0]} exited {code}: {last}')


class EslintMissingError(CatalogError):
    def __init__(self) -> None:
        super().__init__('eslint is not installed in this repository (node cannot resolve it)')

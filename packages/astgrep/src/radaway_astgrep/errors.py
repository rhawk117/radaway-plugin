"""What can go wrong with the rule pack or the ast-grep that applies it."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from pathlib import Path


class RulePackError(RadawayError):
    pass


class AstGrepMissingError(RulePackError):
    def __init__(self) -> None:
        super().__init__(
            'ast-grep is missing; it ships with radaway-astgrep as the ast-grep-cli package'
        )


class RuleConfigError(RulePackError):
    def __init__(self, *, detail: str) -> None:
        self.detail = detail
        super().__init__(f'ast-grep could not load the rule pack: {detail}')


class QueryRefusedError(RulePackError):
    def __init__(self, *, reason: str) -> None:
        self.reason = reason
        super().__init__(f'refused the ast-grep query: {reason}')


class RuleFileError(RulePackError):
    def __init__(self, *, file: Path, detail: str) -> None:
        self.file = file
        self.detail = detail
        super().__init__(f'{file} is not a radaway rule: {detail}')


class RuleLanguageError(RulePackError):
    def __init__(self, *, rule_id: str, language: str) -> None:
        self.rule_id = rule_id
        self.language = language
        super().__init__(f'{rule_id} is written for {language}, and radaway reads Python only')

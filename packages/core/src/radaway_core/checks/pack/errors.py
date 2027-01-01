"""What can go wrong with a rule file, shipped or configured."""

from typing import TYPE_CHECKING

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from pathlib import Path


class RulePackError(RadawayError):
    pass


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

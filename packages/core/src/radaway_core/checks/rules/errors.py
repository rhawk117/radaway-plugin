"""What can go wrong when ast-grep runs the rules or a query."""

from radaway_core.checks.pack.errors import RulePackError


class AstGrepMissingError(RulePackError):
    def __init__(self) -> None:
        super().__init__(
            'ast-grep is missing; it ships with radaway-core as the ast-grep-cli package'
        )


class RuleConfigError(RulePackError):
    def __init__(self, *, detail: str) -> None:
        self.detail = detail
        super().__init__(f'ast-grep could not load the rule pack: {detail}')


class QueryRefusedError(RulePackError):
    def __init__(self, *, reason: str) -> None:
        self.reason = reason
        super().__init__(f'refused the ast-grep query: {reason}')

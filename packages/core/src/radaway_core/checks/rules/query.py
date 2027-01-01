"""A read-only ast-grep query: `run` or an inline-rule `scan`, never a rewrite."""

import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.checks.rules.errors import QueryRefusedError
from radaway_core.checks.rules.scan import locate_ast_grep

if TYPE_CHECKING:
    from collections.abc import Sequence

QUERY_SUBCOMMANDS = frozenset({'run', 'scan'})
REWRITING_FLAGS = frozenset({'-U', '--update-all', '-r', '--rewrite', '-i', '--interactive'})
INLINE_RULES = '--inline-rules'
LONG_PREFIX = '--'
SHORT_FLAG_LENGTH = 2


def read_flag(token: str) -> str:
    if not token.startswith(LONG_PREFIX):
        return token[:SHORT_FLAG_LENGTH]

    name, *_ = token.split('=')
    return name


@dataclass(slots=True, kw_only=True, frozen=True)
class QueryPolicy:
    tokens: Sequence[str] = ()

    @property
    def subcommand(self) -> str | None:
        return next(iter(self.tokens), None)

    @property
    def flags(self) -> frozenset[str]:
        return frozenset(map(read_flag, self.tokens))

    @property
    def rewriting_flags(self) -> frozenset[str]:
        return REWRITING_FLAGS.intersection(self.flags)

    def get_query_problem(self) -> QueryRefusedError | None:
        if self.subcommand not in QUERY_SUBCOMMANDS:
            return QueryRefusedError(reason='start with run or scan')

        if self.rewriting_flags:
            named = ', '.join(sorted(self.rewriting_flags))
            return QueryRefusedError(reason=f'{named} would rewrite files')

        if self.subcommand == 'scan' and INLINE_RULES not in self.flags:
            return QueryRefusedError(reason='a scan needs --inline-rules; use the check command')

        return None


def run_query(tokens: Sequence[str]) -> int:
    policy = QueryPolicy(tokens=tokens)
    if problem := policy.get_query_problem():
        raise problem

    command = (locate_ast_grep(), *tokens)
    completed = subprocess.run(command, check=False)  # noqa: S603  ast-grep's resolved path, then a run or inline-rule scan already checked for rewriting flags
    return completed.returncode

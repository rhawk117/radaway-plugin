"""Read-only ast-grep queries, for a pattern no rule of the pack covers."""

from dataclasses import dataclass
from typing import Annotated

from cyclopts import Parameter
from radaway_core.checks.rules.query import run_query

QUERY_OPTIONS = Parameter(allow_leading_hyphen=True, help='run or an inline-rule scan')

type QueryToken = Annotated[str, QUERY_OPTIONS]


@dataclass(slots=True, kw_only=True, frozen=True)
class QueryCommand:
    name: str = 'query'
    summary: str = (
        'Search code with `ast-grep run` or `ast-grep scan --inline-rules`; '
        'rewriting flags are refused.'
    )

    def run(self, *tokens: QueryToken) -> int:
        return run_query(tokens)

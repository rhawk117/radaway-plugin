"""A read-only ast-grep query: `run` or an inline-rule `scan`, never a rewrite."""

import subprocess
from typing import TYPE_CHECKING

from radaway_astgrep.errors import QueryRefusedError
from radaway_astgrep.scan import locate_ast_grep

if TYPE_CHECKING:
    from collections.abc import Sequence

QUERY_SUBCOMMANDS = frozenset({'run', 'scan'})
REWRITING_FLAGS = frozenset({'-U', '--update-all', '-r', '--rewrite', '-i', '--interactive'})
INLINE_RULES = '--inline-rules'


def check_query(tokens: Sequence[str]) -> None:
    subcommand = next(iter(tokens), None)
    if subcommand not in QUERY_SUBCOMMANDS:
        raise QueryRefusedError(reason='start with run or scan')

    rewriting = sorted(REWRITING_FLAGS.intersection(tokens))
    if rewriting:
        raise QueryRefusedError(reason=f'{", ".join(rewriting)} would rewrite files')

    if subcommand == 'scan' and INLINE_RULES not in tokens:
        raise QueryRefusedError(reason='a scan needs --inline-rules; use the scan command')


def run_query(tokens: Sequence[str]) -> int:
    check_query(tokens)
    command = (locate_ast_grep(), *tokens)
    completed = subprocess.run(command, check=False)  # noqa: S603  ast-grep's resolved path, then a run or inline-rule scan already checked for rewriting flags
    return completed.returncode

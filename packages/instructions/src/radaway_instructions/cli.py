"""The instructions command line: extract instruction items, or search the installed lint rules."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_core.cli import EXIT_OK, Program, create_app, run_app
from radaway_core.util import format_json

from radaway_instructions.catalog import (
    CatalogTool,
    LintRepository,
    Query,
    create_catalog_router,
)
from radaway_instructions.extract import extract_items

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = Program(
    name='radaway-instructions',
    help=(
        'Agent instruction files as numbered items, and the lint rules a repository has installed.'
    ),
)

type RepositoryArgument = Annotated[Path, Parameter(help='the repository root')]
type ToolArgument = Annotated[CatalogTool, Parameter(help='the catalog to search')]
type TermArguments = Annotated[str, Parameter(help='every term must appear, case ignored')]
type DeepFlag = Annotated[bool, Parameter(help='also search rule explanations')]


@dataclass(slots=True, kw_only=True, frozen=True)
class ExtractCommand:
    name: str = 'extract'
    summary: str = 'split every agent instruction file into numbered items'

    def run(self, repository: RepositoryArgument, /) -> int:
        items = extract_items(repository.resolve())
        print(format_json(items))
        return EXIT_OK


@dataclass(slots=True, kw_only=True, frozen=True)
class CatalogCommand:
    name: str = 'catalog'
    summary: str = 'search the lint rules or settings installed in a repository'

    def run(
        self,
        tool: ToolArgument,
        repository: RepositoryArgument,
        /,
        *terms: TermArguments,
        deep: DeepFlag = False,
    ) -> int:
        query = Query(terms=terms, deep=deep)
        lint = LintRepository(root=repository.resolve())
        matches = create_catalog_router().dispatch(tool, lint, query)
        print(format_json(matches))
        return EXIT_OK


def create_instructions_app() -> App:
    return create_app(PROGRAM, (ExtractCommand(), CatalogCommand()))


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM.name, create_instructions_app(), argv)

"""Agent instruction files as numbered items, and the lint rules a repository could use instead."""

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter
from radaway_core.instructions.catalog import LintRepository, Query, create_catalog_router
from radaway_core.instructions.extract import extract_items
from radaway_core.util.encoding import format_json

from radaway_cli.app import ExitCode

type RepositoryArgument = Annotated[Path, Parameter(help='the repository root')]
type FindOption = Annotated[
    tuple[str, ...],
    Parameter(help="search ruff's rules: every term must appear", consume_multiple=True),
]
type SettingsFlag = Annotated[bool, Parameter(help="search ruff's settings instead of its rules")]
type DeepFlag = Annotated[bool, Parameter(help='also search the rule explanations')]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class SearchArguments:
    find: FindOption = ()
    settings: SettingsFlag = False
    deep: DeepFlag = False

    @property
    def is_search(self) -> bool:
        return self.settings or bool(self.find)

    def search_catalog(self, repository: Path) -> object:
        tool = 'ruff-settings' if self.settings else 'ruff-rules'
        query = Query(terms=self.find, deep=self.deep)
        return create_catalog_router().dispatch(tool, LintRepository(root=repository), query)


@dataclass(slots=True, kw_only=True, frozen=True)
class InstructionsCommand:
    name: str = 'instructions'
    summary: str = (
        'List what the agent instruction files ask for, or find a lint rule that does it.'
    )

    def run(
        self, repository: RepositoryArgument, /, arguments: SearchArguments | None = None
    ) -> int:
        search = arguments or SearchArguments()
        root = repository.resolve()
        found = search.search_catalog(root) if search.is_search else extract_items(root)
        print(format_json(found))
        return ExitCode.PASSED

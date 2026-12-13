"""What an import statement brings into a module, resolved to module names."""

import ast
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_radengine.corpus.domain import SourceFile


def resolve_module(source: SourceFile, node: ast.ImportFrom) -> str:
    package = source.path.endswith('__init__.py')
    base = source.module.split('.')
    keep = len(base) - node.level + int(package)
    prefix = base[:keep] if node.level else []
    parts = [*prefix, node.module] if node.module is not None else prefix
    return '.'.join(parts)


def read_import_targets(source: SourceFile, node: ast.Import | ast.ImportFrom) -> Sequence[str]:
    if isinstance(node, ast.Import):
        return tuple(alias.name for alias in node.names)
    parent = resolve_module(source, node)
    return (parent, *[f'{parent}.{alias.name}' for alias in node.names])

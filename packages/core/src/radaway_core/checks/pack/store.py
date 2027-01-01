"""Where the rule pack lives, and what it says: its rules, their notes, and the weights."""

import itertools
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import yaml

from radaway_core.checks.pack.domain import RuleDocument, Weights
from radaway_core.checks.pack.errors import RuleFileError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.taxonomy import Principle

RULE_GLOB = '*.yml'
PACKAGE = 'radaway_core.checks.pack'


def read_rule_documents(path: Path) -> Sequence[RuleDocument]:
    documents = yaml.safe_load_all(path.read_text(encoding='utf-8'))
    try:
        return tuple(msgspec.convert(document, RuleDocument) for document in documents if document)
    except msgspec.ValidationError as error:
        raise RuleFileError(file=path, detail=str(error)) from error


def read_rule_folder(folder: Path) -> Sequence[RuleDocument]:
    files = folder.rglob(RULE_GLOB)
    documents = map(read_rule_documents, files)
    return tuple(itertools.chain.from_iterable(documents))


@dataclass(slots=True, kw_only=True, frozen=True)
class RulePack:
    root: Path

    @property
    def config(self) -> Path:
        return self.root.joinpath('sgconfig.yml')

    @property
    def rules_directory(self) -> Path:
        return self.root.joinpath('rules')

    @property
    def weights_file(self) -> Path:
        return self.root.joinpath('weights.toml')

    def load_rules(self) -> Sequence[RuleDocument]:
        return read_rule_folder(self.rules_directory)

    def load_weights(self) -> Weights:
        return msgspec.toml.decode(self.weights_file.read_bytes(), type=Weights)

    def load_principles(self) -> dict[str, Principle]:
        return {rule.rule_id: rule.principle for rule in self.load_rules()}

    def load_notes(self) -> dict[str, str]:
        notes = {rule.rule_id: rule.note for rule in self.load_rules()}
        notes.update(self.load_weights().note)
        return notes


def open_rule_pack() -> RulePack:
    located = resources.files(PACKAGE).joinpath('assets')
    root = Path(str(located))
    return RulePack(root=root)

"""Runs ast-grep with the rule pack and the configured rule folders, and decodes every hit."""

import itertools
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import yaml
from radaway_core.settings import Configuration

from radaway_astgrep.domain import RuleHit
from radaway_astgrep.errors import AstGrepMissingError, RuleConfigError, RuleLanguageError
from radaway_astgrep.store import open_rule_pack, read_rule_folder

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.taxonomy import Principle

    from radaway_astgrep.domain import RuleDocument
    from radaway_astgrep.store import RulePack

CONFIG_ERROR = 2
ERROR_SEVERITY = 'error'
VERB_RULE = 'name-missing-verb'
DETAIL_LENGTH = 600
HIT_DECODER = msgspec.json.Decoder(RuleHit)


def run_ast_grep(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603  the command is ast-grep's resolved path, a config radaway wrote and paths as data


def write_scan_config(folder: Path, rule_folders: Sequence[Path]) -> Path:
    config = folder.joinpath('sgconfig.yml')
    listed = {'ruleDirs': tuple(str(rule_folder) for rule_folder in rule_folders)}
    config.write_text(yaml.safe_dump(listed), encoding='utf-8')
    return config


def locate_ast_grep() -> str:
    if (executable := shutil.which('ast-grep')) is None:
        raise AstGrepMissingError

    return executable


@dataclass(slots=True, kw_only=True, frozen=True)
class RuleScanner:
    pack: RulePack = field(default_factory=open_rule_pack)
    executable: str = field(default_factory=locate_ast_grep)
    configuration: Configuration = field(default_factory=Configuration)

    @property
    def rule_folders(self) -> Sequence[Path]:
        return (self.pack.rules_directory, *self.configuration.rule_folders)

    def load_configured_rules(self) -> Sequence[RuleDocument]:
        documents = map(read_rule_folder, self.configuration.rule_folders)
        return tuple(itertools.chain.from_iterable(documents))

    def load_principles(self) -> dict[str, Principle]:
        configured = {rule.rule_id: rule.principle for rule in self.load_configured_rules()}
        return {**self.pack.load_principles(), **configured}

    def find_language_problem(self) -> RuleLanguageError | None:
        foreign = (rule for rule in self.load_configured_rules() if not rule.is_python)
        if not (rule := next(foreign, None)):
            return None

        return RuleLanguageError(rule_id=rule.rule_id, language=rule.language)

    def check_known_verb(self, hit: RuleHit) -> bool:
        return hit.rule_id == VERB_RULE and hit.first_word in self.configuration.settings.verbs

    def check_kept(self, line: str) -> bool:
        hit = HIT_DECODER.decode(line)
        return not (self.check_known_verb(hit) or self.configuration.check_excluded(hit.path))

    def run_scan(self, arguments: Sequence[str]) -> Sequence[str]:
        if problem := self.find_language_problem():
            raise problem

        disabled = tuple(f'--off={name}' for name in self.configuration.settings.disable)
        with tempfile.TemporaryDirectory(prefix='radaway-') as folder:
            config = write_scan_config(Path(folder), self.rule_folders)
            command = [self.executable, 'scan', '-c', str(config), '--json=stream', *disabled]
            command.extend(arguments)
            completed = run_ast_grep(command)
        if completed.returncode >= CONFIG_ERROR:
            detail = completed.stderr.strip()
            raise RuleConfigError(detail=detail[-DETAIL_LENGTH:])

        lines = filter(str.strip, completed.stdout.splitlines())
        return tuple(filter(self.check_kept, lines))

    def scan(self, targets: Sequence[Path]) -> Sequence[RuleHit]:
        paths = tuple(str(target) for target in targets)
        lines = self.run_scan(paths)
        return tuple(map(HIT_DECODER.decode, lines))

    def stream(self, targets: Sequence[Path], rule_filter: str | None) -> int:
        arguments = [str(target) for target in targets]
        if rule_filter is not None:
            arguments.extend(('--filter', rule_filter))

        if lines := self.run_scan(arguments):
            print('\n'.join(lines))

        severities = {HIT_DECODER.decode(line).severity for line in lines}
        return int(ERROR_SEVERITY in severities)

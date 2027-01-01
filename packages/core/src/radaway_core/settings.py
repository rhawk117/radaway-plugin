"""radaway's settings: up to three JSON files layered over the defaults, each checked on load."""

import os
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Annotated, Any, Literal

import msgspec

from radaway_core.errors import RadawayError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

CONFIG_FILE = 'config.json'
GIT_MARKER = '.git'
RULES_FOLDER = 'rules'
LOCAL_FOLDER = 'local'
PLUGIN_FOLDER = 'radaway'
CLAUDE_FOLDER = '.claude'
CONFIG_DIRECTORY_VARIABLE = 'CLAUDE_CONFIG_DIR'
SCHEMA_DIALECT = 'https://json-schema.org/draft/2020-12/schema'
SCHEMA_ID = (
    'https://raw.githubusercontent.com/rhawk117/radaway-plugin/main/schemas/settings.schema.json'
)
SCHEMA_DESCRIPTION = (
    'One of ~/.claude/radaway/config.json, .claude/radaway/config.json or '
    '.claude/radaway/local/config.json; later files override earlier ones.'
)

type ScopeName = Literal['global', 'repository', 'local']
type ScopeFolders = dict[ScopeName, Path]
type Layer = Mapping[str, Any]
type Threshold = Annotated[int, msgspec.Meta(ge=0)]
type Weightings = Annotated[dict[str, Threshold], msgspec.Meta(description='weight by name')]


def describe_threshold(description: str) -> msgspec.Meta:
    return msgspec.Meta(ge=0, description=description)


type ScatterSites = Annotated[
    int, describe_threshold('scattered-discriminator: sites testing a field')
]
type ClumpSize = Annotated[int, describe_threshold('data-clumps: parameters that travel together')]
type ClumpFunctions = Annotated[int, describe_threshold('data-clumps: functions sharing a clump')]
type ClumpParameters = Annotated[int, describe_threshold('data-clumps: most parameters compared')]
type SchemaModules = Annotated[
    int, describe_threshold('implicit-schema: modules indexing a mapping')
]
type SchemaKeys = Annotated[int, describe_threshold('implicit-schema: string keys they share')]
type MappingSites = Annotated[int, describe_threshold('repeated-error-mapping: handlers')]
type EnvyAccesses = Annotated[int, describe_threshold('feature-envy: reads of another object')]
type EnvyRatio = Annotated[int, describe_threshold('feature-envy: times its own reads')]
type SeamFiles = Annotated[int, describe_threshold('test-seam-gap: test files patching a name')]
type WrapperCallers = Annotated[int, describe_threshold('thin-wrapper: most callers')]
type HelperLines = Annotated[int, describe_threshold('thin-wrapper: most lines')]
type CloneStatements = Annotated[int, describe_threshold('structural-clone: function statements')]
type CloneLoopStatements = Annotated[int, describe_threshold('structural-clone: loop statements')]
type CohesionMethods = Annotated[int, describe_threshold('low-cohesion: methods before judging')]
type IndexRepeats = Annotated[int, describe_threshold('repeated-index: reads of one index')]
type ConstantImporters = Annotated[int, describe_threshold('constant-dependencies: importers')]
type ConstantImports = Annotated[int, describe_threshold('constant-dependencies: constants')]
type LineExpressions = Annotated[
    int, describe_threshold('dense-line: most expressions a line holds')
]
type ScriptStatements = Annotated[int, describe_threshold('script-function: statements')]
type ScriptLocals = Annotated[int, describe_threshold('script-function: locals threaded through')]
type AccumulatorLocals = Annotated[
    int, describe_threshold('accumulator-locals: collections filled')
]
type CopiedFields = Annotated[int, describe_threshold('field-by-field-copy: fields copied')]
type SchemaReference = Annotated[str, msgspec.Meta(description='the schema this file follows')]
type ExcludedPatterns = Annotated[list[str], msgspec.Meta(description='globs never measured')]
type DisabledNames = Annotated[list[str], msgspec.Meta(description='rules and detectors to skip')]
type Verb = Annotated[str, msgspec.Meta(pattern='^[a-z]+$')]
type KnownVerbs = Annotated[
    list[Verb], msgspec.Meta(description='verbs name-missing-verb accepts besides its own')
]


class SettingsError(RadawayError):
    def __init__(self, *, file: Path, detail: str) -> None:
        self.file = file
        self.detail = detail
        super().__init__(f'{file} is not valid radaway settings: {detail}')


class Limits(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    scatter_sites: ScatterSites = 3
    clump_size: ClumpSize = 3
    clump_functions: ClumpFunctions = 3
    clump_max_params: ClumpParameters = 8
    schema_modules: SchemaModules = 2
    schema_keys: SchemaKeys = 2
    mapping_sites: MappingSites = 2
    envy_accesses: EnvyAccesses = 4
    envy_ratio: EnvyRatio = 2
    seam_files: SeamFiles = 2
    wrapper_callers: WrapperCallers = 3
    helper_lines: HelperLines = 2
    clone_statements: CloneStatements = 4
    clone_loop_statements: CloneLoopStatements = 3
    cohesion_methods: CohesionMethods = 4
    index_repeats: IndexRepeats = 2
    constant_importers: ConstantImporters = 3
    constant_imports: ConstantImports = 4
    line_expressions: LineExpressions = 4
    script_statements: ScriptStatements = 8
    script_locals: ScriptLocals = 4
    accumulator_locals: AccumulatorLocals = 3
    copied_fields: CopiedFields = 3


class WeightOverrides(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    severity: Weightings = msgspec.field(default_factory=dict)
    detector: Weightings = msgspec.field(default_factory=dict)


class Settings(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    schema: SchemaReference = msgspec.field(name='$schema', default='')
    exclude: ExcludedPatterns = msgspec.field(default_factory=list)
    disable: DisabledNames = msgspec.field(default_factory=list)
    verbs: KnownVerbs = msgspec.field(default_factory=list)
    limits: Limits = msgspec.field(default_factory=Limits)
    weights: WeightOverrides = msgspec.field(default_factory=WeightOverrides)


def read_layer(file: Path) -> Layer:
    try:
        layer = msgspec.json.decode(file.read_bytes())
        msgspec.convert(layer, Settings)
    except (msgspec.DecodeError, msgspec.ValidationError) as error:
        raise SettingsError(file=file, detail=str(error)) from error

    return layer


@dataclass(frozen=True, slots=True, kw_only=True)
class LayeredSettings:
    exclude: dict[str, None] = field(default_factory=dict)
    disable: dict[str, None] = field(default_factory=dict)
    verbs: dict[str, None] = field(default_factory=dict)
    limits: dict[str, int] = field(default_factory=dict)
    severity: dict[str, int] = field(default_factory=dict)
    detector: dict[str, int] = field(default_factory=dict)

    def add_layer(self, layer: Layer) -> None:
        weights = layer.get('weights', {})
        excluded = layer.get('exclude', ())
        disabled = layer.get('disable', ())
        verbs = layer.get('verbs', ())
        self.exclude.update(dict.fromkeys(excluded))
        self.disable.update(dict.fromkeys(disabled))
        self.verbs.update(dict.fromkeys(verbs))
        self.limits.update(layer.get('limits', {}))
        self.severity.update(weights.get('severity', {}))
        self.detector.update(weights.get('detector', {}))

    def build_settings(self) -> Settings:
        weights = WeightOverrides(severity=self.severity, detector=self.detector)
        limits = msgspec.convert(self.limits, Limits)
        return Settings(
            exclude=list(self.exclude),
            disable=list(self.disable),
            verbs=list(self.verbs),
            limits=limits,
            weights=weights,
        )


def locate_global_folder() -> Path:
    configured = os.environ.get(CONFIG_DIRECTORY_VARIABLE, '')
    base = Path(configured) if configured else Path.home().joinpath(CLAUDE_FOLDER)
    return base.joinpath(PLUGIN_FOLDER)


def locate_scope_folders(root: Path) -> ScopeFolders:
    repository = root.joinpath(CLAUDE_FOLDER, PLUGIN_FOLDER)
    return {
        'global': locate_global_folder(),
        'repository': repository,
        'local': repository.joinpath(LOCAL_FOLDER),
    }


def find_repository_root(start: Path) -> Path:
    resolved = start.resolve()
    folders = (resolved, *resolved.parents)
    marked = (folder for folder in folders if folder.joinpath(GIT_MARKER).exists())
    return next(marked, resolved)


@dataclass(frozen=True, slots=True, kw_only=True)
class Configuration:
    root: Path = field(default_factory=Path.cwd)
    settings: Settings = field(default_factory=Settings)
    scopes: ScopeFolders = field(default_factory=dict)

    def move_root(self, root: Path) -> Configuration:
        resolved = root.resolve()
        return Configuration(root=resolved, settings=self.settings, scopes=self.scopes)

    @property
    def rule_folders(self) -> Sequence[Path]:
        folders = (folder.joinpath(RULES_FOLDER) for folder in self.scopes.values())
        return tuple(folder for folder in folders if folder.is_dir())

    def check_excluded(self, path: Path) -> bool:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            return False

        relative = PurePath(resolved.relative_to(self.root).as_posix())
        return any(relative.full_match(pattern) for pattern in self.settings.exclude)


def load_configuration(start: Path) -> Configuration:
    root = find_repository_root(start)
    scopes = locate_scope_folders(root)
    files = (folder.joinpath(CONFIG_FILE) for folder in scopes.values())
    layered = LayeredSettings()
    for file in filter(Path.is_file, files):
        layered.add_layer(read_layer(file))
    return Configuration(root=root, settings=layered.build_settings(), scopes=scopes)


def build_settings_schema() -> dict[str, Any]:
    schema = msgspec.json.schema(Settings)
    return {
        '$schema': SCHEMA_DIALECT,
        '$id': SCHEMA_ID,
        'title': 'radaway settings',
        'description': SCHEMA_DESCRIPTION,
        **schema,
    }

import ipaddress
from collections.abc import Iterable
from dataclasses import dataclass

SLASH = '/'


@dataclass(frozen=True, slots=True)
class KindInfo:
    api_version: str
    plural: str
    namespaced: bool


def default_kinds() -> dict[str, KindInfo]:
    core, apps, batch = 'v1', 'apps/v1', 'batch/v1'
    return {
        'Pod': KindInfo(api_version=core, plural='pods', namespaced=True),
        'Service': KindInfo(api_version=core, plural='services', namespaced=True),
        'Secret': KindInfo(api_version=core, plural='secrets', namespaced=True),
        'Event': KindInfo(api_version=core, plural='events', namespaced=True),
        'ConfigMap': KindInfo(api_version=core, plural='configmaps', namespaced=True),
        'Node': KindInfo(api_version=core, plural='nodes', namespaced=False),
        'Deployment': KindInfo(api_version=apps, plural='deployments', namespaced=True),
        'Job': KindInfo(api_version=batch, plural='jobs', namespaced=True),
    }


@dataclass(frozen=True, slots=True)
class RunResult:
    exit_code: int
    duration_seconds: float


def describe_clean_start() -> RunResult:
    return RunResult(exit_code=0, duration_seconds=0.0)


def create_thing(foo, baz) -> RunResult:
    return RunResult(exit_code=foo.bar.baz, duration_seconds=baz.spam)


def starts_with_slash(word: str) -> bool:
    return word.startswith(SLASH)


def strip_slash(word: str) -> str:
    return word.removeprefix(SLASH)


def add_slash(name: str) -> str:
    return f'{SLASH}{name}'


def is_slash_line(text: str) -> bool:
    first_word = next(iter(text.split(maxsplit=1)), '')
    return starts_with_slash(first_word) and SLASH not in strip_slash(first_word)


def classify_slash(word: str) -> str:
    return 'slash' if word else 'blank'


class LineClassifier:
    change_directory = 'cd'

    def classify(self, line: str) -> str:
        words = line.split(maxsplit=1)
        if not words:
            return 'blank'

        if is_slash_line(line):
            return classify_slash(words[0])

        if starts_with_slash(words[0]):
            return 'slash_path'

        if self.is_change_directory(line):
            return 'cd'

        return 'shell'

    def is_change_directory(self, line: str) -> bool:
        words = line.split()
        if not words or words[0] != self.change_directory:
            return False

        targets = words[1:]
        return len(targets) <= 1 and not any(map(str.isspace, targets))


@dataclass(frozen=True, slots=True)
class Network:
    version: int


def contains(networks: Iterable[ipaddress.IPv4Network], address: ipaddress.IPv4Address) -> bool:
    return any(address.version == network.version and address in network for network in networks)


def classify(address: str, networks: list[ipaddress.IPv4Network]) -> str:
    parsed = ipaddress.ip_address(address)
    if contains(networks, parsed):
        return 'cluster-service'

    if parsed.is_loopback:
        return 'loopback'

    if parsed.is_link_local:
        return 'link-local'

    return 'public'


@dataclass
class Buffer:
    complete_state: object | None
    suggestion: str | None


def has_menu(buffer: Buffer) -> bool:
    state = buffer.complete_state
    return state is not None and bool(state.completions)


def hide_suggestion_under_menu(buffer: Buffer) -> None:
    if has_menu(buffer):
        buffer.suggestion = None


@dataclass(frozen=True, slots=True)
class Evidence:
    level: str


def summarize_evidence(evidence: list[Evidence]) -> int:
    failing = [item for item in evidence if item.level == 'fail']
    suspect = [item for item in evidence if item.level == 'suspect']
    return len(failing) + len(suspect)


@dataclass(frozen=True, slots=True)
class Pod:
    init_container_statuses: tuple[str, ...]
    container_statuses: tuple[str, ...]

    def list_statuses(self) -> list[str]:
        return [*self.init_container_statuses, *self.container_statuses]


class ToolLookup:
    def __init__(self, catalog: dict[str, str]) -> None:
        self.catalog = catalog

    def find(self, name: str) -> str:
        return self.catalog[name]


class Agent:
    def __init__(self, catalog: dict[str, str]) -> None:
        self.catalog = catalog

    def pick_tool(self, name: str) -> str:
        tool = ToolLookup(catalog=self.catalog).find(name)
        return tool

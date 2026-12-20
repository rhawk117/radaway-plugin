"""Object storage read by name, through asdict and by a bare vars(): none may fire."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True, kw_only=True)
class Probe:
    host: str
    port: int


def read_host(probe: Probe) -> str:
    return probe.host


def read_port(probe: Probe) -> int:
    return probe.port


def as_fields(probe: Probe) -> dict[str, object]:
    return asdict(probe)


def read_locals() -> dict[str, object]:
    return vars()

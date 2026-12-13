"""Small helpers every radaway package shares."""

import msgspec


def check_exit_succeeded(code: int) -> bool:
    return code == 0


def format_json(value: object) -> str:
    encoded = msgspec.json.encode(value)
    return msgspec.json.format(encoded, indent=1).decode()

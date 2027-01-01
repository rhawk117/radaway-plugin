"""JSON the way every command prints it."""

import msgspec


def format_json(value: object) -> str:
    encoded = msgspec.json.encode(value)
    return msgspec.json.format(encoded, indent=1).decode()

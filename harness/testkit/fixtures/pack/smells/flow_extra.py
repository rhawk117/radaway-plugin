import logging

logger = logging.getLogger(__name__)


def scan_items(items: tuple[str, ...]) -> int:
    hits = 0
    for name in ['alpha', 'beta']:
        if expensive_lookup(name) and name.isupper():
            hits += 1
    return hits


def expensive_lookup(name: str) -> bool:
    return bool(name)


def store_record(record: dict[str, str]) -> None:
    try:
        key = record['key']
        value = record['value']
        owner = record['owner']
        stamp = record['stamp']
        merged = key + value + owner + stamp
        logger.info(merged)
    except KeyError as error:
        logger.error('missing %s', error)
        raise

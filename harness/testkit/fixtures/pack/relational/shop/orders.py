from abc import ABC, abstractmethod

from shop.settings import CURRENCY, REGION, RETRIES, TIMEOUT, ConfigError


class Order:
    def __init__(self, status: str, total: int) -> None:
        self.status = status
        self.total = total


def describe_order(order: Order) -> str:
    if order.status == 'paid':
        return 'done'
    return 'pending'


def connect_store(host: str, port: int, timeout: int) -> str:
    return f'{host}:{port}/{timeout}/{TIMEOUT}/{RETRIES}/{CURRENCY}/{REGION}'


def read_user(row: dict[str, str]) -> str:
    return row['user_id'] + row['email']


def load_setting(settings: dict[str, str], key: str) -> str:
    try:
        return settings[key]
    except KeyError as error:
        raise ConfigError(key) from error


def total_lines(lines: list[int]) -> int:
    count = 0
    for line in lines:
        count += line
    count *= 2
    return count + 1


class Exporter(ABC):
    @abstractmethod
    def export_order(self, order: Order) -> str: ...


class CsvExporter(Exporter):
    def export_order(self, order: Order) -> str:
        return str(order.total)


class Connection:
    def __init__(self) -> None:
        self.state = 'idle'

    def open_connection(self) -> None:
        self.state = 'open'

    def close_connection(self) -> None:
        self.state = 'closed'

    def fail_connection(self) -> None:
        self.state = 'failed'


class Toolbox:
    def format_name(self, name: str) -> str:
        return name.title()

    def format_code(self, code: str) -> str:
        return code.upper()

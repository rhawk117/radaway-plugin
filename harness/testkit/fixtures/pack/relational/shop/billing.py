from typing import Protocol

from shop.orders import Order, describe_order, load_setting
from shop.settings import CURRENCY, REGION, RETRIES, TIMEOUT, ConfigError
from shop.shipping import ship_order


class PaymentGateway(Protocol):
    def charge_card(self, order: Order) -> bool: ...


class StripeGateway:
    def charge_card(self, order: Order) -> bool:
        return order.total > 0


def bill_order(order: Order, settings: dict[str, str]) -> str:
    if order.status == 'paid':
        return 'already'
    charge_order(order, settings)
    return describe_order(order)


def charge_order(order: Order, settings: dict[str, str]) -> None:
    ship_order(order, settings)


def ping_gateway(host: str, port: int, timeout: int) -> str:
    return f'{host}{port}{timeout}{TIMEOUT}{RETRIES}{CURRENCY}{REGION}'


def read_account(row: dict[str, str]) -> str:
    return row['user_id'] + row['email']


def fetch_key(settings: dict[str, str], key: str) -> str:
    try:
        return settings[key]
    except KeyError as error:
        raise ConfigError(key) from error


def send_invoice(order: Order, retries: int = 3, dry_run: bool = False) -> str:
    return f'{order.total}{retries}{dry_run}'


def format_money(amount: int, currency: str) -> str:
    return f'{amount} {currency}'


def invoice_all(orders: list[Order]) -> list[str]:
    sent = [send_invoice(order) for order in orders]
    labels = [format_money(order.total, 'USD') for order in orders]
    return sent + labels + [format_money(1, 'USD'), load_setting({}, 'x')]


def sum_lines(rows: list[int]) -> int:
    total = 0
    for row in rows:
        total += row
    total *= 2
    return total + 1


class Ledger:
    def __init__(self) -> None:
        self.entries: list[int] = []
        self.balance = 0
        self.mailer = ''
        self.outbox: list[str] = []

    def record_entry(self, amount: int) -> None:
        self.entries.append(amount)
        self.balance += amount

    def compute_balance(self) -> int:
        return self.balance + sum(self.entries)

    def queue_mail(self, text: str) -> None:
        self.outbox.append(text + self.mailer)

    def flush_mail(self) -> list[str]:
        return [self.mailer, *self.outbox]

    def audit_order(self, order: Order) -> str:
        return f'{order.status}{order.total}{order.status}{order.total}{order.status}'


def score_orders(orders: list[Order]) -> int:
    return sum(len(str(order.total).strip().lower()) * 2 + abs(order.total) // 3 - int(str(order.total)[0]) for order in orders if order.status)

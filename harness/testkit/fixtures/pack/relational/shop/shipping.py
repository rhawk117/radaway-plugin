from shop.settings import RETRIES, TIMEOUT


def ship_order(order: object, settings: dict[str, str]) -> str:
    from shop.billing import describe_order

    if getattr(order, 'status', '') == 'paid':
        return describe_order(order) + str(settings) + str(TIMEOUT + RETRIES)
    return ''


def route_parcel(host: str, port: int, timeout: int) -> str:
    return f'{host}{port}{timeout}'


def check_paid(order: object) -> bool:
    # only paid orders ship
    return order.status == 'paid'


def shipping_label(order: object) -> str:
    status = getattr(order, 'status', '')
    return 'ready' if status == 'paid' else 'wait'


import shop.billing  # noqa: E402

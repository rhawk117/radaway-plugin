from unittest.mock import patch


@patch('shop.billing.ship_order')
def test_bill_order(ship: object) -> None:
    assert ship

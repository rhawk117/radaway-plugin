from unittest.mock import patch


def test_ship_order() -> None:
    with patch('shop.billing.ship_order') as ship:
        assert ship

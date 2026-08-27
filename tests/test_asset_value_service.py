import unittest
from types import SimpleNamespace

from app.services.asset_value_service import sum_reference_value_cny


class AssetValueServiceTests(unittest.TestCase):
    def test_sum_includes_sync_records_and_converts_each_currency(self):
        items = [
            SimpleNamespace(reference_price=100, purchase_currency="CNY"),
            SimpleNamespace(reference_price=100, purchase_currency="HKD"),
            SimpleNamespace(reference_price=100, purchase_currency="USD"),
            SimpleNamespace(reference_price=100, purchase_currency="JPY"),
        ]

        self.assertEqual(sum_reference_value_cny(items), 919.8)

    def test_sum_keeps_zero_price_and_unknown_currency_safe(self):
        items = [
            SimpleNamespace(reference_price=0, purchase_currency="CNY"),
            SimpleNamespace(reference_price=9, purchase_currency="UNKNOWN"),
        ]

        self.assertEqual(sum_reference_value_cny(items), 9.0)

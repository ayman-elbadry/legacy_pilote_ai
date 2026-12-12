import unittest
from products import inventory_total, contains


class ProductTests(unittest.TestCase):
    def test_total(self):
        self.assertEqual(inventory_total({'pen': (2, 3), 'book': (5, 2)}), 16)

    def test_contains(self):
        self.assertTrue(contains({'pen': 2}, 'pen'))

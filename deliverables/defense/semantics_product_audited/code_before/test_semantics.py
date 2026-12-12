import unittest
from semantics import split_bill, label


class SemanticTests(unittest.TestCase):
    def test_integer_division(self):
        self.assertEqual(split_bill(5, 2), 2)

    def test_negative_division(self):
        self.assertEqual(split_bill(-5, 2), -3)

    def test_label(self):
        self.assertEqual(label(42), '42')

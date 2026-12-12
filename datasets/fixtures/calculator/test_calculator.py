import unittest
from calculator import add, squares


class CalculatorTests(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)

    def test_squares(self):
        self.assertEqual(squares(4), [0, 1, 4, 9])

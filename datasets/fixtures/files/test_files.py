import unittest
from files import normalized_lines, count_lines


class FileTests(unittest.TestCase):
    def test_list_contract(self):
        self.assertEqual(normalized_lines(' a\n\n b '), ['a', 'b'])

    def test_count(self):
        self.assertEqual(count_lines('a\n\nb'), 2)

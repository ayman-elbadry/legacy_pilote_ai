import unittest
from legacy_imports import parse_config, queue_value


class ImportTests(unittest.TestCase):
    def test_config(self):
        self.assertEqual(parse_config('[app]\nname = legacy\n'), 'legacy')

    def test_queue(self):
        self.assertEqual(queue_value('value'), 'value')

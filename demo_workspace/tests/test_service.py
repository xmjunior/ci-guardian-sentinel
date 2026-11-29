import unittest
from pkg.service import total

class TestService(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(total([1,2,3]), 6)
    def test_empty(self):
        self.assertEqual(total([]), 0)

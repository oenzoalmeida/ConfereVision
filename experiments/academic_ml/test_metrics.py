import unittest
from metrics import scores

class MetricsTests(unittest.TestCase):
    def test_perfect(self):
        self.assertEqual(scores(5, 0, 0), dict(precision=1, recall=1, f1=1))
    def test_mixed(self):
        self.assertEqual(scores(2, 1, 2), dict(precision=2/3, recall=0.5, f1=4/7))
    def test_empty(self):
        self.assertEqual(scores(0, 0, 0), dict(precision=None, recall=None, f1=None))
    def test_missed(self):
        self.assertEqual(scores(0, 0, 3), dict(precision=None, recall=0, f1=0))
    def test_invalid(self):
        for n in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                scores(n, 0, 0)

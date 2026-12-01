import unittest
from split import split

class SplitTests(unittest.TestCase):
    def setUp(self):
        self.entries = [{'file': f'{i}-{j}.jpg', 'group': str(i)} for i in range(20) for j in range(3)]
    def test_no_leakage(self):
        result = split(self.entries)
        groups = [{e['group'] for e in p} for p in result.values()]
        self.assertEqual(sum(map(len, groups)), len(set.union(*groups)))
        self.assertEqual(sum(map(len, result.values())), len(self.entries))
    def test_reproducible(self):
        self.assertEqual(split(self.entries), split(list(reversed(self.entries))))
    def test_small(self):
        with self.assertRaises(ValueError): split(self.entries[:3])
    def test_duplicate(self):
        with self.assertRaises(ValueError): split(self.entries + self.entries[:1])
    def test_nonempty(self):
        self.assertTrue(all(split(self.entries).values()))

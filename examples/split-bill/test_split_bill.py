import unittest

from split_bill import split


class SplitTests(unittest.TestCase):
    def test_remainder_in_join_order(self):
        self.assertEqual(split(1000, 3), [334, 333, 333])
        self.assertEqual(split(2, 4), [1, 1, 0, 0])

    def test_preserves_total(self):
        for cents in range(100):
            for people in range(1, 11):
                shares = split(cents, people)
                self.assertEqual(len(shares), people)
                self.assertEqual(sum(shares), cents)
                self.assertLessEqual(max(shares) - min(shares), 1)

    def test_invalid_input(self):
        for args in ((-1, 2), (10, 0), (10, -1)):
            with self.assertRaises(ValueError):
                split(*args)

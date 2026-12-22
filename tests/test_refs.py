"""Tests for refs.py: institution aliases against the real ROR dump."""
import unittest

import refs


@unittest.skipUnless(refs.ROR_PATH.exists(), "needs ref/ror.zip (python stats.py downloads it)")
class Aliases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ror = refs.Ror()

    def test_every_alias_reaches_ror(self):
        for alias in refs.ALIASES:
            with self.subTest(alias):
                self.assertIsNotNone(self.ror.match(alias)[2])

    def test_alias_targets(self):
        for written, name in [("MIT", "Massachusetts Institute of Technology"),
                              ("Google Brain", "Google"),
                              ("Huawei Noah's Ark Lab", "Huawei Technologies"),
                              ("CSAIL, MIT", "Massachusetts Institute of Technology")]:
            with self.subTest(written):
                self.assertEqual(self.ror.match(written)[0], name)


if __name__ == "__main__":
    unittest.main()

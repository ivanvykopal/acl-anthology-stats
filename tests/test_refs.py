"""Tests for refs.py: institution aliases against the real ROR dump."""
import unittest

import refs


class Pick(unittest.TestCase):
    def test_choice_does_not_depend_on_set_order(self):
        ror = refs.Ror.__new__(refs.Ror)  # no dump needed
        # id -> (name, country, has parent, children, sector); same country, none a subsidiary
        ror.orgs = {"b": ("Lab B", "JP", False, 0, "company"),
                    "a": ("Lab A", "JP", False, 0, "company"),
                    "c": ("Group HQ", "JP", False, 3, "company")}
        self.assertEqual({ror._pick(ids)[0] for ids in (["a", "b"], ["b", "a"])}, {"Lab A"})
        self.assertEqual({ror._pick(ids)[0] for ids in (["a", "b", "c"], ["c", "b", "a"])},
                         {"Group HQ"})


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

    def test_alias_never_beats_a_ror_name(self):
        self.assertEqual(self.ror.match("Meta AI and Carnegie Mellon University")[0],
                         "Carnegie Mellon University")

    def test_campus_after_a_comma(self):
        for written, name in [
                ("Department of Computer Science, University of Maryland, Baltimore County",
                 "University of Maryland, Baltimore County"),
                ("CrowdStrike and University of Maryland, Baltimore County",
                 "University of Maryland, Baltimore County"),
                ("Department of Computer Science, University of Maryland, College Park",
                 "University of Maryland, College Park")]:
            with self.subTest(written):
                self.assertEqual(self.ror.match(written)[0], name)


if __name__ == "__main__":
    unittest.main()

"""Tests for the family-aware parts of stats.py."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stats


class Shards(unittest.TestCase):
    def test_ml_people_use_own_shards(self):
        self.assertEqual(stats._shard("yang-liu~iclr-1"), "ml-y")
        self.assertEqual(stats._shard("yang-liu"), "y")
        self.assertEqual(stats._shard("~yang-liu"), "_")


class AwardCategories(unittest.TestCase):
    def test_award_categories(self):
        for name, cat in [
                ("Best Paper", "best"),
                ("Best Paper (DB track)", "best"),
                ("Datasets and Benchmarks Best Paper", "best"),
                ("Outstanding Paper", "outstanding"),
                ("Outstanding Position Paper Award", "outstanding"),
                ("Best Paper Runner-up", "honorable"),
                ("Outstanding Paper Runner Up", "honorable"),
                ("Outstanding Position Paper Honorable Mention", "honorable"),
                ("Honorable Mention", "honorable"),
                # Anthology names keep their categories.
                ("Best Resource Paper", "resource"),
                ("Best Student Paper", "student"),
                ("Best Paper Award for Insight", "other")]:
            with self.subTest(name):
                self.assertEqual(stats.award_category(name), cat)


class Aggregate(unittest.TestCase):
    def test_ml_records(self):
        records = [
            {"title": "A", "abstract": "Text.", "url": "u", "track": "poster", "award": [],
             "authors": [("Ada", None, "ada~iclr-1"), ("Yang Liu", None, "yang-liu~iclr2020-3-0")]},
            {"title": "B", "abstract": "", "url": "u", "track": "oral", "award": [],
             "authors": [("Ada L.", None, "ada~iclr-1")]}]
        people = {"ada~iclr-1": ("Ada", False), "yang-liu~iclr2020-3-0": ("Yang Liu", True)}
        with mock.patch.object(stats, "_REFS", (None, None)):  # no affiliations to match here
            d = stats.aggregate("2025.iclr", "ICLR", 2025, "main", "T", records, family="ml",
                                resolve=lambda name, key: (key, *people[key]))
        self.assertEqual(d["family"], "ml")
        self.assertEqual([(a["key"], a["name"], a["ambiguous"], a["papers"]) for a in d["authors"]],
                         [("ada~iclr-1", "Ada", False, [0, 1]),
                          ("yang-liu~iclr2020-3-0", "Yang Liu", True, [0])])
        self.assertEqual(d["stats"]["abstract_coverage"], 0.5)
        self.assertIsNone(d["stats"]["anthology_id_coverage"])
        self.assertEqual(stats._index_entry(d)["family"], "ml")
        self.assertEqual(stats._index_entry(d)["abstract_coverage"], 0.5)


class Cross(unittest.TestCase):
    def test_newcomers_are_per_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            entries = []
            for eid, conf, year, family, keys in [
                    ("2024.acl", "ACL", 2024, "acl", ["a"]),
                    ("2025.acl", "ACL", 2025, "acl", ["a", "b"]),
                    ("2023.iclr", "ICLR", 2023, "ml", ["x~iclr-1"]),
                    ("2024.iclr", "ICLR", 2024, "ml", ["x~iclr-1", "y~iclr-2"])]:
                entries.append({"id": eid, "event": eid, "conference": conf, "year": year,
                                "scope": "main", "family": family, "papers": len(keys)})
                (out / f"{eid}.json").write_text(json.dumps({
                    "institutions": [], "papers": [{"authors": [k]} for k in keys],
                    "authors": [{"key": k, "name": k, "ambiguous": False, "affiliations": [],
                                 "papers": [i], "first_author": [i]} for i, k in enumerate(keys)],
                }), encoding="utf-8")
            stats.build_cross(entries, out)
            self.assertEqual({e["id"]: e["newcomer_share"] for e in entries},
                             {"2024.acl": None, "2025.acl": 0.5,
                              "2023.iclr": None, "2024.iclr": 0.5})
            self.assertEqual([p.name for p in sorted((out / "people").glob("*.json"))],
                             ["a.json", "b.json", "ml-x.json", "ml-y.json"])


if __name__ == "__main__":
    unittest.main()

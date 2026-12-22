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


    def test_names_only_edition_has_no_person_statistics(self):
        records = [{"title": t, "abstract": "", "url": "u", "track": "unspecified", "award": [],
                    "authors": [("Yang Liu", None, "yang-liu~icml2005")]} for t in "AB"]
        with mock.patch.object(stats, "_REFS", (None, None)):
            d = stats.aggregate("2005.icml", "ICML", 2005, "main", "T", records, family="ml",
                                resolve=lambda name, key: (key, name, True), identified=False)
        self.assertFalse(d["people"])
        self.assertFalse(stats._index_entry(d)["people"])
        self.assertEqual(d["stats"]["unique_authors"], 1)
        self.assertEqual(d["stats"]["avg_authors_per_paper"], 1.0)
        for k in ("one_paper_author_share", "top1pct_author_slot_share", "largest_component_share",
                  "collab_components", "shared_name_records"):
            self.assertIsNone(d["stats"][k], k)
        self.assertEqual(d["stats"]["papers_per_author_dist"], {})


class Cross(unittest.TestCase):
    def test_names_only_editions_are_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            entries = []
            for eid, year, people, keys in [("2011.neurips", 2011, False, ["x~neurips2011"]),
                                            ("2012.neurips", 2012, False, ["x~neurips2012"]),
                                            ("2013.neurips", 2013, True, ["x~neurips-1"]),
                                            ("2014.neurips", 2014, True, ["x~neurips-1"])]:
                entries.append({"id": eid, "event": eid, "conference": "NeurIPS", "year": year,
                                "scope": "main", "family": "ml", "papers": 1, "people": people})
                (out / f"{eid}.json").write_text(json.dumps({
                    "institutions": [], "papers": [{"authors": keys}],
                    "authors": [{"key": k, "name": k, "ambiguous": False, "affiliations": [],
                                 "papers": [0], "first_author": [0]} for k in keys]}),
                    encoding="utf-8")
            stats.build_cross(entries, out)
            self.assertEqual([(e["newcomer_share"], e["returning_share"]) for e in entries],
                             [(None, None), (None, None), (None, None), (0.0, 1.0)])
            people = json.loads((out / "people" / "ml-x.json").read_text(encoding="utf-8"))
            self.assertEqual(list(people), ["x~neurips-1"])

    def test_first_tracked_ml_edition_has_no_newcomer_share(self):
        # Its own earlier authors are unknown, so nearly everyone would look new.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            entries = []
            for eid, conf, year, family in [("2019.neurips", "NeurIPS", 2019, "ml"),
                                            ("2020.iclr", "ICLR", 2020, "ml"),
                                            ("2021.iclr", "ICLR", 2021, "ml"),
                                            ("2019.acl", "ACL", 2019, "acl"),
                                            ("2020.aacl", "AACL", 2020, "acl")]:
                entries.append({"id": eid, "event": eid, "conference": conf, "year": year,
                                "scope": "main", "family": family, "papers": 1, "people": True})
                key = f"{conf.lower()}~x-1" if family == "ml" else conf.lower()
                (out / f"{eid}.json").write_text(json.dumps({
                    "institutions": [], "papers": [{"authors": [key]}],
                    "authors": [{"key": key, "name": key, "ambiguous": False, "affiliations": [],
                                 "papers": [0], "first_author": [0]}]}), encoding="utf-8")
            stats.build_cross(entries, out)
            self.assertEqual({e["id"]: (e["newcomer_share"], e["newcomer_first_author_share"])
                              for e in entries},
                             {"2019.neurips": (None, None), "2020.iclr": (None, None),
                              "2021.iclr": (0.0, 0.0), "2019.acl": (None, None),
                              "2020.aacl": (1.0, 1.0)})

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
                                "scope": "main", "family": family, "papers": len(keys),
                                "people": True})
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

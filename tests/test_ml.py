"""Tests for ml.py: paper selection, awards, person linking and edition loading."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import ml
from refs import Ror


def rec(rid, name, **kw):
    """A record of the virtual-site export."""
    return {"id": rid, "name": name, "abstract": "", "eventtype": "Poster", "event_type": None,
            "decision": None, "sourceurl": None, "paper_url": None, "related_events_ids": [],
            "virtualsite_url": f"/virtual/2025/poster/{rid}",
            "authors": [{"id": 1, "fullname": "Ada Lovelace", "institution": "MIT"}], **kw}


def source(conf, track):
    return f"https://openreview.net/group?id={conf}/{track}"


def tracks(records, conf="iclr", year=2025):
    return [p["track"] for p in ml.select_papers(records, conf, year)[0]]


class SelectPapers(unittest.TestCase):
    def test_oral_marks_poster(self):
        papers, excluded = ml.select_papers(
            [rec(1, "Old Title", decision="Accept"),
             rec(2, "New Title", eventtype="Oral", related_events_ids=[1])], "iclr", 2025)
        self.assertEqual([(p["title"], p["track"], p["aliases"]) for p in papers],
                         [("Old Title", "oral", {"old title", "new title"})])
        self.assertEqual(excluded, 0)

    def test_session_header_is_not_a_paper(self):
        self.assertEqual(ml.select_papers([rec(1, "Oral Presentations", eventtype="Oral")],
                                          "icml", 2022), ([], 0))

    def test_merges_repeated_titles(self):
        self.assertEqual(tracks([rec(1, "A  Title", decision="Accept"),
                                 rec(2, "a title", decision="Accept", eventtype="Spotlight")],
                                "neurips"), ["spotlight"])

    def test_icml_2022_short_talks_are_posters(self):
        d = "Accept for Short Presentation"
        self.assertEqual(tracks([rec(1, "A Title", decision=d),
                                 rec(2, "A Title", decision=d, eventtype="Spotlight")],
                                "icml"), ["poster"])

    def test_venue_tracks(self):
        srcs = [source("NeurIPS.cc/2024", "Datasets_and_Benchmarks_Track"),
                source("NeurIPS.cc/2023", "Track/Datasets_and_Benchmarks"),
                source("NeurIPS.cc/2026", "Evaluations_and_Datasets_Track"),
                source("ICML.cc/2025", "Position_Paper_Track")]
        self.assertEqual(tracks([rec(i, f"Paper {i}", sourceurl=s, decision="Accept (oral)")
                                 for i, s in enumerate(srcs)]),
                         ["datasets-benchmarks"] * 3 + ["position"])

    def test_excluded_sources(self):
        srcs = ["TMLR-2024", source("ICLR.cc/2025", "BlogPosts"),
                "https://api.github.com/repos/JmlrOrg/v25", "2022_rescience_journal_track",
                "neurips2026-bridging-the-future"]
        records = [rec(i, f"Paper {i}", sourceurl=s) for i, s in enumerate(srcs)]
        self.assertEqual(ml.select_papers([*records, rec(9, "Lightning Talks 4B-1")],
                                          "neurips", 2022), ([], 6))

    def test_iclr_2023_labels(self):
        self.assertEqual(tracks([rec(1, "A", decision="Accept: notable-top-5%"),
                                 rec(2, "B", decision="Accept: notable-top-25%"),
                                 rec(3, "C", decision="Accept: poster")], "iclr"),
                         ["oral", "spotlight", "poster"])

    def test_unspecified_without_markers(self):
        self.assertEqual(tracks([rec(1, "A")], "icml"), ["unspecified"])

    def test_url_falls_back_to_virtual_site(self):
        for bad in (None, "https://openreview.net/forum?id=2025-Oral--3792-1b8c5011"):
            with self.subTest(bad):
                papers, _ = ml.select_papers([rec(1, "A", paper_url=bad)], "iclr", 2025)
                self.assertEqual(papers[0]["url"], "https://iclr.cc/virtual/2025/poster/1")
        papers, _ = ml.select_papers(
            [rec(1, "A", paper_url="https://openreview.net/forum?id=x")], "iclr", 2025)
        self.assertEqual(papers[0]["url"], "https://openreview.net/forum?id=x")

    def test_link_when_the_export_has_no_link_fields(self):
        r = rec(7, "A")
        del r["virtualsite_url"], r["paper_url"]  # ICLR 2020-2022, ICML 2020, NeurIPS 2021
        papers, _ = ml.select_papers([r], "iclr", 2020)
        self.assertEqual(papers[0]["url"], "https://iclr.cc/virtual/2020/poster/7")

    def test_link_from_any_record_of_the_paper(self):
        papers, _ = ml.select_papers(
            [rec(1, "A", eventtype="Spotlight"),
             rec(2, "A", paper_url="https://openreview.net/forum?id=x")], "neurips", 2022)
        self.assertEqual(papers[0]["url"], "https://openreview.net/forum?id=x")

    def test_link_from_proceedings_field(self):
        papers, _ = ml.select_papers(
            [rec(1, "A", paper_pdf_url="http://proceedings.neurips.cc//paper_files/a.html")],
            "neurips", 2020)
        self.assertEqual(papers[0]["url"], "https://proceedings.neurips.cc/paper_files/a.html")

    def test_unescapes_html(self):
        papers, _ = ml.select_papers([rec(1, "A &amp; B", authors=[
            {"id": 1, "fullname": "Ada", "institution": "Xi&#x27;an Jiaotong University"}])],
            "iclr", 2025)
        self.assertEqual(papers[0]["title"], "A & B")
        self.assertEqual(papers[0]["authors"], [("Ada", "Xi'an Jiaotong University", 1)])


class Awards(unittest.TestCase):
    PAGE = """<table>
      <tr><td><div>Best Paper</div></td><td><div>
        <a class="small-title text-underline-hover" href="/virtual/2024/oral/1">One &amp; Only</a>
        <a href="/other">x</a></div></td></tr>
      <tr><td><div>Outstanding Paper Award</div></td><td><div>
        <a href="/virtual/2026/poster/2" style="font-weight: 600">Two</a></div></td></tr>
      <tr><td><div>Outstanding Paper Award</div></td><td><div>
        <a href="/virtual/2026/oral/3" style="font-weight: 600">Two</a></div></td></tr>
    </table>"""

    def test_parse_awards_both_layouts(self):
        self.assertEqual(ml.parse_awards(self.PAGE),
                         [("Best Paper", "One & Only"), ("Outstanding Paper Award", "Two")])

    def test_award_matches_oral_title(self):
        papers = [{"aliases": {"old title", "new title"}, "award": []}]
        unmatched = ml.attach_awards(papers, [
            ("Outstanding Paper", "New Title"), ("Test of Time Award", "Old Thing"),
            ("Best Paper", "Nope")])
        self.assertEqual(papers[0]["award"], ["Outstanding Paper"])
        self.assertEqual(unmatched, [("Best Paper", "Nope")])


def M(site, year, record, name, inst, pid):
    return ml.Mention(site, year, record, 0, name, inst, pid)


class LinkPeople(unittest.TestCase):
    def keys(self, *mentions):
        return [k for k, _, _ in ml.link_people(list(mentions))]

    def test_same_id_across_years(self):
        self.assertEqual(self.keys(M("iclr", 2024, 1, "Ada Lovelace", "A", 7),
                                   M("iclr", 2025, 2, "Ada Lovelace", "B", 7)),
                         ["ada-lovelace~iclr-7"] * 2)

    def test_name_alone_never_links(self):
        self.assertEqual(self.keys(M("iclr", 2024, 1, "Yang Liu", "A", 1),
                                   M("icml", 2024, 1, "Yang Liu", "B", 2)),
                         ["yang-liu~iclr-1", "yang-liu~icml-2"])

    def test_name_and_institution_link_across_sites(self):
        self.assertEqual(self.keys(M("icml", 2024, 1, "Yang Liu", "A", 2),
                                   M("iclr", 2024, 1, "Yang Liu", "A", 1)),
                         ["yang-liu~iclr-1"] * 2)

    def test_link_through_shared_id(self):
        self.assertEqual(self.keys(M("neurips", 2021, 1, "Yang Liu", "B", None),
                                   M("iclr", 2023, 1, "Yang Liu", "A", 1),
                                   M("iclr", 2024, 1, "Yang Liu", "B", 1)),
                         ["yang-liu~iclr-1"] * 3)

    def test_two_ids_on_one_site_stay_apart(self):
        out = ml.link_people([M("iclr", 2024, 1, "Yang Liu", "A", 1),
                              M("iclr", 2024, 2, "Yang Liu", "A", 2),
                              M("iclr", 2020, 3, "Yang Liu", "A", None),
                              M("icml", 2020, 4, "Yang Liu", "A", None)])
        self.assertEqual([(k, amb) for k, _, amb in out],
                         [("yang-liu~iclr-1", False), ("yang-liu~iclr-2", False),
                          ("yang-liu~iclr2020-3-0", True), ("yang-liu~iclr2020-3-0", True)])

    def test_conflicting_chain_is_cut(self):
        a, _, _, b = self.keys(M("iclr", 2024, 1, "Yang Liu", "A", 1),
                               M("icml", 2024, 1, "Yang Liu", "A", 9),
                               M("icml", 2025, 1, "Yang Liu", "B", 9),
                               M("iclr", 2024, 2, "Yang Liu", "B", 2))
        self.assertNotEqual(a, b)

    def test_key_names_the_earliest_mention(self):
        self.assertEqual(self.keys(M("iclr", 2021, 1, "Yang Liu", "A", None),
                                   M("neurips", 2020, 5, "Yang Liu", "A", None)),
                         ["yang-liu~neurips2020-5-0"] * 2)

    def test_order_does_not_matter(self):
        ms = [M("iclr", 2024, 1, "Yang Liu", "A", 1), M("icml", 2024, 1, "Yang Liu", "A", 9),
              M("icml", 2025, 1, "Yang Liu", "B", 9), M("iclr", 2024, 2, "Yang Liu", "B", 2),
              M("neurips", 2020, 5, "Yang Liu", "B", None)]
        self.assertEqual(ml.link_people(ms), ml.link_people(ms[::-1])[::-1])

    def test_no_institution_no_link(self):
        self.assertEqual(self.keys(M("iclr", 2020, 1, "Yang Liu", None, None),
                                   M("iclr", 2020, 2, "Yang Liu", None, None)),
                         ["yang-liu~iclr2020-1-0", "yang-liu~iclr2020-2-0"])

    def test_non_latin_name(self):
        self.assertEqual(self.keys(M("iclr", 2024, 1, "李明", "A", 1),
                                   M("icml", 2024, 1, "李明", "A", 2)), ["x~iclr-1", "x~icml-2"])

    def test_display_name_is_most_recent(self):
        out = ml.link_people([M("iclr", 2025, 1, "Zico Kolter", "A", 1),
                              M("iclr", 2023, 1, "J Kolter", "A", 1)])
        self.assertEqual(out, [("zico-kolter~iclr-1", "Zico Kolter", False)] * 2)


class StubRor(Ror):
    """Knows one institution; others are kept as written, like Ror.match does."""
    def __init__(self):
        pass
    def match(self, aff):
        if aff == "None":
            return None
        return ("MIT", "US", "education") if aff == "MIT" else (aff, None, None)


class Loading(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, value in [("VIRTUAL_DIR", self.dir),
                            ("EDITIONS", {"2026.icml": ("icml", 2026)})]:
            p = mock.patch.object(ml, name, value)
            p.start()
            self.addCleanup(p.stop)

    def write(self, records, awards="", bib=""):
        (self.dir / "icml-2026.json").write_text(json.dumps({"results": records}), encoding="utf-8")
        (self.dir / "icml-2026-awards.html").write_text(awards, encoding="utf-8")
        (self.dir / "icml-2026.bib").write_text(bib, encoding="utf-8")

    def test_bad_download_keeps_cache(self):
        self.write([rec(1, "A")], awards="old")
        with (mock.patch.object(ml, "_get", return_value=b"<!doctype html>"),
              self.assertRaisesRegex(RuntimeError, r"icml\.cc/virtual/2026/awards_detail")):
            ml.ensure_exports(refresh=True)
        self.assertEqual((self.dir / "icml-2026-awards.html").read_text(encoding="utf-8"), "old")

    def test_never_downloads_what_robots_txt_disallows(self):
        self.write([rec(1, "A")])
        urls = []
        def get(url):
            urls.append(url)
            return b"Successful Page Load @InProceedings"
        with mock.patch.object(ml, "_get", get):
            ml.ensure_exports(refresh=True)
            self.assertTrue(urls)
            self.assertEqual([u for u in urls if "/static/" in u], [])
            (self.dir / "icml-2026.json").unlink()
            with self.assertRaisesRegex(RuntimeError, "icml-2026.json.*robots.txt"):
                ml.ensure_exports()

    OLD = ({"id": 0, "title": "P", "aliases": {"p"}, "abstract": "", "url": "u", "track": "poster",
            "award": [], "authors": [("Yang Liu", "MIT", None), ("Ada Lovelace", "MIT", None)]},
           {"id": 1, "title": "Q", "aliases": {"q"}, "abstract": "", "url": "u", "track": "poster",
            "award": [], "authors": [("Yang Liu", "MIT", None)]})

    def test_older_edition_with_institutions_is_linked(self):
        self.write([rec(1, "A", authors=[{"id": 5, "fullname": "Yang Liu", "institution": "MIT"}])])
        editions, _ = ml.load_editions(StubRor(), {"2013.neurips": ("neurips", 2013, self.OLD)})
        self.assertTrue(editions["2013.neurips"].identified)
        self.assertEqual([[a[2] for a in r["authors"]] for r in editions["2013.neurips"].records],
                         [["yang-liu~icml-5", "ada-lovelace~neurips2013-0-1"], ["yang-liu~icml-5"]])

    def test_older_edition_without_institutions_has_names_only(self):
        self.write([rec(1, "A", authors=[{"id": 5, "fullname": "Yang Liu", "institution": "MIT"}])])
        old = [{**p, "authors": [(n, None, None) for n, _, _ in p["authors"]]} for p in self.OLD]
        editions, people = ml.load_editions(StubRor(), {"2005.icml": ("icml", 2005, old)})
        self.assertFalse(editions["2005.icml"].identified)
        self.assertTrue(editions["2026.icml"].identified)
        self.assertEqual([[a[2] for a in r["authors"]] for r in editions["2005.icml"].records],
                         [["yang-liu~icml2005", "ada-lovelace~icml2005"], ["yang-liu~icml2005"]])
        self.assertEqual(people["yang-liu~icml2005"], ("Yang Liu", True))

    def test_blank_author_dropped(self):
        self.write([rec(1, "A", authors=[
            {"id": 5, "fullname": " ", "institution": "MIT"},
            {"id": 6, "fullname": "Ada Lovelace", "institution": "MIT"}])])
        editions, people = ml.load_editions(StubRor())
        records, excluded, _ = editions["2026.icml"]
        self.assertEqual(records[0]["authors"],
                         [("Ada Lovelace", "MIT", "ada-lovelace~icml-6")])
        self.assertEqual(people, {"ada-lovelace~icml-6": ("Ada Lovelace", False)})
        self.assertEqual(excluded, 0)

    def test_missing_abstracts_filled(self):
        self.write([rec(1, "TUR-DPO: Better Tuning"), rec(2, "Other")], bib="""
@InProceedings{a26,
  title = \t {{TUR}-{DPO}: Better Tuning},
  author = {Abas, Abdulhady},
  abstract = \t {We {tune}
 things.}
}
@InProceedings{b26,
  title = \t {Unrelated},
  abstract = \t {No.}
}
""")
        records = ml.load_editions(StubRor())[0]["2026.icml"][0]
        self.assertEqual([r["abstract"] for r in records], ["We tune things.", ""])

    def test_awards_attached(self):
        self.write([rec(1, "Two")], awards=Awards.PAGE)
        records = ml.load_editions(StubRor())[0]["2026.icml"][0]
        self.assertEqual(records[0]["award"], ["Outstanding Paper Award"])

    def test_iclr_2020_links_to_openreview(self):
        # Its virtual-site pages are gone; the conference's own paper list has the OpenReview ids.
        (self.dir / "iclr-2020.json").write_text(json.dumps(
            {"results": [rec(1, "Known &amp; Listed"), rec(2, "Renamed")]}), encoding="utf-8")
        (self.dir / "iclr-2020-awards.html").write_text("", encoding="utf-8")
        (self.dir / "iclr-2020-forums.json").write_text(json.dumps(
            [{"forum": "abc", "content": {"title": "Known & Listed"}}]), encoding="utf-8")
        with mock.patch.object(ml, "EDITIONS", {"2020.iclr": ("iclr", 2020)}):
            records = ml.load_editions(StubRor())[0]["2020.iclr"][0]
        self.assertEqual([r["url"] for r in records],
                         ["https://openreview.net/forum?id=abc",
                          "https://iclr.cc/virtual/2020/papers.html"])

    def test_non_affiliation_never_links(self):
        self.write([rec(i, f"P{i}", authors=[
            {"id": None, "fullname": "Yang Liu", "institution": "None"}]) for i in (1, 2)])
        self.assertEqual(len(ml.load_editions(StubRor())[1]), 2)


if __name__ == "__main__":
    unittest.main()

"""Tests for ml.py: paper selection, awards, person linking and edition loading."""
import unittest

import ml


def rec(rid, name, **kw):
    """A record of the virtual-site export."""
    return {"id": rid, "name": name, "abstract": "", "eventtype": "Poster", "event_type": None,
            "decision": None, "sourceurl": None, "paper_url": None, "related_events_ids": [],
            "virtualsite_url": f"/virtual/2025/poster/{rid}",
            "authors": [{"id": 1, "fullname": "Ada Lovelace", "institution": "MIT"}], **kw}


def source(conf, track):
    return f"https://openreview.net/group?id={conf}/{track}"


def tracks(records, conf="iclr"):
    return [p["track"] for p in ml.select_papers(records, conf)[0]]


class SelectPapers(unittest.TestCase):
    def test_oral_marks_poster(self):
        papers, excluded = ml.select_papers(
            [rec(1, "Old Title", decision="Accept"),
             rec(2, "New Title", eventtype="Oral", related_events_ids=[1])], "iclr")
        self.assertEqual([(p["title"], p["track"], p["aliases"]) for p in papers],
                         [("Old Title", "oral", {"old title", "new title"})])
        self.assertEqual(excluded, 0)

    def test_session_header_is_not_a_paper(self):
        self.assertEqual(ml.select_papers([rec(1, "Oral Presentations", eventtype="Oral")],
                                          "icml"), ([], 0))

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
                                          "neurips"), ([], 6))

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
                papers, _ = ml.select_papers([rec(1, "A", paper_url=bad)], "iclr")
                self.assertEqual(papers[0]["url"], "https://iclr.cc/virtual/2025/poster/1")
        papers, _ = ml.select_papers(
            [rec(1, "A", paper_url="https://openreview.net/forum?id=x")], "iclr")
        self.assertEqual(papers[0]["url"], "https://openreview.net/forum?id=x")

    def test_unescapes_html(self):
        papers, _ = ml.select_papers([rec(1, "A &amp; B", authors=[
            {"id": 1, "fullname": "Ada", "institution": "Xi&#x27;an Jiaotong University"}])],
            "iclr")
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


if __name__ == "__main__":
    unittest.main()

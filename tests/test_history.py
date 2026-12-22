"""Tests for history.py: parsing the proceedings sites and resumable downloads."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import history

NIPS_INDEX = """<ul><li class="" data-track="none"><div class="paper-content">
 <a title="paper title" href="/paper_files/paper/2019/hash/00ab-Abstract.html">Plans &amp; Vectors</a>
 <span class="paper-authors">Coline Devin, Daniel Geng</span></div></li>
 <li><div><a title="paper title" href="/paper_files/paper/2019/hash/00cd-Abstract.html">Other</a>
 <span class="paper-authors">Ada Lovelace</span></div></li></ul>"""

NIPS_PAGE = """<h4>Abstract</h4><p class="paper-abstract"><p>We study
 <i>plans</i> &amp; vectors.</p></p><p>Do not remove: This comment is monitored.</p>"""

ANTHOLOGY_INDEX = """<div class=paper-list><div class=paper-entry>
 <a href=/icml/2005/zhu2005icml-d/ class=paper-title>2D Fields</a>
 <span class=paper-authors-inline>Jun Zhu, Zaiqing Nie</span><div class=paper-entry-links>
 <a href=https://x.org/a.pdf class=link-pdf>PDF</a></div></div>
 <div class=paper-entry><a href="/icml/2005/b2005icml-b/" class="paper-title">B &amp; C</a>
 <span class="paper-authors-inline">Ada Lovelace</span></div></div>"""


class Parsers(unittest.TestCase):
    def test_nips_index(self):
        self.assertEqual(history.parse_index(NIPS_INDEX, "https://papers.nips.cc"), [
            {"title": "Plans & Vectors", "authors": [["Coline Devin", None], ["Daniel Geng", None]],
             "url": "https://papers.nips.cc/paper_files/paper/2019/hash/00ab-Abstract.html"},
            {"title": "Other", "authors": [["Ada Lovelace", None]],
             "url": "https://papers.nips.cc/paper_files/paper/2019/hash/00cd-Abstract.html"}])

    def test_anthology_index(self):
        self.assertEqual(history.parse_index(ANTHOLOGY_INDEX, "https://mlanthology.org"), [
            {"title": "2D Fields", "authors": [["Jun Zhu", None], ["Zaiqing Nie", None]],
             "url": "https://mlanthology.org/icml/2005/zhu2005icml-d/"},
            {"title": "B & C", "authors": [["Ada Lovelace", None]],
             "url": "https://mlanthology.org/icml/2005/b2005icml-b/"}])

    def test_abstract_page(self):
        self.assertEqual(history.parse_abstract(NIPS_PAGE), "We study plans & vectors.")
        self.assertEqual(history.parse_abstract("<h2>Abstract</h2><div><p>One.</p></div>"), "One.")
        self.assertEqual(history.parse_abstract("<p>nothing here</p>"), "")

    def test_metadata(self):
        self.assertEqual(history.parse_metadata(json.dumps({
            "abstract": "Text.", "award": ["Best Paper"], "full_text": "long",
            "authors": [{"given_name": "Ada", "family_name": "Lovelace", "institution": "MIT "},
                        {"given_name": "Bo", "family_name": "Li", "institution": None}]})),
            {"abstract": "Text.", "award": ["Best Paper"],
             "authors": [["Ada Lovelace", "MIT"], ["Bo Li", None]]})

    def test_bib(self):
        self.assertEqual(history.parse_bib("""
@InProceedings{pmlr-v97-abels19a,
  title = \t {Dynamic {W}eights},
  author =       {Abels, Axel and Roijers, Diederik and {van der Berg}, Jan},
  url = \t {https://proceedings.mlr.press/v97/abels19a.html},
  abstract = \t {Many tasks.}
}"""), [{"title": "Dynamic Weights", "abstract": "Many tasks.", "award": [],
              "authors": [["Axel Abels", None], ["Diederik Roijers", None],
                          ["Jan van der Berg", None]],
              "url": "https://proceedings.mlr.press/v97/abels19a.html"}])


class Papers(unittest.TestCase):
    RAW = ({"title": "Plans & Vectors", "authors": [["Ada Lovelace", "MIT"]], "abstract": "x" * 80,
            "url": "u", "award": ["Best Paper"]},
           {"title": "Other", "authors": [["Bo Li", None]], "abstract": "", "url": "v", "award": []},
           {"title": "Preface", "authors": [], "abstract": "", "url": "w", "award": []})

    def test_records_have_the_shape_of_select_papers(self):
        papers = history.to_papers(self.RAW, {"oral": {"plans vectors"}, "spotlight": set()})
        self.assertEqual(papers[0], {
            "id": 0, "title": "Plans & Vectors", "aliases": {"plans vectors"}, "abstract": "x" * 80,
            "url": "u", "track": "oral", "award": ["Best Paper"],
            "authors": [("Ada Lovelace", "MIT", None)]})
        self.assertEqual([p["track"] for p in papers], ["oral", "poster"])  # no authors: no paper

    def test_placeholder_abstracts_count_as_missing(self):
        raw = [{**self.RAW[0], "abstract": a} for a in ("Abstract Unavailable", "1 Introduction",
                                                       "We study plans. " * 6)]
        self.assertEqual([bool(p["abstract"]) for p in history.to_papers(raw, {})],
                         [False, False, True])

    def test_type_not_recorded(self):
        self.assertEqual({p["track"] for p in history.to_papers(self.RAW, {})}, {"unspecified"})

    def test_parse_titles(self):
        page = '<div class="maincardBody">Plans &amp;\n Vectors</div><div class="maincardBody">B</div>'
        self.assertEqual(history.parse_titles(page), {"plans vectors", "b"})


class Awards(unittest.TestCase):
    def test_every_award_has_a_category_and_edition(self):
        import stats
        for vol, (url, awards) in history.AWARDS.items():
            with self.subTest(vol):
                self.assertIn(vol, history.EDITIONS)
                self.assertTrue(url.startswith("https://"))
                self.assertNotIn("other", {stats.award_category(name) for name, _ in awards})


class Download(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, value in [("HISTORY_DIR", self.dir), ("PAUSE", 0), ("RETRY_AFTER", (0,))]:
            p = mock.patch.object(history, name, value)
            p.start()
            self.addCleanup(p.stop)

    def serve(self, pages, calls):
        def get(url):
            calls.append(url)
            if isinstance(pages.get(url), Exception):
                raise pages[url]
            return pages[url].encode("utf-8")
        return mock.patch.object(history, "_get", get)

    BASE = "https://papers.nips.cc/paper_files/paper/2010"
    INDEX = NIPS_INDEX.replace("/2019/", "/2010/")

    def test_resumes_where_it_stopped(self):
        a, b = f"{self.BASE}/hash/00ab-Abstract.html", f"{self.BASE}/hash/00cd-Abstract.html"
        calls = []
        with self.serve({self.BASE: self.INDEX, a: NIPS_PAGE, b: OSError("timed out")}, calls), \
                self.assertRaisesRegex(RuntimeError, "00cd-Abstract"):
            history.download("neurips", 2010)
        self.assertFalse((self.dir / "neurips-2010.json").exists())
        calls.clear()
        with self.serve({b: NIPS_PAGE}, calls):
            history.download("neurips", 2010)
        self.assertEqual(calls, [b])
        papers = history.load("neurips", 2010)
        self.assertEqual([p["abstract"] for p in papers], ["We study plans & vectors."] * 2)

    def test_keeps_index_authors_when_metadata_has_none(self):
        base = "https://papers.nips.cc/paper_files/paper/2019"
        meta = json.dumps({"abstract": "x", "award": [], "authors": []})
        pages = {base: NIPS_INDEX, f"{base}/file/00ab-Metadata.json": meta,
                 f"{base}/file/00cd-Metadata.json": meta}
        with self.serve(pages, []):
            history.download("neurips", 2019)
        self.assertEqual([p["authors"] for p in history.load("neurips", 2019)],
                         [[["Coline Devin", None], ["Daniel Geng", None]], [["Ada Lovelace", None]]])

    def test_authors_missing_on_the_site_come_from_ml_anthology(self):
        index = self.INDEX.replace("Coline Devin, Daniel Geng", "")
        pages = {self.BASE: index, f"{self.BASE}/hash/00ab-Abstract.html": NIPS_PAGE,
                 f"{self.BASE}/hash/00cd-Abstract.html": NIPS_PAGE,
                 "https://mlanthology.org/neurips/2010/":
                     ANTHOLOGY_INDEX.replace("2D Fields", "Plans &amp; Vectors")}
        with self.serve(pages, []):
            history.download("neurips", 2010)
        self.assertEqual([p["authors"] for p in history.load("neurips", 2010)],
                         [[["Jun Zhu", None], ["Zaiqing Nie", None]], [["Ada Lovelace", None]]])

    def test_save_waits_for_a_locked_file(self):
        # Windows refuses to replace a file another program is reading.
        real, tries = Path.replace, []

        def replace(self, target):
            tries.append(target)
            if len(tries) == 1:
                raise PermissionError("in use")
            return real(self, target)

        with mock.patch.object(Path, "replace", replace):
            history._write(self.dir / "x.json", [{"a": 1}])
        self.assertEqual(json.loads((self.dir / "x.json").read_text(encoding="utf-8")), [{"a": 1}])
        self.assertEqual(len(tries), 2)

    def test_complete_edition_is_not_fetched_again(self):
        (self.dir / "neurips-2010.json").write_text("[]", encoding="utf-8")
        with self.serve({}, calls := []):
            history.download("neurips", 2010)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()

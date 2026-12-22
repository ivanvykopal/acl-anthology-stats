"""ICLR, ICML and NeurIPS editions from the conferences' "virtual site" JSON exports.

virtual/ caches, per edition, the export (<conf>-<year>.json) and the awards page
(<conf>-<year>-awards.html), plus the PMLR bibliography that supplies the abstracts missing
from the ICML 2026 export and ICLR 2020's own paper list, which has the OpenReview ids.
Missing files are downloaded on demand, except the exports: they are under /static, which the
sites' robots.txt closes to automated tools, so the build only uses the copies already there.
Editions before 2020 come from history.py.
"""
from __future__ import annotations

import html
import http.client
import json
import re
import sys
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

from refs import Ror, norm

LABELS = {"iclr": "ICLR", "icml": "ICML", "neurips": "NeurIPS"}
SITES = tuple(LABELS)  # also the order in which a person's key ID is chosen
EDITIONS = {f"{y}.{c}": (c, y) for c in SITES for y in range(2026, 2019, -1)}

VIRTUAL_DIR = Path("virtual")
USER_AGENT = "nlp-ml-conference-stats (+https://github.com/nlp-conf-tools/nlp-ml-conference-stats)"
ALLOWED_HOSTS = {"iclr.cc", "icml.cc", "neurips.cc", "proceedings.mlr.press", "papers.nips.cc",
                 "mlanthology.org"}
BIBS = {"2026.icml": "https://proceedings.mlr.press/v306/assets/bib/bibliography.bib"}

# The ICLR 2020 export has no paper links, and unlike other editions its paper pages are gone.
FORUMS = {"2020.iclr": "https://iclr.cc/virtual_2020/papers.json"}
FORUMS_FALLBACK = "https://iclr.cc/virtual/2020/papers.html"

# Awards of the ICLR editions whose awards page is empty (2020 gave no paper awards).
CURATED_AWARDS = {
    # https://www.qbitai.com/2021/04/22700.html, from the ICLR 2021 announcement
    "2021.iclr": [("Outstanding Paper", t) for t in (
        ("Beyond Fully-Connected Layers with Quaternions: Parameterization of Hypercomplex "
         "Multiplications with $1/n$ Parameters"),
        "Complex Query Answering with Neural Link Predictors",
        "EigenGame: PCA as a Nash Equilibrium",
        "Learning Mesh-Based Simulation with Graph Networks",
        "Neural Synthesis of Binaural Speech From Mono Audio",
        "Optimal Rates for Averaged Stochastic Gradient Descent under Neural Tangent Kernel Regime",
        "Rethinking Architecture Selection in Differentiable NAS",
        "Score-Based Generative Modeling through Stochastic Differential Equations")],
    # https://blog.iclr.cc/2025/04/22/announcing-the-outstanding-paper-awards-at-iclr-2025/
    "2025.iclr": [("Outstanding Paper", t) for t in (
        "Safety Alignment Should be Made More Than Just a Few Tokens Deep",
        "Learning Dynamics of LLM Finetuning",
        "AlphaEdit: Null-Space Constrained Model Editing for Language Models")]
    + [("Honorable Mention", t) for t in (
        "Data Shapley in One Training Run",
        "SAM 2: Segment Anything in Images and Videos",
        "Faster Cascades via Speculative Decoding")],
    # https://blog.iclr.cc/2026/04/23/announcing-the-iclr-2026-outstanding-papers/
    "2026.iclr": [
        ("Outstanding Paper", "Transformers are Inherently Succinct"),
        ("Outstanding Paper", "LLMs Get Lost In Multi-Turn Conversation"),
        ("Honorable Mention", ("The Polar Express: Optimal Matrix Sign Methods and their "
                               "Application to the Muon Algorithm"))],
}


def _get(url: str) -> bytes:
    """HTTPS GET pinned to ALLOWED_HOSTS, following redirects only among them."""
    for _ in range(5):
        u = urlsplit(url)
        if u.scheme != "https" or u.netloc not in ALLOWED_HOSTS:
            raise OSError(f"refusing to fetch {url}")
        conn = http.client.HTTPSConnection(u.netloc, timeout=120)
        try:
            conn.request("GET", u.path + (f"?{u.query}" if u.query else ""),
                         headers={"User-Agent": USER_AGENT})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location", "")
                url = f"https://{u.netloc}{loc}" if loc.startswith("/") else loc
                continue
            if resp.status != 200:
                raise OSError(f"HTTP {resp.status} for {url}")
            return resp.read()
        finally:
            conn.close()
    raise OSError(f"too many redirects for {url}")


def _forums(data: bytes | str) -> dict[str, str]:
    """Normalised title -> OpenReview page, from a conference's papers.json."""
    return {norm(_clean(p["content"]["title"])): f"https://openreview.net/forum?id={p['forum']}"
            for p in json.loads(data)}


def _is_forums(data: bytes) -> bool:
    try:
        return bool(_forums(data))
    except (ValueError, KeyError, TypeError):
        return False


def _sources() -> list[tuple[Path, str, Callable[[bytes], bool]]]:
    """(cache file, URL, content check) of every source except the exports."""
    out: list[tuple[Path, str, Callable[[bytes], bool]]] = []
    for c, y in EDITIONS.values():
        out.append((VIRTUAL_DIR / f"{c}-{y}-awards.html",
                    f"https://{c}.cc/virtual/{y}/awards_detail",
                    lambda data: b"Successful Page Load" in data))
    for vol, url in BIBS.items():
        if vol in EDITIONS:
            c, y = EDITIONS[vol]
            out.append((VIRTUAL_DIR / f"{c}-{y}.bib", url, lambda data: b"@InProceedings" in data))
    for vol, url in FORUMS.items():
        if vol in EDITIONS:
            c, y = EDITIONS[vol]
            out.append((VIRTUAL_DIR / f"{c}-{y}-forums.json", url, _is_forums))
    return out


def ensure_exports(refresh: bool = False) -> list[Path]:
    """Download missing source files, or all of them with `refresh`; returns their paths.

    A file is replaced only by valid, different content, so unchanged data keeps outputs fresh."""
    VIRTUAL_DIR.mkdir(exist_ok=True)
    paths = [VIRTUAL_DIR / f"{c}-{y}.json" for c, y in EDITIONS.values()]
    if missing := [p for p in paths if not p.exists()]:
        c, y = missing[0].stem.split("-")
        raise RuntimeError(
            f"missing {missing[0]}: robots.txt closes this export to automated tools. Ask the "
            f"organisers, then save https://{c}.cc/static/virtual/data/{c}-{y}-orals-posters.json there")
    for path, url, valid in _sources():
        paths.append(path)
        if path.exists() and not refresh:
            continue
        print(f"downloading {url} ...")
        try:
            data = _get(url)
        except (OSError, http.client.HTTPException) as exc:
            raise RuntimeError(f"cannot download {url}: {exc}") from exc
        if not valid(data):
            raise RuntimeError(f"unexpected content at {url}; {path} left as it was")
        if not path.exists() or path.read_bytes() != data:
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
    return paths


def bib_abstracts(bib: str) -> dict[str, str]:
    """Normalised title -> abstract of a PMLR bibliography (the abstract is the last field)."""
    out = {}
    for entry in bib.split("@InProceedings")[1:]:
        title = re.search(r"\btitle\s*=\s*\{(.*?)\},\s*\n", entry, re.DOTALL)
        abstract = re.search(r"\babstract\s*=\s*\{(.*)\}\s*\}\s*$", entry, re.DOTALL)
        if title and abstract:
            out[norm(re.sub(r"[{}]", "", title[1]))] = _clean(re.sub(r"[{}]", "", abstract[1]))
    return out


def institution_key(ror: Ror, aff: str | None) -> str | None:
    """What makes two affiliations the same: the ROR institution, else the text as written."""
    hit = ror.match(aff) if aff else None
    if not hit:
        return None
    name, _, sector = hit
    return name if sector else norm(name) or None


class Edition(NamedTuple):
    records: list[dict]  # as from stats.parse_papers; the author ID is the person key
    excluded: int
    # False when the source lists no institutions: people cannot be told apart, so the author
    # keys only stand for the distinct names of the edition.
    identified: bool


MIN_WITH_INSTITUTION = 0.5  # share of author slots an edition needs to identify people


def load_editions(ror: Ror, older: dict[str, tuple[str, int, list[dict]]] | None = None,
                  ) -> tuple[dict[str, Edition], dict[str, tuple[str, bool]]]:
    """Every edition from the cache plus the `older` ones (history.load_editions), with people
    linked across all of them. Returns the editions by id and person key -> (name, ambiguous)."""
    loaded: dict[str, tuple[str, int, list[dict], int]] = {}
    for vol, (conf, year) in EDITIONS.items():
        stem = VIRTUAL_DIR / f"{conf}-{year}"
        data = json.loads(stem.with_suffix(".json").read_text(encoding="utf-8"))
        papers, excluded = select_papers(data["results"], conf, year)
        awards = parse_awards(Path(f"{stem}-awards.html").read_text(encoding="utf-8"))
        for name, title in attach_awards(papers, awards + CURATED_AWARDS.get(vol, [])):
            print(f"{vol}: no paper for award {name!r}: {title}", file=sys.stderr)
        if vol in BIBS:
            found = bib_abstracts(stem.with_suffix(".bib").read_text(encoding="utf-8"))
            for p in papers:
                p["abstract"] = p["abstract"] or next(
                    (found[t] for t in sorted(p["aliases"]) if t in found), "")
        if vol in FORUMS:
            forums = _forums(Path(f"{stem}-forums.json").read_text(encoding="utf-8"))
            for p in papers:
                p["url"] = next((forums[t] for t in sorted(p["aliases"]) if t in forums),
                                FORUMS_FALLBACK)
        loaded[vol] = (conf, year, papers, excluded)
    for vol, (conf, year, papers) in (older or {}).items():
        loaded[vol] = (conf, year, papers, 0)

    editions, people = {}, {}
    mentions, slots = [], []  # slots: the author list each mention belongs to
    for vol, (conf, year, papers, excluded) in loaded.items():
        affs = [aff for p in papers for _, aff, _ in p["authors"]]
        identified = sum(map(bool, affs)) >= MIN_WITH_INSTITUTION * len(affs)
        for p in papers:
            authors, p["authors"] = p["authors"], []
            for pos, (name, aff, pid) in enumerate(authors):
                if not name:
                    continue
                if identified:
                    mentions.append(Mention(conf, year, p["id"], pos, name,
                                            institution_key(ror, aff), pid))
                    slots.append((p["authors"], aff))
                else:
                    key = f"{_slug(name)}~{conf}{year}"
                    p["authors"].append((name, aff, key))
                    people.setdefault(key, (name, True))
        editions[vol] = Edition(papers, excluded, identified)
    for m, (authors, aff), (key, name, ambiguous) in zip(mentions, slots, link_people(mentions),
                                                         strict=True):
        authors.append((m.name, aff, key))
        people[key] = (name, ambiguous)
    return editions, people

# Venue tracks named in an OpenReview source URL. Everything else hosted there (journal
# papers, blog posts, reproducibility reports) is not a conference paper.
TRACK_RE = re.compile(r"openreview\.net/.*/(?:(Conference)|(Position_Paper_Track)|"
                      r"(?:Track/)?(?:Datasets_and_Benchmarks|Evaluations_and_Datasets)(?:_Track)?)"
                      r"(?=[/?&#]|$)")
CMT_SOURCE = "cmt3.research.microsoft.com"  # ICML 2022 was reviewed on CMT
# paper_url of some oral records: an internal placeholder, not an OpenReview page.
PLACEHOLDER_URL = re.compile(r"[?&]id=\d{4}-Oral-")
TEST_OF_TIME = re.compile(r"test[- ]of[- ]time", re.IGNORECASE)


def _clean(s: str | None) -> str:
    return " ".join(html.unescape(s or "").split())


def _venue_track(r: dict) -> str | None:
    """"main", "position" or "datasets-benchmarks"; None for records that are not papers."""
    if not r["authors"]:
        return None
    src = r.get("sourceurl") or ""
    if not src:  # not recorded before 2022; NeurIPS 2022 sessions have none either
        return None if r["name"].startswith("Lightning Talks") else "main"
    if CMT_SOURCE in src:
        return "main"
    m = TRACK_RE.search(src)
    if not m:
        return None
    return "main" if m[1] else "position" if m[2] else "datasets-benchmarks"


def _presentation(group: list[dict], has_oral: bool) -> str:
    """How a main-track paper was presented, from all its records."""
    decision = " ".join(r.get("decision") or "" for r in group).lower()
    events = " ".join(f"{r.get('event_type') or ''} {r['eventtype']}" for r in group).lower()
    if "notable-top-5%" in decision or "long presentation" in decision:
        return "oral"
    if "notable-top-25%" in decision:
        return "spotlight"
    if "short presentation" in decision:
        return "poster"
    if has_oral or "oral" in decision or "oral" in events:
        return "oral"
    if "spotlight" in decision or "spotlight" in events:
        return "spotlight"
    return "poster" if decision.strip() else "unspecified"


def _paper_url(group: list[dict], conf: str, year: int) -> str:
    """The paper's OpenReview or proceedings page, else its page on the conference site."""
    for field in ("paper_url", "paper_pdf_url"):
        for r in group:
            url = r.get(field) or ""
            if url.startswith("http") and not PLACEHOLDER_URL.search(url):
                u = urlsplit(url)
                return u._replace(scheme="https", path=u.path.replace("//", "/")).geturl()
    r = group[0]
    return f"https://{conf}.cc/virtual/{year}/{r['eventtype'].lower()}/{r['id']}"


def select_papers(records: list[dict], conf: str, year: int) -> tuple[list[dict], int]:
    """(papers, excluded count) of one export.

    A paper can appear as several records: its poster, a spotlight talk with the same title,
    and an Oral event that may carry a newer title. Oral events never make a paper of their own.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    title_of = {}  # record id -> normalised title of its group
    for r in records:
        if r["eventtype"] != "Oral":
            t = norm(_clean(r["name"]))
            groups[t].append(r)
            title_of[r["id"]] = t
    oral_titles: dict[str, set[str]] = defaultdict(set)
    for r in records:
        if r["eventtype"] == "Oral":
            t = norm(_clean(r["name"]))
            linked = {title_of[i] for i in r.get("related_events_ids") or () if i in title_of}
            for g in linked or ({t} if t in groups else ()):
                oral_titles[g].add(t)

    papers, excluded = [], 0
    for t, group in groups.items():
        r = group[0]
        track = _venue_track(r)
        if track is None:
            excluded += 1
            continue
        papers.append({
            "id": r["id"],
            "title": _clean(r["name"]),
            "aliases": {t} | oral_titles[t],
            "abstract": _clean(r.get("abstract")),
            "url": _paper_url(group, conf, year),
            "track": _presentation(group, bool(oral_titles[t])) if track == "main" else track,
            "award": [],
            "authors": [(_clean(a["fullname"]), _clean(a.get("institution")) or None, a.get("id"))
                        for a in r["authors"]],
        })
    return papers, excluded


def _slug(name: str) -> str:
    return norm(name).replace(" ", "-") or "x"


class Mention(NamedTuple):
    """One author of one paper."""
    site: str
    year: int
    record: int  # record id of the paper
    pos: int     # position among its authors
    name: str
    inst: str | None  # institution key (see institution_key)
    pid: int | None   # author ID on the site; the exports have none before 2023


def link_people(mentions: list[Mention]) -> list[tuple[str, str, bool]]:
    """(person key, display name, ambiguous) for every mention.

    A site ID is one person across years, and two IDs of a site are never one person. Anything
    else is linked only by the same name at the same institution. Where a site has two IDs for
    that pair, it links nothing: its ID-less mentions share one "ambiguous" record.
    """
    # Work in a fixed order so that the result does not depend on the input order.
    def when(i: int) -> tuple[int, str, int, int]:
        m = mentions[i]
        return m.year, m.site, m.record, m.pos
    order = sorted(range(len(mentions)), key=when)
    node_of: dict[tuple, int] = {}  # (site, pid) -> node
    members: list[list[int]] = []   # node -> its mentions, in order
    where = [0] * len(mentions)     # mention -> node
    for i in order:
        m = mentions[i]
        n = len(members) if m.pid is None else node_of.setdefault((m.site, m.pid), len(members))
        if n == len(members):
            members.append([])
        members[n].append(i)
        where[i] = n
    ids: list[dict[str, int]] = [{} for _ in members]  # root -> {site: pid}
    for (site, pid), n in node_of.items():
        ids[n][site] = pid

    groups: dict[tuple[str, str], dict[int, None]] = defaultdict(dict)  # insertion-ordered sets
    for i in order:
        m = mentions[i]
        if m.inst and (name := norm(m.name)):
            groups[name, m.inst][where[i]] = None

    parent = list(range(len(members)))

    def find(n: int) -> int:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    id_site = {n: site for (site, _), n in node_of.items()}
    ambiguous = set()
    for _, nodes in sorted(groups.items()):
        sites = [id_site[n] for n in nodes if n in id_site]
        group = list(nodes)
        if len(set(sites)) < len(sites):
            group = [n for n in nodes if n not in id_site]
            ambiguous.update(group)
        for n in group[1:]:
            a, b = find(group[0]), find(n)
            if a != b and not any(ids[a].get(s, p) != p for s, p in ids[b].items()):
                parent[b] = a
                ids[a].update(ids[b])

    people: dict[int, list[int]] = defaultdict(list)
    for i in order:
        people[find(where[i])].append(i)
    out: list[tuple[str, str, bool]] = [("", "", False)] * len(mentions)
    for root, ms in people.items():
        name = mentions[max(ms, key=lambda i: mentions[i].year)].name
        site = next((s for s in SITES if s in ids[root]), None)
        if site:
            src = f"{site}-{ids[root][site]}"
        else:
            first = mentions[ms[0]]
            src = f"{first.site}{first.year}-{first.record}-{first.pos}"
        person = (f"{_slug(name)}~{src}", name, where[ms[0]] in ambiguous)
        for i in ms:
            out[i] = person
    return out


AWARD_ROW = re.compile(r"<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</tr>", re.DOTALL)
AWARD_LINK = re.compile(r'<a\s[^>]*href="/virtual/\d+/[^"]*"[^>]*>(.*?)</a>', re.DOTALL)


def _text(markup: str) -> str:
    return _clean(re.sub(r"<[^>]+>", " ", markup))


def parse_awards(page: str) -> list[tuple[str, str]]:
    """(award name, paper title) pairs of an awards_detail page, without repeats."""
    out = {}
    for label, body in AWARD_ROW.findall(page):
        link = AWARD_LINK.search(body)
        if link and _text(label):
            out[_text(label), _text(link[1])] = None
    return list(out)


def attach_awards(papers: list[dict], awards: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Add awards to the papers they name; returns the ones that match no paper.

    Test-of-time awards go to papers of older editions and are skipped."""
    by_title = {t: p for p in papers for t in p["aliases"]}
    unmatched = []
    for name, title in awards:
        if TEST_OF_TIME.search(name):
            continue
        paper = by_title.get(norm(title))
        if paper is None:
            unmatched.append((name, title))
        elif name not in paper["award"]:
            paper["award"].append(name)
    return unmatched

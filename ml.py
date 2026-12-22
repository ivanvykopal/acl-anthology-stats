"""ICLR, ICML and NeurIPS editions from the conferences' "virtual site" JSON exports."""
from __future__ import annotations

import html
import re
from collections import defaultdict
from typing import NamedTuple

from refs import norm

SITES = ("iclr", "icml", "neurips")  # also the order in which a person's key ID is chosen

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


def select_papers(records: list[dict], conf: str) -> tuple[list[dict], int]:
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
        url = r.get("paper_url") or ""
        if not url or PLACEHOLDER_URL.search(url):
            url = f"https://{conf}.cc{r['virtualsite_url']}"
        papers.append({
            "id": r["id"],
            "title": _clean(r["name"]),
            "aliases": {t} | oral_titles[t],
            "abstract": _clean(r.get("abstract")),
            "url": url,
            "track": _presentation(group, bool(oral_titles[t])) if track == "main" else track,
            "award": [],
            "authors": [(_clean(a["fullname"]), _clean(a.get("institution")) or None, a.get("id"))
                        for a in r["authors"]],
        })
    return papers, excluded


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
    order = sorted(range(len(mentions)), key=lambda i: mentions[i][:4])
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
        person = (f"{norm(name).replace(' ', '-') or 'x'}~{src}", name, where[ms[0]] in ambiguous)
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

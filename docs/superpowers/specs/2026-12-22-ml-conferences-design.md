# ICLR, ICML and NeurIPS on the stats site: design

Date: 2026-12-22
Status: approach approved in chat; this revision awaits review (see "Changed since the chat")
Branch: `ml-conferences`

## Intent

The site covers the *CL conferences from the ACL Anthology. Add ICLR, ICML and NeurIPS so
they can be read with the same statistics: papers, authors, team sizes, institutions,
countries, sectors, topics, awards, collaboration and retention.

## Goals

- ICLR, ICML and NeurIPS 2020–2026 (21 editions) with the same edition pages, conference
  overview and trends as the *CL conferences.
- People and newcomer statistics that never mix *CL and ML identities.

## Non-goals

- Workshops, rejected submissions, acceptance rates, review scores, pre-2020 editions.
- Linking ML people to ACL Anthology people.

## Anti-goals (a failure even if it runs)

- Different people merged because they share a name.
- *CL newcomer or returning shares changing because ML editions were added.
- A paper counted twice.

## Changed since the chat

Checking all 21 exports showed three things the chat proposal got wrong:

1. **2020–2022 exports have no author IDs** (every author, all three sites). IDs identify
   people from 2023 on; earlier mentions need evidence-based matching.
2. **"Same name plus shared institution or co-author" is too loose.** Measured against the
   2023+ IDs, it gets about 10% of matched pairs wrong. The rule is now institution only.
3. **ICLR 2026 also lacks abstracts.** They are only on proceedings.iclr.cc, one page per paper.

## Approaches considered

1. **Virtual-site export (chosen).**
   `https://{conf}.cc/static/virtual/data/{conf}-{year}-orals-posters.json`: public static
   files with titles, authors and institutions (89–99.9% of author slots).
2. OpenReview API: richest, but anonymous access answers `403 ChallengeRequiredError`.
3. Proceedings, Semantic Scholar, OpenAlex: no affiliations, a loose venue filter, or a
   shared daily budget. Proceedings are used only for missing abstracts.

## Decisions

### Families

Every dataset and index entry gets `family`: `"acl"` or `"ml"`. Newcomer, newcomer-first-author
and returning shares are computed within a family. ML history starts in 2020, so 2020 has no
newcomer share and the next years read high; the site says so.

### People in the ML family

Evidence, from hiding the 2023+ IDs and re-deriving them (precision / recall over pairs of
mentions of the same name; ranges over the three sites):

| Rule | Precision | Recall |
|---|---|---|
| Name only | 0.65–0.71 | 0.99 |
| Name + (institution or co-author) | 0.90–0.92 | 0.98 |
| **Name + institution (chosen)** | **0.96–0.97** | **0.91–0.92** |

With the chosen rule, unique-author counts are within 0.5% of the ID-based counts and
newcomer shares at most 2.1 points higher. Rules, in order:

- **Institution key** of a mention: the ROR name when matched, else the normalised text;
  none for blanks and `NON_AFFILIATIONS`.
- **With an ID (2023+):** `(site, ID)` is one person across years. Two IDs of one site are
  never merged.
- **Link:** people or ID-less mentions with the same normalised name and a common institution
  key are the same person, within and across sites.
- **Ambiguous pairs:** when two or more IDs of one site share a (name, institution) pair,
  that pair links nothing. Its ID-less mentions form one record flagged `ambiguous`, like the
  existing "?Name" records.
- **Conflicts:** a link that would put two IDs of one site into one person is skipped. Links
  are tried in order of (normalised name, institution key), so builds are reproducible.
- **No evidence, no link:** an ID-less mention without an institution is its own person.
- Mentions with an empty name are dropped.
- Display name: from the most recent mention.
- **Key:** `<slug of the display name>~<source>`: `<site>-<ID>` for the first ID (order iclr,
  icml, neurips, then lowest ID), else `<site><year>-<record id>-<author position>` of the
  earliest mention (by year, site, record ID, position); ambiguous records use the same form.
  Anthology keys have no inner `~`, so the two families cannot collide, and the site
  recognises an ML person by it.

### Editions and caching

- IDs `2020.iclr` … `2026.neurips`; labels `ICLR`, `ICML`, `NeurIPS`; scope `main` only.
- `CORE_RANKS`: all `A*` (ICORE2026, checked on portal.core.edu.au).
- Downloads are cached in `virtual/` (gitignored); `--refresh` re-downloads the exports and
  award pages. Linking spans all editions, so any changed ML source rebuilds all ML editions,
  and building a single edition still loads every export.

### Which records are papers

- `eventtype == "Oral"` records are never papers. Each links to its poster through
  `related_events_ids`; it only marks that poster as an oral. Its title is kept as an alias
  for award matching, because 18 orals carry a different title from their poster.
- The remaining records are merged by normalised title (ICML 2022 lists 2,348 for 1,233 papers).
- Kept, by `sourceurl`: the main conference, Datasets & Benchmarks (called "Evaluations and
  Datasets" in 2026) and Position Paper tracks, and ICML 2022's CMT source. Records without
  `sourceurl` are kept, except NeurIPS 2022 "Lightning Talks" sessions.
- Everything else is excluded and counted in `excluded_items`: journal papers (TMLR, JMLR,
  Annals of Statistics), ReScience and reproducibility papers, blog posts, "Bridging the Future".
- Paper type (`track`): `datasets-benchmarks` or `position` by venue track; otherwise `oral`,
  `spotlight` or `poster`; `unspecified` when the export has no decision and no oral or
  spotlight marker (most of 2020). ICLR 2023 "notable-top-5%" is `oral` and "notable-top-25%"
  is `spotlight`; ICML 2022 "Long Presentation" is `oral`.
- Paper URL: `paper_url` or `paper_pdf_url` when it is a real link, else the virtual-site page.
  ICLR 2020 has neither (its pages are gone), so its OpenReview links come from the
  conference's own `iclr.cc/virtual_2020/papers.json`.
- The NeurIPS 2021 export leaves out that year's Datasets & Benchmarks track, so its papers are
  missing from the site.

### Affiliations

- HTML entities are unescaped in ML names, titles and institutions.
- `refs.py` gains an alias table for frequent forms ROR misses (`MIT`: 2,511 author slots,
  `Purdue University`: 1,308, `UCLA`, `Google Brain`, `Stanford`, `CMU`, …).
- **The aliases also apply to *CL editions**, because institution pages cover both families.
  Their institution, country and sector figures move slightly. Aliases are tried only after every
  direct match, and a campus split off by a comma is joined first ("University of Maryland,
  Baltimore County").
- When several ROR organisations share a name, the one with most children wins, then the lowest
  ID. Before, names such as "NTT" and "NEC" could resolve differently in each build.

### Topics

Same `TOPICS` keywords over title + abstract. ICML 2026 abstracts come from PMLR volume 306 (one
file, covering 97% of the papers). ICLR 2026 and NeurIPS 2026 use titles only: NeurIPS has no
abstracts published, and ICLR's would take 5,351 page requests to servers that stopped answering
during the build (changed while building; Semantic Scholar has only 32% of them). A new
`abstract_coverage` field lets the site flag any edition under 50%.

### Awards

- Parsed from `https://{conf}.cc/virtual/{year}/awards_detail`, matched by title within the
  edition. Test-of-time awards go to older papers and are not stored.
- ICLR 2021, 2025 and 2026 are missing there and come from a table in the code with source
  links (8, 6 and 3 papers). ICLR 2020 gave no paper awards.

### Site

- Name "NLP & ML conference statistics", subtitle "ACL Anthology · ICLR · ICML · NeurIPS".
- Sidebar and the home table group conferences as "*CL conferences" and "ML conferences".
- **"What has changed" on the home page gets one list per family.** It pools all conferences
  of a year, so mixing in ML from 2020 on would show a change of mix as a trend. The compare
  chart keeps every conference and gains a "Conferences" filter (All, *CL, ML).
- Wording that names the Anthology (source line, profile link, person ID, affiliation, abstract
  and award notes) depends on the family. ML people have no profile link; their panel explains
  how they were matched.
- ML edition pages hide the scope buttons, since there is only one scope.
- Institution pages combine both families.

## Constraints

- Python 3 stdlib + `defusedxml` at build time; no frontend build step.
- Downloads only from `iclr.cc`, `icml.cc`, `neurips.cc` and `proceedings.mlr.press`,
  host-pinned like `refs._get`.
- No stated licence was found for the exports. The site publishes derived statistics plus
  titles, names and links, not abstracts.

## Verification

- `unittest` for record selection, paper type, person linking and award parsing.
- A full build whose *CL newcomer and returning shares equal those on `main`, and whose ML
  paper counts equal the table in the plan.
- A browser pass over home, an ML edition, an ML overview, an ML person and a *CL edition.

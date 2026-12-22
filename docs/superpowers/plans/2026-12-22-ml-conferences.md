# ICLR, ICML and NeurIPS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add ICLR, ICML and NeurIPS 2020–2026 to the site with the same statistics as the *CL conferences.

**Architecture:** A new `ml.py` downloads the conference sites' JSON exports, selects papers, links people and attaches awards. It hands `stats.py` the same record dicts `parse_papers` returns, so `aggregate()` and `build_cross()` compute the numbers. A `family` field (`"acl"` / `"ml"`) keeps newcomer statistics and site wording apart.

**Tech Stack:** Python 3 stdlib + `defusedxml`, `unittest`, vanilla JS/SVG.

**Spec:** `docs/superpowers/specs/2026-12-22-ml-conferences-design.md`

## Global Constraints

- No new dependencies.
- Download hosts: `iclr.cc`, `icml.cc`, `neurips.cc`, `proceedings.iclr.cc`, `proceedings.mlr.press`. HTTPS only.
- Edition IDs `2020.iclr` … `2026.neurips`; labels exactly `ICLR`, `ICML`, `NeurIPS`; scope `main` only.
- ML people never link to Anthology people. Two IDs of one site are never one person.
- *CL `newcomer_share`, `newcomer_first_author_share` and `returning_share` stay identical to `main`.
- Abstracts are never written to `data/`.
- `python stats.py <id>` rewrites `index.json` and the people shards from only the given IDs. Build with no IDs before committing `data/`.
- Run tests with `py -m unittest discover -s tests -v`.

## Review Focus

- One person with two accounts on one site at one institution: both stay separate and their ID-less mentions go to an `ambiguous` record (Task 2).
- An oral with a different title from its poster, holding an award under the oral title: one paper, typed `oral`, award attached (Task 1).
- An author with a blank name, or a name with no Latin letters: the first is dropped, the second gets a valid key and never links by name (Task 2).
- A download that fails or returns HTML (bot check, 404): the build names the URL and stops without overwriting the cached file (Task 3).
- Moving from an ML edition to a *CL edition: scope buttons, profile links and Anthology wording come back (Task 5).

---

### Task 1: Paper selection and awards parsing (`ml.py`)

**Files:** Create `ml.py`, `tests/__init__.py`, `tests/test_ml.py`

**Interfaces:**
- Produces: `select_papers(records: list[dict], conf: str, year: int) -> tuple[list[dict], int]`: papers and excluded count. Paper: `{"id": int, "title": str, "aliases": set[str], "abstract": str, "url": str, "track": str, "award": list[str], "authors": list[tuple[str, str | None, int | None]]}` (name, institution, site ID). `aliases` holds `norm()` of its poster and oral titles.
- Produces: `parse_awards(page: str) -> list[tuple[str, str]]` (label, title), duplicates removed.
- Produces: `attach_awards(papers: list[dict], awards: list[tuple[str, str]]) -> list[tuple[str, str]]`: fills `award`, returns the unmatched ones; skips labels that `stats.AWARD_RULES` calls `test_of_time` (repeat that regex; do not import `stats`).

- [ ] **Step 1: Write the failing tests.** Use a helper `rec(id, name, **kw)` with defaults `eventtype="Poster"`, `event_type=None`, `decision=None`, `sourceurl=None`, `paper_url=None`, `related_events_ids=[]`, `virtualsite_url=f"/virtual/2025/poster/{id}"`, one author `{"id": 1, "fullname": "Ada Lovelace", "institution": "MIT"}`. Below, `S(conf, track)` is `f"https://openreview.net/group?id={conf}/{track}"`.

| Test | Input | Assertion |
|---|---|---|
| `test_oral_marks_poster` | poster 1 "Old Title"; Oral 2 "New Title", `related_events_ids=[1]` | 1 paper, title "Old Title", `track == "oral"`, `aliases == {"old title", "new title"}` |
| `test_session_header_is_not_a_paper` | only Oral "Oral Presentations" | `([], 0)` |
| `test_merges_repeated_titles` | ids 1 and 2, "A  Title" / "a title", second `eventtype="Spotlight"`, both decision "Accept" | 1 paper, `track == "spotlight"` |
| `test_icml_2022_short_talks_are_posters` | same, both "Accept for Short Presentation" | `track == "poster"` |
| `test_venue_tracks` | `S("NeurIPS.cc/2024", "Datasets_and_Benchmarks_Track")`, `S("NeurIPS.cc/2023", "Track/Datasets_and_Benchmarks")`, `S("NeurIPS.cc/2026", "Evaluations_and_Datasets_Track")`, `S("ICML.cc/2025", "Position_Paper_Track")` | `datasets-benchmarks` ×3, `position` |
| `test_excluded_sources` | TMLR-2024, `S("ICLR.cc/2025", "BlogPosts")`, a JmlrOrg URL, `2022_rescience_journal_track`, `neurips2026-bridging-the-future`; "Lightning Talks 4B-1" with no source | `([], 6)` |
| `test_iclr_2023_labels` | "Accept: notable-top-5%", "Accept: notable-top-25%", "Accept: poster" | `oral`, `spotlight`, `poster` |
| `test_unspecified_without_markers` | no decision, no source | `unspecified` |
| `test_url_falls_back_to_virtual_site` | `paper_url` `None`, and `https://openreview.net/forum?id=2025-Oral--3792-1b8c5011` | both `https://iclr.cc/virtual/2025/poster/1` |
| `test_unescapes_html` | institution `Xi&#x27;an Jiaotong University`, title `A &amp; B` | `Xi'an Jiaotong University`, `A & B` |
| `test_parse_awards_both_layouts` | one `<tr>` with `<a class="small-title …" href="/virtual/2024/oral/1">`, one with a plain `<a href="/virtual/2026/poster/2" style=…>` | both `(label, title)` pairs |
| `test_award_matches_oral_title` | paper with alias "new title"; awards ("Outstanding Paper", "New Title"), ("Test of Time Award", "Old Thing"), ("Best Paper", "Nope") | `award == ["Outstanding Paper"]`; returns only the "Nope" pair |

- [ ] **Step 2:** Run the tests. Expected: `ModuleNotFoundError: No module named 'ml'`.
- [ ] **Step 3: Implement.** Order for paper type: venue track; ICLR notable labels; ICML 2022 long / short; oral (decision, `event_type`, or a linked Oral event); spotlight; `poster` if there is any decision; `unspecified`. Link Oral events by `related_events_ids`, then by equal `norm()` title.
- [ ] **Step 4:** Run the tests. Expected: `OK`, 12 tests.
- [ ] **Step 5:** Commit "Select ICLR, ICML and NeurIPS papers from the virtual-site exports".

### Task 2: Institution aliases and person linking

**Files:** Modify `refs.py` (`Ror._lookup`), `ml.py`; Test `tests/test_ml.py`, `tests/test_refs.py`

**Interfaces:**
- Produces: `refs.ALIASES: dict[str, str]`, `norm()` form -> name ROR knows, tried in `_lookup` only after the exact and loose lookups fail.
- Produces: `ml.Mention = NamedTuple(site: str, year: int, record: int, pos: int, name: str, inst: str | None, pid: int | None)`, where `inst` is an institution key.
- Produces: `ml.link_people(mentions: list[Mention]) -> list[tuple[str, str, bool]]`: (key, display name, ambiguous) per mention, in input order.

- [ ] **Step 1: Write the failing linking tests.** `M(site, year, record, name, inst, pid)` builds a mention with `pos=0`.

| Test | Mentions | Assertion |
|---|---|---|
| `test_same_id_across_years` | iclr 2024 and 2025, pid 7, institutions A and B | one key, `ada-lovelace~iclr-7` |
| `test_name_alone_never_links` | iclr pid 1 at A; icml pid 2 at B | two keys |
| `test_name_and_institution_link_across_sites` | iclr pid 1 at A; icml pid 2 at A | one key, `…~iclr-1` |
| `test_link_through_shared_id` | neurips 2021 no ID at B; iclr pid 1 at A in 2023, at B in 2024 | one key |
| `test_two_ids_on_one_site_stay_apart` | iclr pids 1 and 2 at A; iclr 2020 no ID at A | three keys; only the third is `ambiguous` |
| `test_conflicting_chain_is_cut` | iclr pid 1 at A; icml pid 9 at A and at B; iclr pid 2 at B | iclr pids 1 and 2 have different keys |
| `test_order_does_not_matter` | the same mentions reversed | same key per mention |
| `test_no_institution_no_link` | two 2020 mentions, `inst=None` | two keys |
| `test_non_latin_name` | name "李明", pids 1 (iclr) and 2 (icml), both at A | two keys, each starting `x~` |
| `test_display_name_is_most_recent` | pid 1, "J Kolter" 2023, "Zico Kolter" 2025 | display "Zico Kolter", key `zico-kolter~iclr-1` |

- [ ] **Step 2: Write the failing alias test** in `tests/test_refs.py`. Skip it when `ref/ror.zip` is absent. For every entry of `ALIASES`, `Ror().match(alias)` has a non-`None` sector; also `match("MIT")[0] == "Massachusetts Institute of Technology"` and `match("Google Brain")[0] == "Google"`.
- [ ] **Step 3:** Run the tests. Expected: failures for the missing `link_people` and `ALIASES`.
- [ ] **Step 4: Implement `ALIASES`:**

| Written as | ROR name |
|---|---|
| MIT | Massachusetts Institute of Technology |
| Purdue University | Purdue University West Lafayette |
| UCLA / UCSD | University of California, Los Angeles / San Diego |
| Stanford, Harvard, Princeton, Cornell | … University |
| CMU / NYU / UCL / Oxford | Carnegie Mellon University / New York University / University College London / University of Oxford |
| HKUST / HKU / NUS / USTC | Hong Kong University of Science and Technology / University of Hong Kong / National University of Singapore / University of Science and Technology of China |
| University of Maryland | University of Maryland, College Park |
| Swiss Federal Institute of Technology Lausanne | EPFL |
| University of Tuebingen | University of Tübingen |
| Google Brain | Google |
| Facebook AI Research, Facebook AI, Meta AI, Meta FAIR | Meta |
| Tencent AI Lab, Tencent Youtu Lab | Tencent |
| IBM Research, IBM Research AI | IBM |
| Huawei, Huawei Noah's Ark Lab | Huawei Technologies |
| Adobe, Adobe Research | Adobe Systems |
| NVIDIA Research / Qualcomm AI Research / Salesforce Research / Intel Labs / Baidu Research / Amazon Web Services | Nvidia / Qualcomm / Salesforce / Intel / Baidu / Amazon |
| CISPA Helmholtz Center for Information Security | Helmholtz Center for Information Security |

Leave out "Swiss Federal Institute of Technology" with no city: it could be ETH Zurich or EPFL.

- [ ] **Step 5: Implement `link_people`.** Union-find over nodes `(site, pid)` or a single ID-less mention:
  1. Group nodes by `(norm(name), inst)`, skipping an empty `norm(name)` or `inst`.
  2. A group with two or more IDs of one site is ambiguous: union only its ID-less mentions and mark them.
  3. For the other groups, sorted by `(name, inst)` with nodes in order of their earliest `(year, site, record, pos)`, union each node into the first unless the merged set would hold two IDs of one site. Keep the `{site: pid}` map on the root.
  4. Key and display name as the spec says; an empty slug becomes `x`.
- [ ] **Step 6:** Run the tests. Expected: `OK`.
- [ ] **Step 7:** Commit "Link ML authors by site ID, or by name plus institution".

### Task 3: Downloads and edition loading (`ml.py`)

**Files:** Modify `ml.py`, `.gitignore`; Test `tests/test_ml.py`

**Interfaces:**
- Consumes: Task 1 and 2 functions; `refs.Ror.match`.
- Produces: `ml.EDITIONS: dict[str, tuple[str, int]]` (`"2025.iclr" -> ("iclr", 2025)`), `ml.LABELS = {"iclr": "ICLR", "icml": "ICML", "neurips": "NeurIPS"}`, `ml.VIRTUAL_DIR = Path("virtual")`.
- Produces: `ml.ensure_exports(refresh: bool = False) -> list[Path]`: every cached source file.
- Produces: `ml.load_editions(ror: Ror) -> tuple[dict[str, tuple[list[dict], int]], dict[str, tuple[str, bool]]]`: per edition ID its records and excluded count, and `key -> (display name, ambiguous)`. Records have the `parse_papers` shape; the third author element is the person key.

- [ ] **Step 1: Write the failing tests** with `ml._get` patched and `VIRTUAL_DIR` in a temporary directory.
  - `test_bad_download_keeps_cache`: the cached file exists and `_get` returns `b"<!doctype html>"`; `ensure_exports(refresh=True)` raises `RuntimeError` naming the URL, and the file's bytes are unchanged.
  - `test_blank_author_dropped`: an author with `fullname=""` is absent from the loaded record.
  - `test_missing_abstracts_filled`: an ICML 2026 record with no abstract gets the one with the same normalised title from a two-entry `.bib` fixture whose title contains `{TUR}-{DPO}`.
- [ ] **Step 2:** Run the tests. Expected: failures for the missing functions.
- [ ] **Step 3: Implement.**
  - `ml._get` is separate from `refs._get` but works the same way: pinned hosts, redirects only among them.
  - Cache files: `<conf>-<year>.json`, `<conf>-<year>-awards.html`, `icml-2026.bib` (from `/v306/assets/bib/bibliography.bib`), `iclr-2026-abstracts.json` (normalised title -> abstract). Write to a temporary file and rename, only after the content parses.
  - ICLR 2026 abstracts: read the index `https://proceedings.iclr.cc/paper_files/paper/2026`, fetch each `-Abstract-` page with 4 threads, save every 250 pages, and resume from what is saved. A page that fails twice is logged and skipped. `--refresh` does not fetch saved pages again.
  - `CURATED_AWARDS`, with the source link as a comment:
    - 2021 (qbitai.com/2021/04/22700.html), "Outstanding Paper": Beyond Fully-Connected Layers with Quaternions: Parameterization of Hypercomplex Multiplications with $1/n$ Parameters · Complex Query Answering with Neural Link Predictors · EigenGame: PCA as a Nash Equilibrium · Learning Mesh-Based Simulation with Graph Networks · Neural Synthesis of Binaural Speech From Mono Audio · Optimal Rates for Averaged Stochastic Gradient Descent under Neural Tangent Kernel Regime · Rethinking Architecture Selection in Differentiable NAS · Score-Based Generative Modeling through Stochastic Differential Equations
    - 2025 (blog.iclr.cc/2025/04/22/…), "Outstanding Paper": Safety Alignment Should be Made More Than Just a Few Tokens Deep · Learning Dynamics of LLM Finetuning · AlphaEdit: Null-Space Constrained Model Editing for Language Models. "Honorable Mention": Data Shapley in One Training Run · SAM 2: Segment Anything in Images and Videos · Faster Cascades via Speculative Decoding
    - 2026 (blog.iclr.cc/2026/04/23/…), "Outstanding Paper": Transformers are Inherently Succinct · LLMs Get Lost In Multi-Turn Conversation. "Honorable Mention": The Polar Express: Optimal Matrix Sign Methods and their Application to the Muon Algorithm
  - Add `virtual/` to `.gitignore`.
- [ ] **Step 4:** Run the tests. Expected: `OK`.
- [ ] **Step 5: Check against the real exports.** Run `py -c "import ml, refs; ml.ensure_exports(); e, _ = ml.load_editions(refs.Ror()); print(*((k, len(r), x) for k, (r, x) in e.items()), sep='\n')"`. Expected papers (excluded):

| Year | ICLR | ICML | NeurIPS |
|---|---|---|---|
| 2020 | 687 (0) | 1084 (0) | 1898 (0) |
| 2021 | 860 (0) | 1183 (0) | 2334 (0) |
| 2022 | 1095 (0) | 1233 (0) | 2838 (115) |
| 2023 | 1574 (10) | 1828 (37) | 3540 (44) |
| 2024 | 2260 (36) | 2610 (24) | 4494 (43) |
| 2025 | 3705 (122) | 3331 (8) | 5824 (34) |
| 2026 | 5353 (115) | 6554 (74) | 9001 (109) |

2026 exports may still change. If a count differs, find the added or removed records before accepting it.

- [ ] **Step 6:** Commit "Download and load ML conference editions".

### Task 4: Build integration (`stats.py`) and data

**Files:** Modify `stats.py` (`CORE_RANKS`, `SCHEMA`, `AWARD_RULES`, `aggregate`, `_index_entry`, `_shard`, `build_cross`, `main`, module docstring); Test `tests/test_stats.py`; rebuild `data/`

**Interfaces:**
- Consumes: Task 3.
- Produces: `aggregate(..., family: str = "acl", resolve=None)`; `resolve(name, pid) -> (key, display, ambiguous)` defaults to `people.resolve`.
- Produces: `build_ml(vol_ids: list[str], out_dir: Path, force: bool, refresh: bool) -> list[dict]` (index entries).
- Produces for the site: `family` on datasets and index entries; `stats.abstract_coverage`, also in the index; `stats.anthology_id_coverage` is `null` for ML; ML people in `data/people/ml-<shard>.json`; ML entries in `data/names/` like the others.

- [ ] **Step 1: Write the failing tests.**
  - `test_newcomers_are_per_family`: `build_cross` on temporary datasets. ACL 2024 has person `a`; ACL 2025 has `a` and `b`; ICLR 2023 has `x~iclr-1`; ICLR 2024 has `x~iclr-1` and `y~iclr-2`. ACL 2025 newcomer share is 0.5, ICLR 2024 is 0.5, ACL 2024 and ICLR 2023 are `None`.
  - `test_ml_people_use_own_shards`: `_shard("yang-liu~iclr-1") == "ml-y"`, `_shard("yang-liu") == "y"`, `_shard("~yang-liu") == "_"` (unchanged).
  - `test_award_categories`: "Best Paper Runner-up" and "Outstanding Position Paper Honorable Mention" are `honorable`; "Best Paper (DB track)" and "Datasets and Benchmarks Best Paper" are `best`; "Outstanding Position Paper Award" is `outstanding`.
- [ ] **Step 2:** Run the tests. Expected: failures.
- [ ] **Step 3: Implement.** In `build_cross`, group by `(family, scope)` where it now groups by `scope`. `main()` sends IDs in `ml.EDITIONS` to `build_ml` and the rest to `build_event`; with no IDs it builds both. `build_ml` reuses `_fresh` with every ML source plus `ROR_PATH`, loads the editions only when one is stale, and always links over all 21 even when asked for one. It does not use `vol_meta` (which upper-cases labels) or `is_research` (Task 1 already selects papers). Titles: "International Conference on Learning Representations (ICLR 2025)", and likewise "International Conference on Machine Learning" and "Conference on Neural Information Processing Systems". Set `SCHEMA = 11`.
- [ ] **Step 4:** Run the tests. Expected: `OK`. Commit "Build ML conferences alongside the Anthology ones".
- [ ] **Step 5: Full build.** Run `py stats.py`. Expected: 21 new editions and no warnings about them; the unmatched-award log lists only awards to papers outside the edition.
- [ ] **Step 6: Prove *CL retention is unchanged.** Compare `git show main:data/index.json` with the new file for every `family == "acl"` entry on `papers`, `unique_authors`, `newcomer_share`, `newcomer_first_author_share`, `returning_share`. Expected: 0 differences. If the local XML is newer than the committed data, first rebuild `main` in a separate worktree with the same `xml/` and `ref/`, and compare against that.
- [ ] **Step 7:** Report how *CL institution and country figures moved because of the aliases, and the size of `data/` (143 MB before). Commit "Add ICLR, ICML and NeurIPS data (SCHEMA 11)".

### Task 5: Site (`index.html`)

**Files:** Modify `index.html`

**Interfaces:**
- Consumes: Task 4 fields.
- Produces: `FAMILIES = { acl: {...}, ml: {...} }`, holding `label` ("*CL conferences" / "ML conferences"), `source`, `noAwards`, `awardSource`, `noAffiliations`, `noAbstracts`; and `familyOf(conf)`.

- [ ] **Step 1: Order and navigation.** `conferences()` sorts by family (acl first, so the *CL conferences keep their colours), then rank, then name. `buildNav` and `renderGlance` print a heading per family. In `buildNav`, replace the `.nav-group:nth-child(…)` focus lookup, which the headings break, with a `data-conf` lookup.
- [ ] **Step 2: Home.** `renderFacts` writes one list per family, each with its own base year. Add `#cmp-family` (All / *CL / ML) to the compare controls; `renderCompare` filters its series by it. ML has only main-conference papers, so choosing ML sets `#cmp-scope` to `main` and disables it. Update the heading, lede and cards so they do not say every conference has Findings and workshops.
- [ ] **Step 3: Wording.** Replace each literal "Anthology" that describes the current data with the `FAMILIES` text: source line, person ID badge and coverage row, profile link, award, affiliation and abstract notes, metric notes. Newcomer notes say "tracked *CL conferences" or "tracked ML conferences (since 2020)". Topic views show a "titles only" note when `abstract_coverage < 0.5`.
- [ ] **Step 4: People.** Add `isMl(key)`: true when `~` appears after the first character. `personShard` mirrors `_shard` with it, and `openPerson` uses it to drop the profile link. For ML people `prepareDataset` sets `a.id = null`, and `whoLine` falls back to "no affiliation" instead of "no Anthology ID". Their panel reads: "Matched across ICLR, ICML and NeurIPS by conference account, or by name plus institution. Papers under another institution may be listed separately." For ambiguous records: "These papers may belong to several people named …".
- [ ] **Step 5: Labels.** Add to `TRACK_LABELS`: `oral` "Oral", `spotlight` "Spotlight", `poster` "Poster", `unspecified` "Not recorded", `datasets-benchmarks` "Datasets & Benchmarks", `position` "Position". Hide `#scopes` when the event has one scope and is ML. Set the new site name and subtitle in the title, meta description, brand and `setDocTitle`.
- [ ] **Step 6: Check in a browser** (`py -m http.server`), in light and dark themes and at 390 px width, with no console errors:

| Open | Expect |
|---|---|
| Home | two groups in the sidebar and table; one "What has changed" list per family; the compare filter works |
| `#2025.iclr`, every tab | 3,705 papers; 6 awarded papers; no Anthology wording; no scope buttons |
| `#2026.neurips`, Topics | the "titles only" note |
| `#2020.icml` | "Not recorded" as the only type; no newcomer share |
| `#conf:NeurIPS` | 2020–2026, with Datasets & Benchmarks and Position rows |
| Search for an author with papers at ICLR and NeurIPS | one record with both, no profile link |
| `#2025.acl` right after `#2025.iclr` | scope buttons, profile links and Anthology wording are back |

- [ ] **Step 7:** Commit "Show ICLR, ICML and NeurIPS on the site".

# UI Redesign and Conference-Movement Statistics — Design

Date: 2026-12-21
Status: approved in chat (accent: teal; all six new statistics; skills applied, not installed)

## Intent

The site holds per-edition author/institution statistics for the *CL conferences. Readers
(paper authors, mostly) come with concrete questions: how big is the conference, how many
newcomers get in, where papers come from, how my institution did, who works with whom. Today
the answers are buried in dense charts with jargon, hover-only values and an accent colour the
owner dislikes. Goal: make the answers easy to find and read, accessible, in light and dark
mode, and add statistics that show how the conferences are moving.

## Goals

- A Home page answering "how are the *CL conferences moving?": one row per conference with a
  small chart and plain-language takeaways, plus cross-conference charts for newcomers,
  industry share, countries and team size.
- Search on Home that jumps to a conference, an edition, a person or an institution.
- Edition and conference pages keep today's content, regrouped under plain headings; expert
  extras (network, pair trends, community-structure meters) go in folded sections.
- Every chart: a title, a generated one-line takeaway, direct labels where feasible, a
  "Show as table" toggle, values reachable without hover.
- Light / dark / system theme switch, remembered in localStorage; teal accent; colour-blind-safe
  series palette; Atkinson Hyperlegible Next font with system fallback.
- Accessibility: skip link, ARIA tabs with arrow keys, sortable headers operable by keyboard,
  side panel is a real modal dialog (inert when closed, Esc closes, focus returns), visible
  focus, prefers-reduced-motion respected, WCAG AA text contrast in both themes.

## Data-driven copy (hard rule)

The site is rebuilt regularly with new papers. No number, year, conference name, ranking or
trend direction may be hard-coded in HTML or JS copy. All takeaway sentences are templates
filled from `data/index.json` / per-edition JSON at load time, and must degrade gracefully when
a value is missing (first edition has no previous one, coverage below threshold, a conference
without Findings, a newly added conference). Conference lists, colours and year ranges come
from the index. Static copy is limited to definitions and caveats.

## New statistics

Computed in `stats.py` (SCHEMA bump → full rebuild), carried on index entries:

| Field | Meaning |
|---|---|
| `industry_share` | papers with ≥1 company author / papers with ≥1 ROR-typed institution |
| `industry_only_share` | papers whose typed institutions are all companies / same base |
| `academia_only_share` | papers whose typed institutions are all education / same base |
| `returning_share` | authors of the previous edition (same conference + scope) who publish again |
| `newcomer_first_author_share` | papers whose first author is absent from all earlier-year datasets of the scope |
| `n_institutions`, `n_countries` | distinct matched institutions / countries |
| `top10_inst_share` | papers with an author from the edition's 10 largest institutions / papers with any institution |

Institutions also carry `type` (ROR type, or null when not ROR-matched).

Client-side from the existing index: year-on-year growth of papers and authors, Findings share
of main + Findings, top-country shares over time.

Shares that depend on affiliations are hidden for editions under the existing 30% coverage floor.

## Approaches considered

1. Restyle only (new colours/fonts on the current layout): cheapest, but leaves the
   discoverability and hover-only problems. Rejected.
2. Rebuild with a framework + chart library (e.g. Vite + Observable Plot): richer charts, but adds
   a build step to a no-build static site deployed by copying files. Rejected.
3. **Chosen:** keep the single-file vanilla JS + hand-drawn SVG architecture, add a Home view,
   restructure views, upgrade the chart helpers (table toggle, direct labels, accessible
   tooltips), new theme tokens; pipeline adds the new fields.

## Non-goals

No acceptance rates (not in the Anthology), no new dependencies, no server, no change to deploy.

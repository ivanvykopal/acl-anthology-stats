# Awards Views Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show award information across authors, a new Awards tab, author history and the conference overview.

**Architecture:** Static site (`index.html`) over JSON built by `stats.py`. Per-volume views derive client-side from the volume JSON; cross-volume views read two new build fields.

**Tech Stack:** Python 3 (stats.py), vanilla JS/SVG (index.html).

**Spec:** `docs/superpowers/specs/2026-12-21-awards-views-design.md`

## Global Constraints
- Anthology data only. A volume with 0 award tags shows "no award data", never 0.
- Awarded paper = any award tag; rates count papers once.
- Rate groups with fewer than 10 papers are hidden.

## Review Focus
- Switching from a volume with awards (Awards tab open) to one without: falls back to Overview, tab button hidden.
- Paper with two awards: one row in the awarded-papers table listing both; counted once in rates.
- Author panel opened from the awarded-papers table closes/opens like from the Authors table.
- Conference with no tagged year at all (COLING): awards panel says no data instead of an empty chart.
- Person history for venues built before awards existed: missing 8th field reads as 0.

---

### Task 1: Build data (stats.py)
**Files:** Modify `stats.py` (`_index_entry`, `build_cross`)
**Produces:** index entry fields `award_papers: int`, `award_dist: {cat: int}`; people `venues[i][7]: int` (awarded papers).
- [ ] Add both fields in `_index_entry`; in `build_cross` count awarded papers per author key per dataset and append as 8th venue field; update docstring.
- [ ] Run `py stats.py`; verify `jq` on `data/index.json` and a people shard.

### Task 2: Per-volume UI (index.html)
**Consumes:** paper `award: [{name, cat}]`, `stats.award_dist`, `AWARD_LABELS`.
- [ ] `VIEWS` constant replaces three hard-coded view lists; `showTab(name)` used by tab buttons and the Overview card.
- [ ] Authors: `awards` field in `authorsView`, column + sort default descending.
- [ ] Institutions: move Awards column after 1st-author (header and row).
- [ ] Awards tab: section with category filter, sortable table, moved panels, three rate panels; tab button hidden when `award_papers` is 0.
- [ ] Overview card: clickable to Awards tab; "no award data" when 0.

### Task 3: Cross-volume UI (index.html)
**Consumes:** Task 1 fields.
- [ ] History: summary suffix and 🏆 column from `venues[i][7] ?? 0`.
- [ ] Conference overview: generalise `renderConfTracks` stacked chart to `stackedYears(...)`; add Awards by year panel using it; untagged years labelled.

### Task 4: Verify in browser
- [ ] Each Review Focus line exercised on the local server; screenshots of new surfaces.

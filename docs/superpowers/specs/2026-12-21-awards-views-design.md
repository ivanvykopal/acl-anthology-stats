# Awards views — design

## Intent
Awards were only visible in the Collaboration tab, a plain Overview number, an off-screen
Institutions column and detail-panel badges. Make award information visible wherever a
reader compares authors, institutions, years and topics, using Anthology data only.

## Goals
1. **Authors table**: sortable *Awards* column (awarded papers in the volume; blank when 0).
2. **Awards tab** (per volume, shown only when the volume has award tags):
   - awarded-papers table: title (Anthology link), award name, category, paper type,
     authors (click opens author panel), institutions; category filter; sortable columns;
   - the three panels moved from Collaboration: by category, by institution, awarded
     collaborations;
   - award rate by paper type, topic and country ("k / n · %"), groups with < 10 papers hidden.
3. **Author history**: summary adds "· N awarded papers"; per-venue table gets a 🏆 column.
4. **Conference overview**: "Awards by year" stacked bars by category plus year × category
   table; a year without award tags reads "no award data in the Anthology".
5. **Institutions table**: *Awards* column moves to right after *1st-author*.
6. **Overview card** "Award papers" links to the Awards tab; 0 tags → "no award data".

## Non-goals
Manually curated awards; award citations text; new award categories.

## Rules
- Awarded paper = any `<award>` tag. Rates and author counts count a paper once; category
  counts count each award.
- 0 award tags in a volume means "not recorded", never "0 awards".

## Approach
Per-volume views (1, 2, 5, 6) derive from the already-loaded volume JSON (papers carry
award, track, topics, inst; institutions carry country). Cross-volume views need build data:
people venues gain an 8th field (awarded papers), index entries gain `award_papers` and
`award_dist`. Conference chart reuses the existing stacked-year chart code (generalised from
paper types) rather than a second implementation.

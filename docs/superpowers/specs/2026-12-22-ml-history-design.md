# ICLR, ICML and NeurIPS before 2020: design

Date: 2026-12-22
Status: requested in chat ("add as much information as you can for all the versions")
Branch: `ml-history`. Extends `2026-12-22-ml-conferences-design.md`.

## Sources

| Editions | Source | Institutions | Abstracts |
|---|---|---|---|
| NeurIPS 2013–2019 | papers.nips.cc metadata files | yes | yes |
| NeurIPS 1987–2012 | papers.nips.cc pages | no | yes |
| ICML 2013–2019 | PMLR bibliographies | no | yes |
| ICML 1988–2012, ICLR 2013–2019 | mlanthology.org | no | where listed |

`python history.py` downloads them into `virtual/history/`, one page per second and host, and
resumes after an interruption. Before a build it must be complete; the build never starts it.

## Automated access

- robots.txt of iclr.cc, icml.cc and neurips.cc closes `/static` to automated tools. The
  2020–2026 exports are there. The build uses the copies already in `virtual/` and does not
  download them again, not even with `--refresh`. New editions need the organisers' permission.
- For the same reason, the ICLR 2026 and NeurIPS 2026 abstract files are not used.
- papers.nips.cc, proceedings.mlr.press and mlanthology.org have no such rule.

## People

People are never matched by name alone. An edition in which under half of the author slots have an
institution (`people: false`) therefore has:

- the number of distinct author names in place of authors;
- no Authors, Institutions or Collaboration tabs, and no person records or search entries;
- no newcomer or returning shares, and no effect on those of other editions.

The first edition of an ML conference with identified people has no newcomer share, because its
own earlier authors are unknown. That is NeurIPS 2013, and ICLR and ICML 2020.

The home page compares ML figures from the first year in which every conference has them.

## Paper types and awards

- Oral and spotlight papers: schedule pages of NeurIPS 2017–2019 and ICLR 2018–2019 (oral only).
  ICML 2018 and 2019 gave every paper a talk, so their type stays "not recorded", as for all
  earlier editions.
- Awards: official pages for NeurIPS 2008–2019, ICML 2017–2019 and ICLR 2016, 2017 and 2019;
  Synced for ICLR 2018; Jeff Huang's best-paper list for ICML 1999–2016, which has gaps.

## Left out

- NeurIPS 2021 Datasets & Benchmarks: its site lists no institutions, and mixing 174 such papers
  into an edition with identified people would inflate its author and newcomer counts.
- Workshops.

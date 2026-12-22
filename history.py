"""Older editions of ICLR, ICML and NeurIPS from the public proceedings sites.

- NeurIPS 1987-2019: papers.nips.cc. Author institutions are listed from 2013.
- ICML 2013-2019: the PMLR bibliographies. ICML 1988-2012 and ICLR 2013-2019: ML Anthology
  (mlanthology.org). Neither lists institutions.

`python history.py` downloads what is missing into virtual/history/<conf>-<year>.json, one page
per second and host. It can be stopped and resumed. Past proceedings do not change, so a
complete edition is never downloaded again.
"""
from __future__ import annotations

import http.client
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from ml import VIRTUAL_DIR, _clean, _get, _text, attach_awards, parse_awards
from refs import norm

HISTORY_DIR = VIRTUAL_DIR / "history"
NIPS, ANTHOLOGY = "https://papers.nips.cc", "https://mlanthology.org"
PMLR = {2013: 28, 2014: 32, 2015: 37, 2016: 48, 2017: 70, 2018: 80, 2019: 97}
FIRST_WITH_INSTITUTIONS = 2013  # NeurIPS

# Edition id -> (conference, year), most recent first.
EDITIONS = {f"{y}.{c}": (c, y) for c, first in (("iclr", 2013), ("icml", 1988), ("neurips", 1987))
            for y in range(2019, first - 1, -1)}


# Where each edition's data comes from, as shown on the site.
def source(conf: str, year: int) -> str:
    if conf == "neurips":
        return "papers.nips.cc"
    return "proceedings.mlr.press" if conf == "icml" and year in PMLR else "mlanthology.org"


# Schedule pages that name the oral and spotlight papers; the other papers were posters. ICML
# 2018 and 2019 gave every paper a talk, and earlier editions have no such page.
TALKS = {**{f"{y}.neurips": ("Oral", "Spotlight") for y in (2017, 2018, 2019)},
         **{f"{y}.iclr": ("Oral",) for y in (2018, 2019)}}
AWARD_PAGES = ("2019.icml", "2019.neurips")

_JH = "https://jeffhuang.com/best_paper_awards/"
_NIPS_AWARDS = "https://neurips.cc/Conferences/{}/Awards"
_BEST, _HON = "Best Paper Award", "Honorable Mention"
_STUDENT, _OUT = "Outstanding Student Paper Award", "Outstanding Paper Award"
# Edition id -> (where the awards are listed, [(award, paper title)]). Test-of-time and
# demonstration awards are left out: they do not go to papers of the edition.
AWARDS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "2016.iclr": ("https://iclr.cc/archive/www/2016.html", [
        (_BEST, "Neural Programmer-Interpreters"),
        (_BEST, ("Deep Compression: Compressing Deep Neural Network with Pruning, Trained "
                 "Quantization and Huffman Coding"))]),
    "2017.iclr": ("https://iclr.cc/archive/www/doku.php%3Fid=iclr2017:schedule.html", [
        (_BEST, "Understanding deep learning requires rethinking generalization"),
        (_BEST, "Making Neural Programming Architectures Generalize via Recursion"),
        (_BEST, "Semi-supervised Knowledge Transfer for Deep Learning from Private Training Data")]),
    "2018.iclr": (("https://syncedreview.com/2018/04/16/iclr-2018s-best-papers-variant-adam-"
                   "spherical-cnns-and-meta-learning/"), [
        (_BEST, "On the Convergence of Adam and Beyond"),
        (_BEST, "Spherical CNNs"),
        (_BEST, ("Continuous Adaptation via Meta-Learning in Nonstationary and Competitive "
                 "Environments"))]),
    "2019.iclr": ("https://iclr.cc/Conferences/2019/Awards", [
        (_BEST, "Ordered Neurons: Integrating Tree Structures into Recurrent Neural Networks"),
        (_BEST, "The Lottery Ticket Hypothesis: Finding Sparse, Trainable Neural Networks")]),
    "1999.icml": (_JH, [(_BEST, "Least-Squares Temporal Difference Learning")]),
    "2005.icml": (_JH, [(_BEST, "A support vector method for multivariate performance measures")]),
    "2006.icml": (_JH, [(_BEST, "Trading convexity for scalability")]),
    "2007.icml": (_JH, [(_BEST, "Information-theoretic metric learning")]),
    "2008.icml": (_JH, [(_BEST, "SVM Optimization: Inverse Dependence on Training Set Size")]),
    "2009.icml": (_JH, [(_BEST, "Structure preserving embedding")]),
    "2010.icml": (_JH, [(_BEST, "Hilbert Space Embeddings of Hidden Markov Models")]),
    "2011.icml": (_JH, [
        (_BEST, "Computational Rationalization: The Inverse Equilibrium Problem")]),
    "2012.icml": (_JH, [
        (_BEST, "Bayesian Posterior Sampling via Stochastic Gradient Fisher Scoring")]),
    "2013.icml": (_JH, [
        (_BEST, "Fast Semidifferential-based Submodular Function Optimization"),
        (_BEST, "Vanishing Component Analysis")]),
    "2014.icml": (_JH, [
        (_BEST, ("Understanding the Limiting Factors of Topic Modeling via Posterior Contraction "
                 "Analysis"))]),
    "2015.icml": (_JH, [
        (_BEST, "Optimal and Adaptive Algorithms for Online Boosting"),
        (_BEST, "A Nearly-Linear Time Framework for Graph-Structured Sparsity")]),
    "2016.icml": (_JH, [
        (_BEST, "Dueling Network Architectures for Deep Reinforcement Learning"),
        (_BEST, "Pixel Recurrent Neural Networks"),
        (_BEST, "Ensuring Rapid Mixing and Low Bias for Asynchronous Gibbs Sampling")]),
    "2017.icml": ("https://icml.cc/Conferences/2017/Awards", [
        (_BEST, "Understanding Black-box Predictions via Influence Functions"),
        (_HON, "Lost Relatives of the Gumbel Trick"),
        (_HON, "Modular Multitask Reinforcement Learning with Policy Sketches"),
        (_HON, ("A Unified Maximum Likelihood Approach for Estimating Symmetric Properties of "
                "Discrete Distributions"))]),
    "2018.icml": ("https://icml.cc/Conferences/2018/Awards", [
        (_BEST, ("Obfuscated Gradients Give a False Sense of Security: Circumventing Defenses to "
                 "Adversarial Examples")),
        (_BEST, "Delayed Impact of Fair Machine Learning"),
        ("Best Paper Runner Up Award", "The Mechanics of n-Player Differentiable Games"),
        ("Best Paper Runner Up Award",
         "Near Optimal Frequent Directions for Sketching Dense and Sparse Matrices"),
        ("Best Paper Runner Up Award",
         "Fairness Without Demographics in Repeated Loss Minimization")]),
    "2008.neurips": (_NIPS_AWARDS.format(2008), [
        (_STUDENT, "Influence of Graph Construction on Graph-Based Clustering Measures"),
        (_STUDENT, "Inferring Rankings under Constrained Sensing"),
        (_HON, ("Stress, Noradrenaline, and Realistic Prediction of Mouse Behaviour Using "
                "Reinforcement Learning")),
        (_HON, ("On Computational Power and the Order-Chaos Phase Transition in Reservoir "
                "Computing"))]),
    "2009.neurips": (_NIPS_AWARDS.format(2009), [
        (_STUDENT, "An LP View of the M-Best MAP Problem"),
        (_STUDENT, "Fast Subtree Kernels on Graphs"),
        (_HON, "Reading Tea Leaves: How Humans Interpret Topic Models"),
        (_HON, "Multi-Label Prediction via Compressed Sensing"),
        (_HON, ("Kernel Choice and Classifiability for RKHS Embeddings of Probability "
                "Distributions"))]),
    "2010.neurips": (_NIPS_AWARDS.format(2010), [
        (_STUDENT, "Construction of dependent dirichlet Processes based on Poisson Processes"),
        (_STUDENT, "A Theory of Multiclass Boosting"),
        (_HON, "MAP estimation in Binary MRFs via Bipartite Multi-cuts"),
        (_HON, "The Multidimensional Wisdom of Crowds")]),
    "2011.neurips": (_NIPS_AWARDS.format(2011), [
        (_STUDENT, "Efficient Inference in Fully Connected CRFs with Gaussian Edge Potentials"),
        (_STUDENT, "Priors Over Recurrent Continuous Time Processes"),
        (_STUDENT, "Fast and Accurate K-means for Large Datasets"),
        (_HON, "Learning sparse representations of High dimensional data on large scale dictionaries"),
        (_HON, "The Manifold Tangent Classifier")]),
    "2012.neurips": (_NIPS_AWARDS.format(2012), [
        # Listed there under its submission title, "No voodoo here! Learning discrete ...".
        (_STUDENT, ("Structure estimation for discrete graphical models: Generalized covariance "
                    "matrices and their inverses")),
        (_STUDENT, "Discriminative Learning of Sum-Product Networks"),
        (_HON, "On the (Non-)existence of Convex, Calibrated Surrogate Losses for Ranking"),
        (_HON, ("Spectral Learning of General Weighted Automata via Constrained Matrix "
                "Completion"))]),
    "2013.neurips": (_NIPS_AWARDS.format(2013), [
        (_OUT, "A memory frontier for complex synapses"),
        (_OUT, ("Submodular Optimization with Submodular Cover and Submodular Knapsack "
                "Constraints")),
        (_OUT, "Scalable Influence Estimation in Continuous-Time Diffusion Networks")]),
    "2014.neurips": (_NIPS_AWARDS.format(2014), [
        (_OUT, ("Asymmetric LSH (ALSH) for Sublinear Time Maximum Inner Product Search (MIPS)")),
        (_OUT, "A* Sampling")]),
    "2015.neurips": (_NIPS_AWARDS.format(2015), [
        (_BEST, "Competitive Distribution Estimation: Why is Good-Turing Good"),
        (_BEST, "Fast Convergence of Regularized Learning in Games")]),
    "2016.neurips": (_NIPS_AWARDS.format(2016), [
        (_BEST, "Value Iteration Networks"),
        ("Best Student Paper Award", "Matrix Completion has No Spurious Local Minimum")]),
    "2017.neurips": (_NIPS_AWARDS.format(2017), [
        (_BEST, "Safe and Nested Subgame Solving for Imperfect-Information Games"),
        (_BEST, "Variance-based Regularization with Convex Objectives"),
        (_BEST, "A Linear-Time Kernel Goodness-of-Fit Test")]),
    "2018.neurips": (_NIPS_AWARDS.format(2018), [
        (_BEST, "Non-delusional Q-learning and Value-iteration"),
        (_BEST, "Optimal Algorithms for Non-Smooth Distributed Optimization in Networks"),
        (_BEST, ("Nearly Tight Sample Complexity Bounds for Learning Mixtures of Gaussians via "
                 "Sample Compression Schemes")),
        (_BEST, "Neural Ordinary Differential Equations")]),
}

PAUSE = 1.0               # seconds between requests to a host
RETRY_AFTER = (15, 60)    # waits before giving a failing page another try
SAVE_EVERY = 25
MIN_ABSTRACT = 60         # characters

INDEX_ENTRY = re.compile(r"<a\s([^>]*)>((?:(?!</a>).)*)</a>\s*<span class=\"?paper-authors(?:-inline)?"
                         r"\"?>(.*?)</span>", re.DOTALL)
ABSTRACT = re.compile(r"<h\d[^>]*>\s*Abstract\s*</h\d>(.*?)</p>", re.DOTALL)


def parse_index(page: str, base: str) -> list[dict]:
    """Papers of a proceedings page: title, authors (without institutions) and page URL."""
    out = []
    for attrs, title, authors in INDEX_ENTRY.findall(page):
        href = re.search(r"href=[\"']?([^\"'\s>]+)", attrs)
        if href:
            out.append({"title": _text(title),
                        "authors": [[n, None] for a in _text(authors).split(",") if (n := a.strip())],
                        "url": urljoin(base, href[1])})
    return out


def parse_abstract(page: str) -> str:
    m = ABSTRACT.search(page)
    return _text(m[1]) if m else ""


def parse_metadata(data: str) -> dict:
    """Abstract, awards and authors with institutions of a NeurIPS metadata file."""
    d = json.loads(data)
    award = d.get("award") or []
    return {"abstract": _clean(d.get("abstract")),
            "award": [award] if isinstance(award, str) else list(award),
            "authors": [[name, _clean(a.get("institution")) or None] for a in d["authors"]
                        if (name := _clean(f"{a.get('given_name') or ''} {a.get('family_name') or ''}"))]}


def parse_bib(bib: str) -> list[dict]:
    """Papers of a PMLR bibliography."""
    def field(entry: str, name: str) -> str:
        m = re.search(rf"^\s*{name}\s*=\s*\{{(.*?)\}}\s*(?:,\s*$|\}}\s*\Z)", entry,
                      re.DOTALL | re.MULTILINE)
        return _clean(re.sub(r"[{}]", "", m[1])) if m else ""

    out = []
    for entry in re.split(r"@InProceedings", bib, flags=re.IGNORECASE)[1:]:
        entry = entry.strip()
        authors = []
        for a in field(entry, "author").split(" and "):
            last, _, first = a.partition(",")
            if name := f"{first.strip()} {last.strip()}".strip():
                authors.append([name, None])
        out.append({"title": field(entry, "title"), "authors": authors, "award": [],
                    "abstract": field(entry, "abstract"), "url": field(entry, "url")})
    return out


_last_request: dict[str, float] = {}


def _fetch(url: str) -> str | None:
    """A page, at most one per PAUSE and host; None when it does not exist."""
    host = urlsplit(url).netloc
    for wait in (*RETRY_AFTER, None):
        time.sleep(max(0.0, _last_request.get(host, 0.0) + PAUSE - time.monotonic()))
        try:
            return _get(url).decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as exc:
            if "HTTP 404" in str(exc):
                return None
            if wait is None:
                # Not worth insisting: the server may be down or may not want more requests.
                raise RuntimeError(f"cannot download {url}: {exc}; run again to resume") from exc
            time.sleep(wait)
        finally:
            _last_request[host] = time.monotonic()
    return None


def _write(path: Path, papers: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(papers, ensure_ascii=False), encoding="utf-8")
    _replace(tmp, path)


def _replace(src: Path, dst: Path) -> None:
    """Path.replace, waiting for a program that has `dst` open (Windows refuses otherwise)."""
    for wait in (0.5, 2, 10, 30):
        try:
            src.replace(dst)
            return
        except PermissionError:
            time.sleep(wait)
    src.replace(dst)


def download(conf: str, year: int) -> None:
    """Download one edition, continuing a partial download."""
    path = HISTORY_DIR / f"{conf}-{year}.json"
    if path.exists():
        return
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    if conf == "icml" and year in PMLR:
        url = f"https://proceedings.mlr.press/v{PMLR[year]}/assets/bib/bibliography.bib"
        papers = parse_bib(_fetch(url) or "")
        if not papers:
            raise RuntimeError(f"no papers at {url}")
        _write(path, papers)
        return

    part = path.with_suffix(".part.json")
    if part.exists():
        papers = json.loads(part.read_text(encoding="utf-8"))
    else:
        base = NIPS if conf == "neurips" else ANTHOLOGY
        url = f"{NIPS}/paper_files/paper/{year}" if conf == "neurips" else f"{ANTHOLOGY}/{conf}/{year}/"
        papers = parse_index(_fetch(url) or "", base)
        if not papers:
            raise RuntimeError(f"no papers at {url}")
    todo = [p for p in papers if "abstract" not in p]
    try:
        for i, p in enumerate(todo):
            if conf == "neurips" and year >= FIRST_WITH_INSTITUTIONS:
                url = (p["url"].replace("/hash/", "/file/").replace("-Abstract", "-Metadata")
                       .replace(".html", ".json"))
                page = _fetch(url)
                details = parse_metadata(page) if page else {"abstract": "", "award": []}
                if not details.get("authors"):
                    details["authors"] = p["authors"]  # as in the index, without institutions
                p.update(details)
            else:
                p.update(abstract=parse_abstract(_fetch(p["url"]) or ""), award=[])
            if i % SAVE_EVERY == SAVE_EVERY - 1:
                _write(part, papers)
        if conf == "neurips":
            add_missing_authors(papers, year)
    finally:
        _write(part, papers)
    _replace(part, path)


def add_missing_authors(papers: list[dict], year: int) -> None:
    """Fill in NeurIPS papers whose own site lists no authors (one a year in 2016-2019)."""
    if missing := [p for p in papers if not p["authors"]]:
        index = parse_index(_fetch(f"{ANTHOLOGY}/neurips/{year}/") or "", ANTHOLOGY)
        authors = {norm(p["title"]): p["authors"] for p in index}
        for p in missing:
            p["authors"] = authors.get(norm(p["title"]), [])


def load(conf: str, year: int) -> list[dict]:
    return json.loads((HISTORY_DIR / f"{conf}-{year}.json").read_text(encoding="utf-8"))


def _pages() -> list[tuple[Path, str]]:
    """(cache file, URL) of the talk and award pages."""
    out = []
    for vol, kinds in TALKS.items():
        conf, year = EDITIONS[vol]
        out += [(HISTORY_DIR / f"{conf}-{year}-{k.lower()}.html",
                 f"https://{conf}.cc/Conferences/{year}/Schedule?type={k}") for k in kinds]
    for vol in AWARD_PAGES:
        conf, year = EDITIONS[vol]
        out.append((HISTORY_DIR / f"{conf}-{year}-awards.html",
                    f"https://{conf}.cc/virtual/{year}/awards_detail"))
    return out


def download_pages() -> None:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    for path, url in _pages():
        if not path.exists():
            page = _fetch(url)
            if not page or "Successful Page Load" not in page:
                raise RuntimeError(f"unexpected content at {url}")
            path.write_text(page, encoding="utf-8")


def parse_titles(page: str) -> set[str]:
    """Normalised titles of the papers on a schedule page."""
    return {norm(_text(t)) for t in re.findall(r'<div class="maincardBody">(.*?)</div>', page, re.DOTALL)}


def to_papers(raw: list[dict], talks: dict[str, set[str]]) -> list[dict]:
    """Papers in the shape of ml.select_papers. `talks` maps a paper type to its titles; without
    it the type of every paper is unspecified. Entries without authors (prefaces) are dropped."""
    out = []
    for i, p in enumerate(raw):
        if not p["authors"]:
            continue
        t = norm(p["title"])
        track = next((k for k, titles in talks.items() if t in titles),
                     "poster" if talks else "unspecified")
        # Shorter texts are placeholders ("Abstract Unavailable") or scraps of the paper.
        abstract = p["abstract"] if len(p["abstract"]) >= MIN_ABSTRACT else ""
        out.append({"id": i, "title": p["title"], "aliases": {t}, "abstract": abstract,
                    "url": p["url"], "track": track, "award": list(p["award"]),
                    "authors": [(name, inst, None) for name, inst in p["authors"]]})
    return out


def sources() -> list[Path]:
    """Every file the older editions are built from; all must have been downloaded."""
    paths = [HISTORY_DIR / f"{c}-{y}.json" for c, y in EDITIONS.values()] + [p for p, _ in _pages()]
    if missing := [p.name for p in paths if not p.exists()]:
        raise RuntimeError(f"{len(missing)} older ML files missing ({missing[0]}, ...): "
                           "run python history.py (it takes hours, and can be resumed)")
    return paths


def load_editions() -> dict[str, tuple[str, int, list[dict]]]:
    """Edition id -> (conference, year, papers) of every older edition."""
    out = {}
    for vol, (conf, year) in EDITIONS.items():
        stem = HISTORY_DIR / f"{conf}-{year}"
        talks = {k.lower(): parse_titles(Path(f"{stem}-{k.lower()}.html").read_text(encoding="utf-8"))
                 for k in TALKS.get(vol, ())}
        papers = to_papers(load(conf, year), talks)
        awards = list(AWARDS[vol][1]) if vol in AWARDS else []
        if vol in AWARD_PAGES:
            awards += parse_awards(Path(f"{stem}-awards.html").read_text(encoding="utf-8"))
        for name, title in attach_awards(papers, awards):
            print(f"{vol}: no paper for award {name!r}: {title}", file=sys.stderr)
        out[vol] = (conf, year, papers)
    return out


def main() -> None:
    wanted = sys.argv[1:] or list(EDITIONS)
    download_pages()
    for vol, (conf, year) in EDITIONS.items():
        if vol in wanted or conf in wanted:
            download(conf, year)
            print(f"{vol}: {len(load(conf, year))} papers", flush=True)


if __name__ == "__main__":
    main()

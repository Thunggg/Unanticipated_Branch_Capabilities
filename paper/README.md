# Minting Capabilities for Unanticipated Branches in Computer-Use Agents

Complete anonymous USENIX Security LaTeX manuscript source with verified results from **28,863 / 28,863 validated trials** across 270 tasks (STEER-Bench, WebArena, OSWorld subset).

## Structure
- `main.tex` — Master LaTeX file (`usenix.sty`, `plainurl` numeric bibliography, USENIX Security 2-column format).
- `sections/` — All 13 manuscript sections (`abstract`, `introduction`, `background`, `threat_model`, `gap_study`, `method`, `implementation`, `experiments`, `discussion`, `related_work`, `conclusion`, `ethics`, `open_science`).
- `figures/` — All 7 editable TikZ / PGFPlots `.tex` figure sources (`tikz_styles.tex`, `fig_overview.tex`, `fig_threat_model.tex`, `fig_gap_evidence.tex`, `fig_pipeline.tex`, `fig_experimental_setup.tex`, `pgfplots_results.tex`), plotting live CSVs from `results/`.
- `appendix/` — Technical appendices (`implementation_details.tex`, `additional_experiments.tex`, `literature.tex`).
- `results/` — Frozen preregistration digests (`prereg.json`, `adapters.csv`, `status.json`), generated LaTeX result rows, plot CSVs, and stratified breakdowns (`strata.csv`, `table_metrics.csv`, `cohort_status.csv`).
- `references_verified.bib` — 61 verified BibTeX references (100% cited).

## Compilation
Upload this ZIP directly to Overleaf (Compiler: `pdfLaTeX`, TeX Live 2023+, Main document: `paper/main.tex` or unpack `paper/` as root), or build locally:

```console
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

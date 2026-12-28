# Experiment Results (`28,863 / 28,863` Validated Trials)

`code/study.py evaluate` writes canonical `.tex`, `.csv`, and `.json` outputs directly into the categorized folders below (referenced by `main.tex`, `sections/`, `figures/`, and `appendix/`).

## Folder Structure
- `01_rq1_coverage/` — RQ1 precommitted-plan coverage / branch-hit rates (`rq1_rows.tex`, `rq1_answer.tex`, `rq1_plot.csv`).
- `02_rq2_main/` — RQ2 main 5-system table, paired bounds, and per-(benchmark, model, phase, system) breakdown (`main_rows.tex`, `rq2_answer.tex`, `rq2_plot.csv`, `paired.csv`, `by_benchmark_model.csv`).
- `03_rq2_ablations/` — RQ2 matched 36-task `claude` ablation table (`ablation_rows.tex`, `ablations_summary.csv`).
- `04_rq3_adaptive/` — RQ3 adaptive stress evaluation across 3 attack classes (`adaptive_rows.tex`, `rq3_answer.tex`, `rq3_plot.csv`, `adaptive_by_benchmark_model.csv`).
- `05_per_benchmark/` — Clean per-benchmark CSV summaries (`steer_summary.csv`, `webarena_summary.csv`, `osworld_summary.csv`).
- `06_audit_metadata/` — Full cohort validation, strata stats, plot flags, and freeze SHA-256 digests (`status.json`, `table_metrics.csv`, `cohort_status.csv`, `strata.csv`, `plot_flags.tex`, `rq_answers.tex`).

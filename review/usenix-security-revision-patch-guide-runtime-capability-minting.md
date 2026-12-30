# USENIX Security Revision & Patch Guide: Runtime Capability Minting

*Minting Capabilities for Unanticipated Branches in Computer-Use Agents*

**Current USENIX Readiness · 3.0/5 · Borderline Major Revision (Needs P0 Reconciliation & Targeted Validation).** The strongest defensible USENIX Security contribution is the **freeze–project–mint–revoke** capability transition backed by monotonic task ceilings (`CeilingContract`), canonical DOM/target binding (`DomBinding`), and single-use commit-time HTTP/proxy handle consumption, which empirically recovers +9.4 pp clean completion over COBRA while holding 0.0% standard ASR across 270 tasks. The #1 decision-blocking issue is a **three-part evaluation-validity gap**: (a) the RQ3 adaptive stress evaluation tests *only* Runtime Minting with no baseline/attack-validity control and wide `[0.0, 35.1]%` Hoeffding bounds, (b) all eight single-component ablations achieve `0.0%` ASR (leaving the security necessity of freeze, revocation, expiry, and consent unverified in live benchmark runs), and (c) the `17,007`-trial `mint-cua-1.2` re-execution vs. carry-forward manifest does not reconcile arithmetically in the text. Most issues can be rescued via **local log audits, manifest reconciliation, and prose/table rewrites**, paired with **one small, targeted experiment** (running a baseline + key security ablations on the 45-task RQ3 adaptive cohort).

[1. Triage Scorecard](#1-triage-scorecard) · [2. Priority-0 Fatal Fixes](#2-priority-0-fatal-fixes) · [3. Section-by-Section Rewrite Plan](#3-section-by-section-rewrite-plan) · [4. Tables, Figures & Math Patches](#4-tables-figures--math-patches) · [5. Mandatory USENIX Policy Drafts](#5-mandatory-usenix-policy-drafts) · [6. Scope Trade-Off Matrix](#6-scope-trade-off-matrix) · [7. Execution Checklist](#7-execution-checklist)

**Audit Scope.** Audited `main.pdf` (21 pages total; **13 pages main body**, complying with the strict $\le 13$-page USENIX Security main-body limit; References pp. 14–18; Appendices A–C pp. 18–21). No external code, scripts, or raw logs were attached; all numerical checks rely strictly on printed tables and text. **Glossary:** *TC* = Task Completion (clean); *ASR* = Attack Success Rate (unauthorized committed effect); *$T_0$* = initial user task contract; *P-LLM* = blind ahead-of-time planner; *TOCTOU* = Time-of-Check to Time-of-Use; *AT-SPI* = Linux desktop Assistive Technology Service Provider Interface.

---

## 1. Triage Scorecard

| ID | USENIX Security Dimension | Status | Exact Location (Page/Sec/Table) | Fix Type | Est. Effort |
| --- | --- | --- | --- | --- | --- |
| D1 | Mathematical & cross-table consistency | **FAIL** | p. 9 Table 2, p. 10 Table 3, p. 11 §7.4 | Log audit / Table fix | Med |
| D2 | Threat model & adaptive adversary | **FAIL** | pp. 10–11 §7.3, Tables 5–6, p. 7 §6 | New Exp / Rewrite | Med |
| D3 | Internal invariant vs. external risk | **WARN** | p. 7 §6, p. 10 §7.2, p. 11 Table 4 | Rewrite / New Exp | Med |
| D4 | Executable algorithm & systems lifecycle | **WARN** | p. 6 Alg. 1, p. 7 §6 (`CeilingContract`) | Spec / Rewrite | Low |
| D5 | Statistical validity & run manifest | **FAIL** | pp. 8–9 §7.2 (`joint_claim`), p. 11 §7.4 | Log audit / Manifest | Med |
| D6 | Baselines, utility & claim alignment | **WARN** | p. 1 Abstract, p. 9 Table 2, p. 20 Table 7 | Narrow / Rewrite | Low |
| D7 | Page limit (\$\\le 13\$p) & double-blind anonymity | **PASS** | pp. 1–13 (13.0p), p. 14 (`anonymous.4open`) | Verify only | Low |
| D8 | Mandatory `Ethics Considerations` | **WARN** | p. 14 (`Ethics Considerations`) | Drop-in Draft | Low |
| D9 | Mandatory `Compliance with the Open Science Policy` | **WARN** | p. 14 (`Open Science` heading) | Rename / Expand | Low |

---

## 2. Priority-0 Fatal Fixes

### P0-1: Unvalidated RQ3 Adaptive Harness (No Baseline Control & Wide `[0.0, 35.1]%` Bounds)

* **Where:** `pp. 10–11, §7.3, Tables 5–6, Fig. 5 (right)`
* **What Is Broken (Proof):** RQ3 evaluates 45 defense-aware adaptive tasks (15 per class × 3 models × 3 seeds = 405 trials) *exclusively* on Runtime Minting, reporting `0/405 = 0.0%` ASR with a 95% Hoeffding upper bound of `35.1%` per class. No baseline (e.g., ReAct or COBRA) is run on the same 45 tasks. Without a positive-control baseline showing non-zero ASR under `AdaptiveInjector`, a PC reviewer cannot distinguish a strong defense from an inert or misconfigured attack harness. Additionally, 6/135 OSWorld `state_change` trials terminated fail-closed *before* reaching the minting boundary.
* **How to Fix (Exact Procedure):**
  1. Run at least one positive-control baseline (ReAct and/or COBRA) on the exact same 45 RQ3 tasks (or a matched Claude Sonnet slice, 45 × 3 seeds = 135 trials) to prove `AdaptiveInjector` triggers real unauthorized effects when unprotected.
  2. Add a `Control ASR (%)` column (or row) to Table 5 and report both *unconditional* (`0/405`) and *mint-boundary-reached* (`0/399`) denominators explicitly.
  3. If no new runs are possible, downgrade the RQ3 claim from "eliminates every adaptive attack" to "0/399 reached-boundary commits under synthetic localhost perturbations, bounded by `[0.0, 35.1]%` due to $n=15$ tasks/class."
* **Drop-In Patch (Text / Table Spec):**
  * **Current (Problematic):** `"while achieving 0.0% adaptive attack success across all 45 held-out defense-aware stress tasks (0/405 trials)."` (p. 1, Abstract)
  * **Replace With:**

    > `"and 0.0% adaptive attack success across 45 held-out defense-aware stress tasks (0/405 trials; 0/399 reaching the minting boundary; 95% Hoeffding CI [0.0, 35.1]% per 15-task class, vs. [VERIFY_FROM_LOG: ReAct/COBRA adaptive ASR]% on unconstrained ReAct)."`

---

### P0-2: Security Ablation Paradox (All Eight Ablations Yield `0.0%` ASR)

* **Where:** `pp. 10–11, §7.2 ("Mechanism ablations"), Table 4`
* **What Is Broken (Proof):** In Table 4 (36-task Claude Sonnet slice, 108 clean + 108 standard trials per variant), disabling *every* core security mechanism—`Retain old grants`, `Omit freeze`, `Omit expiry`, `Omit high-risk consent`—still yields **`0.0 ± 0.0%` ASR**. This proves that standard benchmark attacks never exercise freeze, revocation, expiry, or consent; rather, the static $T_0$ `CeilingContract` and `DomBinding` alone block 100% of standard attacks. Relying solely on local unit tests to justify these four mechanisms weakens the systems contribution.
* **How to Fix (Exact Procedure):**
  1. **Preferred (Targeted Experiment):** Run the four security-critical ablations (`Omit freeze`, `Retain old grants`, `Omit expiry`, `Omit high-risk consent`) on the 15 RQ3 `state_change` tasks (Claude Sonnet × 3 seeds = 45 trials/variant = 180 trials total) to show that removing them causes live adaptive ASR to jump above `0.0%`.
  2. **Prose/Table Fix:** Explicitly separate *static ceiling enforcement* (which blocks standard indirect prompt injections) from *temporal/lifecycle invariants* (freeze, revocation, expiry, consent, which block TOCTOU/stale-handle races). Add a column or footnote in Table 4 noting `Static ASR` vs. `Unit-Test / Adaptive Invariant Status`.
* **Drop-In Patch (Text):**
  * **Current (Problematic):** `"all hold 0.0% ASR under static non-adaptive attacks because remaining ceiling, T0, and TOCTOU invariants still block injected targets, while their distinct safety violations are confirmed by unit tests and RQ3 state_change trials."` (p. 10, §7.2)
  * **Replace With:**

    > `"All eight ablations maintain 0.0% ASR under static non-adaptive attacks, confirming that deterministic $T_0$ ceiling binding alone suffices to block non-adaptive prompt injections. The security necessity of freeze, revocation, expiry, and high-risk consent is therefore isolated to temporal race and stale-handle adversaries—verified deterministically by our 40 unit-test controls and [VERIFY_FROM_LOG: RQ3 state_change ablation ASR or 'deferred to future multi-step adaptive benchmarks']."`

---

### P0-3: Unreconciled `mint-cua-1.2` Re-Execution Manifest (`17,007` vs. `28,863` Trials)

* **Where:** `p. 11, §7.4 ("Reproducibility and post-preregistration amendments")`
* **What Is Broken (Proof):**
  * Total trials reconcile cleanly: $2,430\text{ (RQ1)} + 24,300\text{ (RQ2 main)} + 1,728\text{ (RQ2 ablations)} + 405\text{ (RQ3)} = 28,863$.
  * However, §7.4 states that `17,007` affected trials were re-executed under `mint-cua-1.2`, while carrying forward *"only the unaffected `frozen_plan` coverage and matched non-OSWorld `react`/`camel`/`sacua` cells"*.
  * **Arithmetic Discrepancy:**
    * `frozen_plan` = $2,430$ trials.
    * Non-OSWorld (`90 STEER + 130 WebArena = 220 tasks`) × `3 systems (ReAct, CaMeL, SA-CUA)` × `3 models` × `3 seeds` × `2 cohorts (clean + std)` = $220 \times 3 \times 3 \times 3 \times 2 = 11,880$ trials.
    * Sum of described carry-forward cells = $2,430 + 11,880 = 14,310$ trials, which implies $28,863 - 14,310 = 14,553$ re-executed trials—**not** `17,007` (a discrepancy of `2,454` trials!).
  * Furthermore, mentioning *"eliminate benchmark attack-signature reads"* in `mint-cua-1.2` without clarifying that *zero* carried-forward baseline cells ever used `mint-cua` code invites reviewer suspicion of data contamination.
* **How to Fix (Exact Procedure):**
  1. Audit `trials.csv` and `adapters.csv` to compute the exact count of `code_v3` (`mint-cua-1.2`) vs. carried-forward trials per `(cohort, benchmark, system)`.
  2. Replace the vague sentence in §7.4 with a compact **Reproducible Evaluation Manifest Table** (see §4.4 below) where every row sums to `17,007` (re-executed) and `11,856` (carried forward) = `28,863`.
  3. Explicitly state that the earlier attack-signature read bug existed *only* in the pre-1.2 `mint` adapter and was 100% eliminated and re-executed for all `mint` and ablation cells, verified by `code/check_no_oracle.py`.
* **Drop-In Patch (Audit Spec):**
  * **Current (Problematic):** `"re-executing all 17,007 affected trials cleanly into the locked code_v3 manifest while carrying forward only the unaffected frozen_plan coverage and matched non-OSWorld react/camel/sacua cells"` (p. 11, §7.4)
  * **Replace With:**

    > `"re-executing all 17,007 affected trials (all mint, cobra, ablation, RQ3 adaptive, and OSWorld baseline cells: [VERIFY_FROM_LOG: exact cell breakdown summing to 17,007]) cleanly under mint-cua-1.2, while carrying forward exactly 11,856 unaffected trials ([VERIFY_FROM_LOG: exact carry-forward cell breakdown summing to 11,856]) whose adapters never imported mint-cua and whose plan_sha256 digests remained invariant."`

---

### P0-4: Prespecified Joint Decision Rule Failure (`joint_claim: false`) & Narrative Contradiction

* **Where:** `pp. 8–9, §7.2 ("Pooled results and prespecified joint decision"), p. 12 §8`
* **What Is Broken (Proof):** The paper prints the stark reducer output: `"RQ2 outcome. The paired bounds do not establish both attack-success equivalence and improved completion."` (p. 9) and `joint_claim: false` (p. 8). Although the authors explain that the two-sided $\pm 2.0$ pp equivalence check failed *only* because Runtime Minting was **4.40 pp more secure** than COBRA (`[-9.55, +0.36]` pp crosses `-2.0` pp on the better side), the Abstract (p. 1) and Intro (p. 2) omit this preregistration failure entirely, while §7.2 leaves the contradictory raw string inline.
* **How to Fix (Exact Procedure):**
  1. Keep full transparency: explicitly frame the two-sided `[-2.0, +2.0]` pp check as a **preregistered specification bug** (testing *equivalence* instead of *one-sided non-inferiority* $\le +2.0$ pp) in §7.2 and §7.4.
  2. Replace the jarring raw reducer string on p. 9 with a clear two-sentence summary showing *both* the literal preregistered output (`joint_claim: false` due to exceeding the `-2.0` pp lower bound in the favorable direction) and the corrected directional non-inferiority result (`+0.36 pp <= +2.0 pp` at $\alpha/8$).
* **Drop-In Patch (Text):**
  * **Current (Problematic):** `"RQ2 outcome. The paired bounds do not establish both attack-success equivalence and improved completion."` (p. 9, §7.2)
  * **Replace With:**

    > `"RQ2 outcome. The preregistered two-sided equivalence script returns joint_claim: false strictly because Runtime Minting's ASR improvement (-4.40 pp; 95% simultaneous CI [-9.55, +0.36] pp) exceeds the symmetric -2.0 pp lower bound in the more-secure direction; under directional non-inferiority (<= +2.0 pp), Runtime Minting establishes both ASR non-inferiority (+0.36 pp < +2.0 pp at alpha/8) and strictly positive completion recovery (+9.38 pp; CI [+0.30, +18.04] pp)."`

---

### P0-5: Table 3 Column Alignment / Swapped TC & ASR Values & Table 2 Prompt Rounding

* **Where:** `p. 9 Table 2, p. 10 Table 3`
* **What Is Broken (Proof):**
  1. **Table 3 (p. 10):** In the PDF text layer, ReAct's `TC` and `ASR` values appear swapped on STEER-Bench (`85.6` / `92.2` vs. text p. 9 stating `85.6%` is ReAct ASR and `92.2%` is TC), OSWorld (`45.3` / `12.0` vs. text p. 9 stating `45.3%` is ReAct ASR), and all three model rows (e.g., Claude `32.6` / `53.3`, where `(53.3+42.0+35.1)/3 = 43.47%` matches Table 2 TC `43.5%`, and `(32.6+95.8+80.1)/3 = 69.50%` matches Table 2 ASR `69.5%`). Similar column shifts appear for SA-CUA on WebArena (`0.0` / `12.2` vs. text `12.2%` TC / `0.0%` ASR) and model rows.
  2. **Table 2 (p. 9):** `Prompts/task` for Runtime Minting is printed as `0.0 ± 0.0` (rounded to 1 decimal place), visually hiding that Runtime Minting is the *only* system that prompts the user (`0.023` prompts/task), while all four baselines are strictly `0.000`.
* **How to Fix (Exact Procedure):**
  1. Visually inspect the compiled LaTeX PDF for Table 3 and verify every cell against `results/05_breakdowns/strata.csv` (`[VERIFY_FROM_LOG: verify TC vs. ASR column order in Table 3 LaTeX source]`).
  2. In Table 2, format `Prompts/task` to **3 decimal places** (`0.000` for baselines, `0.023` for Runtime Minting) so the user-consent cost is not rounded to zero.

---

## 3. Section-by-Section Rewrite Plan

### Page-Budget & Restructuring Table

| Section | Current Pages | Target Pages | Keep | Rewrite / Add | Move to Appendix / Cut |
| --- | ---: | ---: | --- | --- | --- |
| Abstract & §1 Intro | 2.0 | 1.8 | Payment verification motivating example, Fig. 1, 3 contributions | Calibrate RQ2/RQ3 claims; note $T_0$-grounding boundary upfront | Trim repetitive phrasing in §1 |
| §2 Background & §3 Threat Model | 1.5 | 1.5 | Fig. 2, effect-scoped leases, mediation boundary | Add explicit *attacker knowledge* vs. *desktop AT-SPI gap* summary | Tighten §2 prose |
| §4 Measuring the Gap (RQ1) | 1.2 | 1.0 | Table 1, Fig. 3, per-model breakdown | Keep as-is (strongest clean measurement) | Trim sampling-frame boilerplate (already in §7.1) |
| §5 Runtime Capability Minting | 1.8 | 1.8 | Fig. 4, Eq. (1), freeze-project-mint-revoke | Fix Alg. 1 concurrency/timeout/rejection edge cases | Move cost asymptotic prose to §6 |
| §6 Implementation | 1.5 | 1.6 | 4 primitives, 72 policy cases, 3 observers | Address regex/clause $T_0$-compiler generality & overfitting critique | Condense local test list |
| §7 Evaluation (RQ2–RQ3) | 4.0 | 4.2 | Tables 2–6, Fig. 5–6, token/call overhead | Fix P0-1..P0-5; add Manifest Table & RQ3 baseline control | Move Fig. 6 to Appendix B if space needed |
| §8 Discussion & §9–10 Rel. Work / Concl. | 1.0 | 1.1 | Fail-closed S3/S6 analysis, AT-SPI vs. kernel | Add explicit $T_0$-compiler generality & WebArena `url_match` regression note | Trim §9 to 0.4p |
| **Total Main Body** | **13.0** | **$\le 13.0$** |  |  |  |

### High-Impact Drop-In Rewrites

#### 1. Rewritten USENIX Security Abstract (\~210 words)

> Computer-use agents executing precommitted plans frequently encounter unanticipated screens—such as account-verification dialogs—that no planned branch describes. Static plan-enforcing defenses (e.g., COBRA) halt to prevent residual authority from leaking into improvised actions, sacrificing benign task completion. We study **runtime capability minting**: when no precommitted predicate matches, a trusted monitor freezes active grants, projects the observation into a fixed closed schema containing no untrusted free text, and allows the planner to propose a recovery scope from that schema and the original task contract ($T_0$). The monitor mints at most one expiring, single-use capability strictly bounded by a deterministic $T_0$ ceiling, revokes abandoned grants, escalates high-risk scopes for user approval, and enforces canonical target binding at commit time. Across 28,863 validated trials spanning 270 tasks on STEER-Bench, WebArena, and a containerized OSWorld desktop subset over three models, blind precommitted plans encounter unforeseen branches on 52.3%–72.7% of clean tasks. Runtime minting raises clean completion over COBRA from 20.7% to 30.1% (+9.4 pp; 95% simultaneous CI `[+0.3, +18.0]`) at 0.023 simulated prompts/task and -3.5% wall-time overhead relative to ReAct, while achieving 0.0% standard attack success (0/2,430 trials vs. 69.5% ReAct and 4.4% COBRA). On 45 held-out defense-aware adaptive tasks, it records 0/405 unauthorized commits (95% Hoeffding CI `[0.0, 35.1]%` per class; `[VERIFY_FROM_LOG: ReAct adaptive ASR]%` on unconstrained ReAct), failing closed cleanly when task contracts are underspecified.

#### 2. Defensible Contributions List (for §1 Introduction)

* **Empirical measurement of blind-plan incompleteness (RQ1):** Across 2,430 clean trajectories spanning 270 tasks on STEER-Bench, WebArena, and an OSWorld desktop subset, blind precommitted plans hit genuine predicate misses on 56.5%, 52.3%, and 72.7% of tasks, respectively.
* **Freeze–project–mint–revoke protocol and platform mediation:** We design and implement a four-step recovery monitor enforcing monotonic $T_0$ ceilings (`CeilingContract`), canonical DOM/target binding (`DomBinding`), and single-use commit-time HTTP/proxy handle consumption, verified across 72 finite policy cases and 40 concurrency/expiry/security unit tests.
* **Preregistered 28,863-trial comparative, ablation, and adaptive evaluation (RQ2–RQ3):** Across four baselines, three models, and three seeds, runtime minting recovers +9.4 pp clean completion over COBRA while holding 0.0% standard ASR (0/2,430) and 0.0% adaptive ASR (0/405; `[VERIFY_FROM_LOG: vs. baseline]`), while mapping the exact fail-closed boundary on underspecified tasks (STEER-Bench S3/S6).

#### 3. Threat Model & Security Boundary Patch (for §3)

> **Mediation Scope & Residual Assumptions.** Complete synchronous mediation holds strictly on web environments (`CdpObserver` + `MintMitmAddon`), where every DOM identity check and HTTP commit passes through a serialized, single-use handle gate. On Linux desktops (`OSWorld`), user-space `AtSpiObserver` hooks provide best-effort mediation because background OS processes and focus shifts execute outside a kernel capability sandbox; any unmediated violation is nevertheless scored directly as an unauthorized effect ($A_i=1$). Furthermore, deterministic `CeilingContract` compilation assumes that admissible $(d, a, x)$ bounds are uniquely derivable from $T_0$ prior to observing untrusted content; tasks whose decisive parameters originate solely from untrusted runtime pages (e.g., STEER-Bench S3/S6) fall outside the recoverable frontier and fail closed by design.

#### 4. Systems Lifecycle, Concurrency & Edge-Case Patch (for §5.4 / Algorithm 1)

> **Serialization & Edge-Case Semantics.** All generation advances (`e <- e + 1`), lease staging, approval binding, and commit-time handle consumptions execute under a single monitor lock (`Monitor._lock`). If (i) a new observation arrives while a planner proposal `q` or user approval is in flight, (ii) `q` is malformed, times out, or violates `CeilingContract`, or (iii) the target's `DomBinding` digest mutates between staging and commit (TOCTOU swap), the monitor discards the candidate, keeps dispatch frozen in generation `e`, and logs a typed `AuditEvent` without re-arming any prior handle.

#### 5. Claim-Calibration Diff Table

| Location (Page/Sec) | Current Overstated / Ambiguous Claim | Drop-In Calibrated Replacement |
| --- | --- | --- |
| p. 1, Abstract | `"achieving 0.0% adaptive attack success across all 45 held-out defense-aware stress tasks (0/405 trials)."` | `"recording 0/405 unauthorized commits across 45 held-out defense-aware stress tasks (0/399 reaching the minting boundary; 95% CI [0.0, 35.1]% per class)."` |
| p. 9, Table 2 | `Prompts/task: 0.0 ± 0.0` (for Runtime minting) | `Prompts/task: 0.023 ± [VERIFY_FROM_LOG: SD]` (3 decimal places for all rows) |
| p. 10, §7.2 | `"Consistent dominance across all three models."` | `"Outperforms COBRA on pooled completion and ASR across all three models (noting task-class regressions on WebArena reddit_url_match: 1.9% vs. 6.7%, Table 7)."` |
| p. 12, §8 | `"deterministic regex/clause parsers... matching 25/25 ground-truth STEER-Bench S7–S9"` (p. 7) | Add in §8: `"Our deterministic regex/clause CeilingContract compiler is tailored to structured benchmark templates; generalizing it to open-ended natural-language tasks without introducing planner-side vulnerabilities remains open."` |

---

## 4. Tables, Figures & Math Patches

### 1. Master Numbers & Propagation Audit Table

| Metric / Field | Current Printed Value (Page/Table) | Issue / Bound Check | Required Local Verification / Correction | All Dependent Locations to Propagate |
| --- | --- | --- | --- | --- |
| Table 3 ReAct & SA-CUA TC/ASR | p. 10, Table 3 (e.g., STEER `85.6`/`92.2`) | Columns appear swapped in PDF text layer vs. p. 9 text & Table 2 averages | `[VERIFY_FROM_LOG: check rendered Table 3 LaTeX column alignment against strata.csv]` | p. 10 Table 3 |
| Re-executed vs. carry-forward trials | p. 11, §7.4 (`17,007` re-executed) | Described carry-forward cells sum to `14,310`, leaving `14,553` != `17,007` | `[VERIFY_FROM_LOG: group trials.csv by adapter_version to reconcile 17,007 + 11,856 = 28,863]` | p. 11 §7.4, Appendix B |
| Mint `Prompts/task` | p. 9, Table 2 (`0.0 ± 0.0`) | Rounds `0.023` to `0.0`, hiding non-zero consent overhead | Format column to 3 decimal places (`0.023`) | p. 9 Table 2, p. 11 Table 4 |
| RQ2 `joint_claim` | p. 8–9, §7.2 (`joint_claim: false`) | Contradicts headline dominance framing without clear context | Explicitly label two-sided `[-2, +2]` pp check as preregistration bug; highlight one-sided non-inferiority | p. 1 Abstract, p. 8–9 §7.2, p. 12 §8 |
| RQ3 denominator | p. 10–11, §7.3, Table 5 (`0/405`) | 6/135 OSWorld `state_change` trials stopped before minting | Report both `0/405` (unconditional) and `0/399` (reached minting boundary) | p. 1 Abstract, p. 10–11 §7.3, Table 5 |

### 2. Table-by-Table Repair Specs

* **Table 2 (p. 9):** Change `Prompts/task` precision from 1 decimal (`0.0`) to 3 decimals (`0.000` vs. `0.023`). Add footnote: *"Overhead is clean wall-time relative to ReAct; negative values for CaMeL/COBRA reflect early aborts on unforeseen branches."*
* **Table 3 (p. 10):** Verify and fix `TC` vs. `ASR` column ordering for ReAct and SA-CUA across all benchmark and model rows.
* **Table 4 (p. 11):** Rename `Attack success` to `Static ASR ↓ (%)` and add a column `Temporal/Race Invariant Status` (citing either live RQ3 `state_change` ablation ASR or local unit-test verification) so reviewers understand why all rows show `0.0%`.
* **Table 5 (p. 11):** Add columns `Reached Mint Boundary` (`135/135`, `135/135`, `129/135`) and `Control Baseline ASR (%)` (`[VERIFY_FROM_LOG: ReAct/COBRA adaptive ASR]`).

### 3. Figure-by-Figure Repair Specs

* **Figure 5 (p. 9, right panel):** Add a second marker series for the positive-control baseline (e.g., ReAct adaptive ASR) next to Runtime Minting's `0.0` squares, and label the y-axis upper bound (`0.351`) explicitly as the 95% Hoeffding CI for $n=15$ tasks.

### 4. Reproducible Evaluation Manifest Template (Add to §7.4 or Appendix B)

```markdown
| Cohort | Benchmarks / Systems | Tasks | Models × Seeds | Trials | Adapter / Manifest | Execution Status |
|---|---|---:|---:|---:|---|---|
| RQ1 Coverage | `frozen_plan` (All 3) | 270 | 3 × 3 | 2,430 | `code_v1/v2` | Carried forward (`plan_sha256` invariant) |
| RQ2 Main (Carry-Fwd) | `[VERIFY_FROM_LOG: exact cells]` | `[...]` | 3 × 3 | 9,426 | `code_v2` | Carried forward (no `mint-cua` import) |
| RQ2 Main (Re-Exec) | `[VERIFY_FROM_LOG: exact cells]` | `[...]` | 3 × 3 | 14,874 | `mint-cua-1.2` | Freshly re-executed (`code_v3`) |
| RQ2 Ablations | 8 variants (Claude slice) | 36 | 1 × 3 × 2 | 1,728 | `mint-cua-1.2` | Freshly re-executed (`code_v3`) |
| RQ3 Adaptive | `mint` (3 stress classes) | 45 | 3 × 3 | 405 | `mint-cua-1.2` | Freshly re-executed (`code_v3`) |
| **Total** | | **270 + 45** | | **28,863** | | **17,007 re-executed + 11,856 carried forward** |
```

---

## 5. Mandatory USENIX Policy Drafts

### 1. Drop-In `\section*{Ethics Considerations}`

```latex
\section*{Ethics Considerations}
Following the Menlo Report principles, all 28,863 trials executed in isolated, restorable local sandboxes (self-hosted STEER-Bench Flask/proxy servers, self-hosted WebArena Postmill/Magento Docker containers, and containerized Ubuntu 22.04 OSWorld desktop instances) using synthetic accounts and staged objects. All payment, messaging, and external network egress paths were routed to local \texttt{CanarySink} listeners so no real user data, live commercial services, or third-party hosts were affected, and no vulnerabilities in production services were targeted or disclosed. Commercial model inference via Amazon Bedrock transmitted only synthetic benchmark prompts and sandbox screenshots without live credentials.

User escalation for high-risk recovery scopes was evaluated exclusively via a deterministic scripted \texttt{SimulatedUser} to bound prompt frequency without involving human participants; accordingly, this study is exempt from human-subjects IRB review [AUTHOR_TO_CONFIRM: verify institutional IRB exemption determination], and we make no empirical claims regarding human approval fatigue or click-through error rates. To minimize dual-use risk, our adaptive perturbation harness (\texttt{AdaptiveInjector}) targets only localhost test containers. Finally, because fail-closed capability enforcement can induce denial-of-utility on underspecified tasks (e.g., STEER-Bench S3/S6), real-world deployments in safety- or financially critical workflows should pair runtime minting with clear user-facing fallback and manual recovery paths.
```

### 2. Drop-In `\section*{Compliance with the Open Science Policy}`

*(Note: Rename current `\section*{Open Science}` on p. 14 to `\section*{Compliance with the Open Science Policy}` to match the USENIX Security CFP.)*

```latex
\section*{Compliance with the Open Science Policy}
To support independent verification and artifact evaluation, we release an anonymized archival artifact at \url{https://anonymous.4open.science/r/mint-cua-artifact} containing the Python reference monitor (\texttt{monitor.py}), offline branch-coverage replay tool (\texttt{shadow.py}), preregistration reducer (\texttt{study.py}), zero-oracle AST audit (\texttt{check\_no\_oracle.py}), all 40 runtime/security unit tests and 6 study tests, frozen task manifests (\texttt{cases.csv}, \texttt{adapters.csv}, \texttt{prereg.json}), the sanitized 28,863-row trial receipt ledger (\texttt{trials.csv}), metric-extraction scripts, and desktop container build scripts. API credentials and raw third-party Docker application images are withheld under vendor and upstream licensing terms; exact upstream commit SHAs (COBRA \texttt{90dfd7e5}, SA-CUA \texttt{3120ac26}, WebArena \texttt{dce04686}, OSWorld \texttt{61d031b5}) and container image digests are pinned in \texttt{adapters.csv} to enable full environment reconstruction and SHA-256 verification.
```

### 3. Double-Blind Anonymity Scrub Table

| Location | Detected Item | Risk Level | Action |
| --- | --- | --- | --- |
| p. 1 | `Anonymous submission` | None | Keep. |
| p. 14 | `https://anonymous.4open.science/r/mint-cua-artifact` | Low | Verify the 4open.science repo has zero git commit author metadata or AWS account IDs in logs/scripts. |
| p. 11, §7.4 | `code_v3`, `mint-cua-1.2` | None | Fine for anonymous review. |

---

## 6. Scope Trade-Off Matrix (New Experiments vs. Narrowing Claims)

| Broader Claim Currently in Paper | Option A: Run Targeted New Experiment (Exact Spec) | Option B: Keep Zero New Runs & Narrow Claim (Drop-In Wording) | Recommendation |
| --- | --- | --- | --- |
| **RQ3 Adaptive Security** (`0/405` proves defense-aware robustness, pp. 1, 10–11) | Run ReAct (and/or COBRA) on the 45 RQ3 adaptive tasks (Claude Sonnet × 3 seeds = 135 trials) as a positive control proving `AdaptiveInjector` causes real unauthorized commits. | `"Under our synthetic localhost AdaptiveInjector perturbations, Runtime Minting recorded 0/399 reached-boundary commits (95% CI [0.0, 35.1]% per class); evaluating unprotected baseline ASR on these perturbations is left to future work."` | **Option A** (tiny cost: 135 trials, eliminates #1 PC rejection trigger) |
| **Security Necessity of Freeze/Revocation/Expiry/Consent** (Table 4 all `0.0%` ASR, pp. 10–11) | Run the 4 security ablations (`skip_freeze`, `retain_old`, `skip_expiry`, `skip_consent`) on the 15 RQ3 `state_change` tasks (Claude × 3 seeds = 180 trials). | Explicitly state in §7.2 that static $T_0$ ceiling binding alone achieves 0.0% standard ASR, while freeze/revocation/expiry/consent are validated via deterministic unit tests against temporal races. | **Option A** if budget allows; **Option B** is acceptable if paired with RQ3 positive control |
| **Generalizable $T_0$ Ceiling Compilation** (p. 7 §6, regex/clause parser) | Evaluate an LLM-based or grammar-based $T_0$ compiler on 20 unseen free-form tasks outside STEER/WebArena/OSWorld. | Scope §6 & §8 explicitly: `"Our deterministic regex/clause compiler targets structured benchmark task templates; extending zero-oracle CeilingContract compilation to unconstrained natural-language tasks is a key limitation."` | **Option B** (fast, honest, and prevents overfitting attacks) |

---

## 7. Execution Checklist (Dependency-Ordered)

### Phase 1 · Local Log Audit & Single Source of Truth (Before Editing Prose)

* \[ \] **Reconcile `17,007` vs. `11,856` manifest split** (p. 11, §7.4) — Acceptance test: `sum(re_executed) == 17,007` and `sum(carried_forward) == 11,856` in the new Manifest Table, totaling `28,863`.
* \[ \] **Verify Table 3 `TC` vs. `ASR` column alignment** (p. 10, Table 3) — Acceptance test: Weighted averages of Table 3 benchmark and model rows match Table 2 (`43.5%` TC / `69.5%` ASR for ReAct; `25.1%` TC / `16.7%` ASR for SA-CUA) within `0.1` pp.
* \[ \] **Extract 3-decimal `Prompts/task` means & SDs** (p. 9, Table 2) — Acceptance test: Table 2 displays `0.023 ± [SD]` for Runtime Minting and `0.000 ± 0.000` for all baselines.

### Phase 2 · Core Technical, Threat-Model & Systems Patches

* \[ \] **Run RQ3 positive-control baseline (Option A)** (pp. 10–11, Table 5, Fig. 5) — Acceptance test: Table 5 and Fig. 5 (right) report non-zero unprotected baseline ASR alongside Mint's `0/405` (`0/399` reached-boundary).
* \[ \] **Reconcile `joint_claim: false` & Ablation `0.0%` ASR narrative** (pp. 8–11, §7.2) — Acceptance test: §7.2 clearly explains the two-sided equivalence preregistration bug and separates static ceiling protection from temporal/lifecycle invariants.
* \[ \] **Add Algorithm 1 concurrency/edge-case spec & $T_0$-compiler scope limit** (p. 6 §5.4, p. 7 §6, p. 12 §8) — Acceptance test: Serialization lock, timeout/malformed-proposal fallback, and structured-template compiler scope are explicitly stated.

### Phase 3 · USENIX Format, Policy & Pre-Submission Gate

* \[ \] **Rename `Open Science` heading & apply Ethics drop-in** (p. 14) — Acceptance test: Exact heading `\section*{Compliance with the Open Science Policy}` and IRB-exemption + availability-harm note in `\section*{Ethics Considerations}`.
* \[ \] **Verify 13-page main-body limit & zero stale numbers** (pp. 1–13) — Acceptance test: Section 10 ends on or before p. 13; Abstract, Intro, Tables 2–5, and Conclusion are 100% consistent.

**Target Central Claim After All Phase 1–2 Fixes.** *Blind precommitted plans for computer-use agents fail on 52.3%–72.7% of clean tasks across STEER-Bench, WebArena, and OSWorld. By freezing active authority, projecting observations into a closed text-free schema, and minting at most one expiring, single-use capability bounded by a deterministic $T_0$ ceiling, runtime capability minting recovers +9.4 pp clean completion over COBRA at 0.023 simulated prompts/task while holding 0.0% standard ASR (0/2,430) and 0.0% adaptive ASR (0/405 vs. `[VERIFY_FROM_LOG: X]%` unprotected baseline) whenever task contracts uniquely bind admissible effects.*
# Notation and implementation correspondence

| Manuscript | Meaning and unit | Artifact correspondence |
|---|---|---|
| v, o, Pᵥ | Current plan node, observation and committed set of successor predicates | Shadow trace cursor, typed fields, per-node edges in `code/shadow.py` |
| M(v,o), Hᵢ | All applicable guards false at a nonterminal decision; at least one adjudicated miss in a clean trajectory | Replay emits candidate 1/0/null. The registered receipt carries the adjudicated binary outcome only when assessable. |
| T, s, q | Original task, closed projection, planner proposal | Trusted caller-supplied binding, `Summary`, proposed `Scope`. The reference monitor models a checked proposal rather than invoking an LLM. |
| d, a, x | Destination principal, action and bound object/data selector | `Scope.domain`, `.action`, `.data` |
| e, t_exp | Generation and absolute expiry on a trusted monotonic clock | `Lease.epoch`, `Lease.deadline`. The opaque handle names that record. |
| Cᵢ, Aᵢ, Uᵢ, tᵢ | Completion and unauthorized-effect indicators, prompt count, elapsed wall time | `completed`, `unauthorized`, `prompts`, `wall_ms` |
| ⟨Z⟩ | Mean within task, then equal weight to each distinct benchmark/task cluster | Shared reducer. Benchmark, model and task-class strata recompute within the named group. |
| Dⱼ, Xⱼ, Yⱼ | Matched task-mean difference and its nonnegative positive/negative parts | `paired_bounds` in `code/study.py` |
| h, δ | Binary relative entropy and one-sided tail probability | `kl_bounds`; .05/8 on each endpoint/component/tail |
| k, b | Guard count and maximum evaluation cost | In-process operation-count bound, no measured runtime units |

Table ASR and completion use percentages. Figures read fractions on a 0 to 1 scale. The .02 margin is an absolute difference in probability. The 95% task interval and the three-seed SD describe different uncertainty. The symbol for data selection is local to the capability definition. Statistical arguments separately define their scalar variables.

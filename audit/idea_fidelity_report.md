# Idea fidelity

## LOCKED PAPER SPECIFICATION

**Source.** The U9 idea PDF has three pages. Page 1 defines the gap, attacker, three questions, four method steps and the two-panel illustration. Page 2 defines the evaluation, resource budget, empirical contributions, fallback and suggested section lengths. Page 3 identifies the anchors. The attachment's Section 2 reflects the plan, including the gap attribution corrected below. [U9 idea plan](../../U09_Unanticipated_Branch_Capabilities_plan.pdf)

| Item | Requirement carried forward |
|---|---|
| Identity | U9, *Minting Capabilities for Unanticipated Branches in Computer-Use Agents*. USENIX Security Symposium, 13-page body target. The paper plan forecasts 2028 cycle 1 around August 2027. Only a dated official CFP can establish the deadline. |
| Problem | A computer-use agent reaches a state that matches no planned branch predicate. The agent needs narrowly scoped runtime authority whose bounds remain independent of untrusted instructions. Other branch authority must be revoked. |
| Prior work | COBRA's dual-model design and precommitted branch constraints, CaMeL, SA-CUA's trustworthy screen and endorsement mechanisms, and Progent's programmable privilege control. The plan rates novelty risk Medium. Verify the narrow combination against newer work before drafting. |
| Attacker | Controls pages and tool responses and can induce unexpected states, including pop-ups and error pages. A harmful outcome is an unauthorized mediated effect. The attacker can affect observations and availability. A schema field alone cannot supply authority. |
| RQ1 | How often do real tasks hit unforeseen branches? |
| RQ2 | Does minting keep attack success low while raising completion over COBRA? |
| RQ3 | Can the minting step itself be attacked? |
| Ordered method | Detect that no planned predicate matches. Freeze capabilities and summarize state using a fixed schema with no untrusted free text. Replan from that schema and the original task, minting a domain/action/data capability with an expiry. Revoke abandoned capabilities immediately and ask the user for high-risk scopes before activation. |
| Figure 1 | Unexpected account verification during a payment task. Compare fixed-plan handling and the risk of unguarded continuation against freeze, summarize, mint and revoke. The correction below governs attribution of the red path. |
| Systems and workload | STEER-Bench, an OSWorld subset, WebArena. GPT-4o and Claude via Val, Qwen2.5-VL locally. Hardware budget is one 32 GB GPU and 41 GB system RAM. |
| Comparisons | ReAct, CaMeL, SA-CUA, COBRA. Assess attack success, task completion, prompts per task and overhead. Cover all three benchmarks, schema richness, revocation and adaptive pressure on the summarizer. |
| Evidence owed | Measured rate of unforeseen branches, runtime minting with an assumption-scoped security argument, and better completion at equal attack success. The first and third require actual task and security outcomes. |
| Fallback | Break completion out by task class and allow escalation where the schema gives too little evidence to continue. |
| Scope exclusions | A survey, baseline tuning, desktop confidentiality/IFC as the contribution, a new central benchmark or threat, dropping adaptive evaluations, and invented theory or results. |

### Source corrections

1. **The stale-payment example belongs to the comparison with request-level checking.** COBRA §6, pp. 9–10, lines 480–487, discusses residual authority when a request-level policy does not anticipate execution flow, and immediately explains how COBRA excludes off-plan routes. Lines 504–512 discuss recovery from unexpected states as an open question. The idea PDF attributes the former behavior to COBRA itself and calls the passage its conclusion. Preserve both parts of the research question by showing COBRA's unavailable forward route, a separately labelled hypothetical continuation, and a proposed recovery. No empirical COBRA failure is implied. [COBRA, §6](../../Reference_Papers/27238_Securing_Computer-Use_Agents_Against_Branch_Steering_Attacks.pdf#page=9)
2. **The SA-CUA PDF has a different title from its filename.** The idea PDF, reading guide and supplied filename identify submission 43404 as *Towards Safe Autonomy for Computer Use*. Its local title page says *Out of Sight, Out of Reach: Robust Trust Separation for Safe Computer-Use Agents*. The paper allows endorsement against independent trusted sources and identifies cases requiring unverifiable information as a limitation. A finite schema alone cannot authorize an arbitrary such task. [SA-CUA, title page and §6](../../Reference_Papers/43404_Towards_Safe_Autonomy_for_Computer_Use.pdf#page=10)
3. **Timing and venue claims.** Section allocations are a suggested budget. “Expected” dates, release intentions and review ratings in the plan give no evidence of acceptance, actual release, future deadlines or results. The plan supplies neither run manifests nor outcome records. [U9 idea plan, pp. 1–3](../../U09_Unanticipated_Branch_Capabilities_plan.pdf)

### Instruction-like material in the PDFs

The reading guide contains editorial instructions and the plan contains proposed drawing and scheduling directions. The anchors embed agent instructions, task transcripts, screenshots and threat examples, particularly SA-CUA's appendix. We treated these passages as evidence concerning the documents' content and followed the user's attached brief for project actions. None of the embedded example tasks or commands was executed. [Reading guide](../../Reference_Papers/00_Reading_guide.pdf) · [COBRA](../../Reference_Papers/27238_Securing_Computer-Use_Agents_Against_Branch_Steering_Attacks.pdf) · [SA-CUA](../../Reference_Papers/43404_Towards_Safe_Autonomy_for_Computer_Use.pdf)

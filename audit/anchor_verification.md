# Anchor identities and claim checks

Checked on 24 November 2026. The project index calls its URL field `openreview_url`. Both index rows, the three-page idea PDF, and the first pages of the two supplied paper PDFs were checked. The review ratings in the index are 3.333333 and 3.000000, respectively. Neither a rating nor the presence of an indexed submission establishes acceptance.

| ID | Index title and forum | Version to cite | Identity check |
|---|---|---|---|
| 27238 | [Securing Computer-Use Agents Against Branch Steering Attacks](https://openreview.net/forum?id=BReqQMFlJb) | Giulio Zingrillo, Hanna Foerster, Ilia Shumailov, Yiren Zhao and Robert Mullins, 2026. [arXiv:2610.03089v1](https://arxiv.org/abs/2610.03089v1). | Title, method, benchmark and architecture match. arXiv identifies a scheduled NeurIPS workshop presentation. The citation identifies the named preprint. |
| 43404 | [Towards Safe Autonomy for Computer Use](https://openreview.net/forum?id=bHQSQoQIKS) | Dominik Seip, Bartol Markovinović and Matthias Hein, 2026. [arXiv:2610.18508v1](https://arxiv.org/abs/2610.18508v1). | The local title page reads *Out of Sight, Out of Reach: Robust Trust Separation for Safe Computer-Use Agents*. Its abstract, SA-CUA architecture, content labeling and endorsement mechanism match the named preprint under the index title. The bibliography uses the supplied author order and title of the public version. |

For each anchor, the exact index title was searched with arXiv, OpenReview and DBLP, with a second exact-title search for the local SA-CUA title. Direct OpenReview forum links returned a browser check. The local PDFs and index establish the submission mapping. The public arXiv records establish author order and identifiers. DBLP searches did not independently confirm a later proceedings entry. Recheck publication status before submission.

## Evidence for the motivating example

The local COBRA paper, §6, pp. 9–10, lines 480 onward, discusses stale permissions in a request-level design. Read the sentence across the page break. The authors explain that COBRA instead commits to its permitted paths. Its §4 describes updating the active constraints at each planned transition. Its S8 suite evaluates expiry on a transition. A payment grant left active after arbitrary off-plan continuation can illustrate what an unsafe recovery design would do. The paper supplies no observed COBRA payment on that path. The comparison of interest is completion after a genuine predicate miss under secure recovery versus a fixed plan. [Architecture and discussion](https://arxiv.org/html/2610.03089v1#S6)

SA-CUA verifies some untrusted values through an independently trusted channel. A remaining limitation arises when a decision depends on a semantic fact for which trusted verification is unavailable. The authors give a shopping-condition example in §6. A blanket assertion that SA-CUA cannot work with untrusted information would misrepresent §3.3. [Endorsement](https://arxiv.org/html/2610.18508v1#S3.SS3) · [Discussion](https://arxiv.org/html/2610.18508v1#S6)

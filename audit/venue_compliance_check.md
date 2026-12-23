# Venue compliance check

**Outcome.** The anonymous draft passes the checked 2027 layout requirements. The target 2028 rules and deadline remain unverified. The empirical study and a shareable artifact remain incomplete. Sources and hashes appear in [the venue record](venue_sources.md).

| Requirement | Status | Check |
|---|---|---|
| Official target-cycle CFP and deadline | Pending | The 2028 event page is public. The search did not locate its author kit, deadline or cycle-one submission rules. The plan's August 2027 date is an estimate. |
| Official working template | Pass, provisional | Downloaded Security 2027 kit. Project `usenix.sty` matches the archive byte for byte, SHA-256 `2278c83173e084a00fcf76d3227acb971f5137ecea993a5b4e13a9b2bd67b45e`. The earlier suggested style filename is superseded in this kit. |
| Layout | Pass | Letter 612 × 792 PDF points, 10 pt two-column article and the kit's Times typography, 7 × 9 inch text area and unmodified page geometry. |
| Body limit | Pass | Conclusion ends on p. 9. Nine occupied body pages out of a 13-page maximum, followed by an explicit page break. Self-contained main design and research questions appear in the body. |
| Total length | Pass, provisional | 17 pages including references and supplementary appendices. No padding to fill the brief's expected page range. The 2027 camera-ready ceiling is 20. Recheck after importing results. |
| Ethics Considerations | Pass for heading and location | P. 10, left column, after body. The 2027 call encourages an ethics appendix. The draft uses the author's requested heading. Claims of approvals and disclosures are excluded pending actual confirmation. |
| Open Science | Heading passes; access incomplete | P. 10, left column, before references. Locally available items and unavailable data are distinguished. A stable anonymous URL is needed for submission. |
| References and optional appendices | Pass | References start p. 10, right column. Additional appendices start p. 14. Numeric citations with the executable kit's `plainurl` style. |
| Review anonymity | Pass for PDF | Anonymous title block preserved, author metadata empty, no affiliations, author acknowledgments, funding or identifying project links in the manuscript. Internal notes and reference renders should be excluded from an external deposit. |
| Figure and table sizing | Pass | Original TikZ/PGFPlots with one- and two-column floats. Figure 1 is full width on p. 2. Figures and booktabs tables were inspected in context. |
| Build and cross-references | Pass | latexmk with pdfTeX and BibTeX completed. Zero overfull boxes, undefined citations/references, duplicate-label warnings or BibTeX warnings. 51 underfull horizontal-box notices and two package advisories are recorded in the final report. |
| Completed empirical paper | Fail for submission | No benchmark observations are present. The locally verified monitor properties do not answer the three benchmark questions. |
| Submission and release obligations | Pending | Recheck target-cycle deadlines, ORCID/HotCRP, anonymity, artifacts, ethics placement and human author review of AI-assisted text, code and references. |

[Official 2027 CFP](https://www.usenix.org/conference/usenixsecurity27/call-for-papers) · [Official 2028 event listing](https://www.usenix.org/conference/usenixsecurity28)

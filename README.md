# Minting Capabilities for Unanticipated Branches in Computer-Use Agents

The editable manuscript starts in [main.tex](main.tex). The compiled review copy is [main.pdf](main.pdf). This project uses the official USENIX Security 2027 style provisionally for the 2028 cycle.

The local reference monitor demonstrates one task phase with a bound recovery contract and a single-use, expiring lease. It commits effects to an in-memory ledger. The submitted-directory experiments are an analysis protocol with empty benchmark outcomes. [Run and import instructions](code/README.md) · [Evidence and submission checklist](audit/TODO_before_submission.md) · [Source corrections](audit/anchor_verification.md)

From this directory, run the local monitor controls and rebuild the paper using Python 3, latexmk, Perl and a TeX installation with PGFPlots 1.18.

```console
python -B code/check_monitor.py
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

The generated result inputs needed for the initial build are included. Follow the data preparation and validation steps before regenerating them. Internal reference renders and editorial audits are for author review and should be excluded from any anonymous artifact deposit.

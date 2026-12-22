# Qualivern

**From Requirements to Release Confidence.**

Qualivern: A Human-Supervised, Requirement-Grounded AI Platform for Software Quality Engineering and Cross-Platform Testing.

[Development repository](https://github.com/Idba1/Qualivern) · [Editable designs](https://www.figma.com/design/L9vgeJKueBgxprlrwVyAwA) · [Stitch](https://stitch.withgoogle.com/projects/13836154321273022619)

## Run the configured local workspace

From the repository root on Windows, run `pwsh -NoProfile -File .\start.ps1`. Open [Qualivern](https://localhost:8443/) with a provisioned account. Ctrl+C stops the server and dispatcher. The existing local PostgreSQL cluster stays available.

Use `-Check` for a startup smoke check without claiming jobs or `-Defence` for the isolated synthetic browser demonstration. Run one mode at a time. See [setup and account provisioning](docs/setup/local-development.md).

See the [defence report](docs/project/defence-readiness.md), [local screenshot walkthrough](docs/defence/index.html) and [test output](docs/defence/results.txt). Open the HTML file locally for the walkthrough.

## QUAL-DES-004 • Owner decision

The owner renamed TestPilot to Qualivern. Use Qualivern in current interfaces, design sources, instructions and development references. Keep submitted proposals, meeting evidence, historical task identifiers, source paths and original generation records intact. The rename leaves all requirements, access rules, workflows and design identifiers unchanged.

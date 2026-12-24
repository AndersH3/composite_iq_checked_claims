# R89 independent baseline review

Researcher/requester: Anders Hellström  
Review date: 2026-12-24  
AI disclosure: AI-assisted evidence review and runner-side admission.
All native counts below are measured by the two validation computers.

## Evidence reviewed

- R89 source: `3c13ccc872faab7c8c20385c62b5080ee74ee30b`.
- Independently admitted R88 comparison source:
  `025f9a291ad1ce37a06ea93f3a8e6865517f9f25`.
- Computer5: [workflow run 51481190512](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51481190512),
  attempt 1. All three jobs, including the per-category comparison and
  LaTeX lint, succeeded on the self-hosted computer5-iq runner.
- Computer10: `python-analysis-r89.tar.gz` (125646 bytes), SHA-256
  `5fd16c8d80ddf3b1ced6666fc38842254cfea8ca5622de97df7f1f577580ce47`.
  Gzip integrity, recorded source, successful exit, clean source status,
  exact 52-path Git inventory, mandatory gates, and equal dependency
  manifests versus R88 were independently inspected. The raw/coherent
  Prospector diagnostic multiset differs solely by D203/D213. The
  source-bound reviews, deliberate controls, and actionable counts
  agree with computer5. Both native validations record 163 passing
  tests, 3707 Deal contracts, and zero ChkTeX and LaCheck diagnostics.

## Measured counts and R90 maximum

| Metric | R88 raw | R89 raw | R88 actionable | R89 actionable | R90 max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pylint | 96 | 69 | 54 | 27 | 13 |
| Prospector raw | 531 | 553 | — | — | — |
| Prospector coherent | 38 | 18 | 24 | 4 | 2 |
| Flake8 maintained | 0 | 0 | 0 | 0 | 0 |
| Flake8 complete | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 0 | 0 | 0 |
| BasedPyright annotated | 3 | 3 | 0 | 0 | 0 |
| BasedPyright upstream | 3174 | 3405 | — | — | — |

The Pylint and coherent Prospector reductions are 50% and 83.33%,
respectively. Exact source-bound review counts are unchanged (35 Pylint,
10 Prospector), as are deliberate controls (7 Pylint, 4 Prospector,
3 annotated BasedPyright). The raw Prospector conflict count increased
from 493 to 535. All raw findings remain visible. No credit is taken
for reviewing or reclassifying a new diagnostic.

## Registration and next cycle

The separate administrative workflow rechecks R88 to R89 on computer5
using only the successful original native evidence and preserves the
previous accepted directory and all original runs. It registers R89
only if the exact comparison succeeds again. The ordinary workflow
then requires the versioned R89 baseline and compares R90 to it.
No Python source, proof, report, simulation data, analyzer rule, or
comparison logic is modified by this admission.

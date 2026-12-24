# R90 independent baseline review

Researcher/requester: Anders Hellström  
Review date: 2026-12-24  
AI disclosure: AI-assisted evidence review and runner-side admission.
The reported native counts were independently measured on both computers.

## Evidence reviewed

- R90 source: `0a1c6389fafc57f9359991bd70429d2b073bc93d`.
- Independently accepted R89 comparison source:
  `3c13ccc872faab7c8c20385c62b5080ee74ee30b`.
- Computer5: [workflow run 51497841829](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51497841829),
  attempt 1. All three jobs succeeded, including Python 3.12 lint,
  the Python 3.13 numerical tests and the actionable comparison.
- Computer10: `python-analysis-r90.tar.gz` (132008 bytes), SHA-256
  `1857c865f7cd0b3c254f063a14cec6d8e9f3f215f48231491ad5f97ed338d1eb`.
  Gzip integrity, source commit, successful exit, clean source status,
  exact 70-path Python inventory, all 34 mandatory native analyzer
  gates, and 13 equal dependency manifests versus R89 were inspected.
  The raw/coherent Prospector diagnostic multiset differs solely by
  D203/D213. Exact source-bound reviews and counts agree with computer5.
  Both native validations record 164 passing tests, 3891 Deal contracts
  across 244 named functions, and zero maintained ChkTeX and LaCheck
  diagnostics.

## Measured counts and R91 maximum

| Metric | R89 raw | R90 raw | R89 actionable | R90 actionable | R91 max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pylint | 69 | 55 | 27 | 13 | 6 |
| Prospector raw | 553 | 581 | — | — | — |
| Prospector coherent | 18 | 16 | 4 | 2 | 1 |
| Flake8 maintained | 0 | 0 | 0 | 0 | 0 |
| Flake8 complete | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 0 | 0 | 0 |
| BasedPyright annotated | 3 | 3 | 0 | 0 | 0 |
| BasedPyright upstream | 3405 | 3567 | — | — | — |

The actionable Pylint and Prospector reductions are 51.85% and 50%.
Exact source-bound reviews remain 35 Pylint and 10 Prospector; the
deliberate controls remain 7 Pylint, 4 Prospector, and 3 annotated
BasedPyright. Raw conflicting docstring diagnostics increase from
535 to 565, and upstream BasedPyright increases from 3405 to 3567.
Neither increase is hidden or counted as a reduction. No new diagnostic
was reclassified for admission.

## Registration

The administrative workflow rechecks R89 to R90 using the original
successful computer5 run and retains the R89 baseline and all original
runs. It registers R90 only if the comparison succeeds again. This
administrative revision changes no Python implementation, proof, seed,
simulation result, report, analyzer rule, or comparison logic.

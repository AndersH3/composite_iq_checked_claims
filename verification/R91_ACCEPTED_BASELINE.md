# R91 independent baseline review

Researcher/requester: Anders Hellström  
Review date: 2026-12-24  
AI disclosure: AI-assisted evidence review and runner-side admission.
Both independent native measurements agree.

## Evidence reviewed

- R91 source: `50a2bc976a2630166c1f528c2a8842ec04dc3110`.
- Independently accepted R90 source:
  `0a1c6389fafc57f9359991bd70429d2b073bc93d`.
- Computer5: [workflow run 51509338081](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51509338081),
  attempt 1. All three jobs passed, including Python 3.12, numerical
  Python/Dask tests and the actionable comparison.
- Computer10: `python-analysis-r91.tar.gz` (133701 bytes), SHA-256
  `8953da5060e8e60f2964316db31ed2d1c628568dcca2cc190aac4e2b48f328a8`.
  Gzip integrity, source commit, successful exit, clean source status,
  exact 77-path Python inventory, all 34 native analyzer gates, and 13
  identical dependency manifests and both environment inventories versus R90
  were checked. Raw/coherent Prospector multiset equality after removing
  only D203/D213 and exact source-bound reviews were independently checked.
  Both validations report 164 tests, 3908 distinct Deal decorators across
  245 named functions with explanatory comments, and zero ChkTeX/LaCheck
  diagnostics.

## Measured counts and R92 maximum

| Metric | R90 raw | R91 raw | R90 actionable | R91 actionable | R92 max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pylint | 55 | 47 | 13 | 5 | 2 |
| Prospector raw | 581 | 591 | — | — | — |
| Prospector coherent | 16 | 15 | 2 | 1 | 0 |
| Flake8 maintained | 0 | 0 | 0 | 0 | 0 |
| Flake8 complete | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 0 | 0 | 0 |
| BasedPyright annotated | 3 | 3 | 0 | 0 | 0 |
| BasedPyright upstream | 3567 | 3582 | — | — | — |

The actionable reductions are 61.54% for Pylint and 50% for Prospector.
The exact source-bound reviews remain 35 Pylint and 10 Prospector; the
original deliberate controls remain 7 Pylint, 4 Prospector, and 3
annotated BasedPyright. Raw conflicting docstring findings increase from
565 to 576. Upstream BasedPyright increases from 3567 to 3582. Neither
increase is hidden or credited as a reduction. All original files and
all seven added Python files are analyzed without new exclusions.

## Registration

Register only the original successful computer5 R91 run after comparing
it again with the admitted R90 baseline. Retain prior baseline files and
raw runs. This administrative revision changes no Python implementation,
proof, seed, simulation result, report, analyzer rule or comparison logic.

# R88: preserve Deal commentary while meeting the actionable lint targets

Researcher/requester: Anders Hellström. AI-assisted refactoring,
2026-12-23. This is a candidate; the computer5 runner must confirm the
full native validation and reduction gate.

## Native R87 evidence and R88 local comparison

Computer5 run [51455218054](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51455218054)
successfully performed the complete R87 native validation, the independent
Python 3.12 Deal check, the Python 3.13 Dask tests, and fresh calibration
of the previously accepted R83 source
(`0775549c1cb8fc7bccd7ec741ffca12999f27347`).
The unchanged gate failed only on actionable Pylint and Prospector.
The calibrated native baseline remains R83; it is not promoted from R87.

| Metric | R83 native raw | R87 native raw | R88 local raw | R83 actionable | R88 actionable | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Flake8 maintained/complete | 0 | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 1 | 0 | 0 | 0 |
| Prospector raw | 483 | 532 | 531 | — | — | — |
| Prospector coherent | 67 | 44 | 38 | 53 | 24 | 26 |
| Pylint | 151 | 102 | 96 | 109 | 54 | 54 |
| BasedPyright annotated errors | 3 | 3 | 3 | 0 | 0 | 0 |

The same 35 Pylint and 10 Prospector structural findings remain reviewed
with their exact diagnostic locations and current Git blobs; historical
entries are retained. The seven Pylint and four Prospector intentional
controls, one reviewed Ruff subprocess finding, and three annotated
BasedPyright controls are unchanged. Raw/coherent Prospector multiset
equivalence was checked exactly: the only difference is the 493
contradictory D203/D213 docstring findings. R87 upstream BasedPyright
reported 3,174 errors on computer5 (R83: 3,135); R88 native upstream
measurement is still required. The local actionable reductions against
R83 are 50.46% for Pylint and 54.72% for Prospector. Zero remains zero
for the other gated metrics. No rule, file, threshold, or negative
control was suppressed or dropped.

## Source ownership

All 38 R87 Python paths remain, with five additional contracted owners:
- `library/python/statistics_pooling_moments.py`: two-pass pooling of
  validated replicate moment summaries.
- `reporting/asset_field_selection.py`: checked numeric and exact count
  column selection.
- `reporting/executable_discovery.py`: plain program name and PATH checks.
- `reporting/block_finalization.py`: reference schemas and final block
  moment/event reductions.
- `verification/policy_record_ast.py`: immutable policy record lambda
  resolution without source evaluation.

Existing callable interfaces preserve identity via imports or aliases.
The extracted function bodies and decorators have identical ASTs; a source
inventory audit found only three original named functions with different
ASTs: `moment_result` groups the two normalized theory values in one
immutable pair while retaining their lookup/check order;
`pool_case_group` binds the same return-dictionary predicate in its own
local policy record; and the deliberate rare-count-corruption test
patches the implementation's new source owner so the same actual
postcondition continues to reject the corrupted result. All 3,448
predicate-specific comments remain. The full local contract audit covers
43 Python paths, 215 named functions, and 3,448 contracts, minimum 15 per
function, with no defects. All 162 local regression tests passed,
including the corrupted-count negative test. Mypy and Flake8 passed;
all tracked shell scripts passed ShellCheck. The standalone Deal scan
passed with the expected DEL012 negative control after repeating a locally
resource-contended scan that had reached its 120-second timeout. The annotated BasedPyright
scan returned the three deliberate fixture diagnostics.

## Reports

The three simulation listings point to the relocated, byte-identical
worker kernels and their correct source line numbers. The retained seeds,
simulation outputs, and original run manifest remain unchanged; the
report rebuild is document-only. All eight XeLaTeX books rebuilt
successfully, with no layout diagnostics; all four simulation listing
pages were visually inspected. See the accompanying build record
`reporting/benchmarks/r88-module-splits-document-rebuild.json`.

## AI disclosure

OpenAI ChatGPT/Codex assisted module organization, local verification,
source-bound review, reporting and CI. Local diagnostics cannot prove
scientific validity or replace the requested same-host native gate.
No new simulation or formal Rocq theorem is claimed.

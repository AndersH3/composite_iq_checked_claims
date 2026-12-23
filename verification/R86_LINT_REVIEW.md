# R86: repository-wide actionable lint reduction candidate

Researcher/requester: Anders Hellström. AI-assisted refactoring and review,
2026-12-23. This is local candidate evidence, **not** an accepted native
validation baseline.

## Comparison against accepted native R83

The accepted comparison source is
`0775549c1cb8fc7bccd7ec741ffca12999f27347`. Its archived native evidence
contains 27 Python paths; the candidate covers all 27 and 11 added paths
(38 total). No lint tool is suppressed, and no deliberate control has
been modified.

| Metric | R83 raw | R86 local raw | R83 actionable | R86 actionable | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flake8 maintained | 0 | 0 | 0 | 0 | 0 |
| Flake8 complete | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 0 | 0 | 0 |
| Prospector raw | 483 | 528 | — | — | — |
| Prospector coherent | 67 | 40 | 53 | 26 | 26 |
| Pylint | 151 | 96 | 109 | 54 | 54 |
| BasedPyright annotated errors | 3 | 3 | 0 | 0 | 0 |

The exact reviewed exceptions common to both revisions are 35 Pylint
diagnostics (13 exact native-type tests and 22 interface-only Protocol or
argparse Namespace classes), and 10 corresponding coherent Prospector
diagnostics. Each entry is bound to the Git blob, source location and tool
in [reviewed-lint-findings.json](reviewed-lint-findings.json). The baseline
is recalculated with exactly the same review; the reclassification is not
counted as a code improvement. Pre-existing controls remain unchanged:
7 Pylint, 4 coherent Prospector, 1 Ruff subprocess finding and 3 annotated
BasedPyright deliberate errors. This yields 50.46% actionable Pylint and
50.94% actionable Prospector reductions. Raw Prospector increased because
the conflicting D203/D213 docstring rules produced 488 rather than 416
diagnostics. Exact raw/coherent message multiset equivalence was tested;
all raw findings are retained in the native report. The raw upstream
BasedPyright scan must be reported during the native run; it is not
substituted for the annotated gate.

The local full Flake8 pass was followed by targeted clean Flake8 reruns for
the subsequent synthetic test-fixture consolidation. The full annotated
BasedPyright scan returned the same three deliberate control errors;
strict Mypy passed on the 35 core paths and separately on each of the
three analysis entry points before the final fixture consolidation, with
the changed fixture modules checked again. All 162 tests passed before
that consolidation; 54 affected Dask tests and then the 13 block-scale
tests passed after the affected changes. The full Deal native check
accepted the positive inventory and exact DEL012 negative fixture; the
source coverage audit counted 215 named functions and 3,448 Deal
contracts, with zero defects and a minimum of 15 distinct contracts.
The locally tested source-bound review rejected an edited reviewed blob
rather than inheriting an approval. All 17 tracked shell scripts passed
ShellCheck at warning severity. Native validation must repeat the
complete mandatory checks and environment comparison on computer10.

## Scope and provenance

The additive splits preserve the original entry-point and facade identities.
Typed immutable Deal policies now use defaulted NamedTuple fields or
small frozen, slotted keyword records. The resolver and coverage checker
require an exact local declaration and original lambda identity, with
positive and negative tests for both supported policy representations.
The shared metadata projection consolidates the identical original
integer/real normalization and JSON validation; it retains the original
boolean-to-float behavior. Content-addressed JSON/digest operations now
have a separate source owner while the original provenance module
reexports their identities. Source inventories, exact negative controls,
and all required contract obligations remain enforced.

The seed catalog, retained Dask campaign inputs/outputs, checked-in
PDF/TeX/CSV files, and the source ranges embedded in simulation listings
are unchanged. The new source is not claimed to have executed the
archived production campaign. No Rocq source was changed. The previous
accepted native baseline remains R83 until the fresh R86 native
comparison and mandatory gates pass.

## Complete AI disclosure

OpenAI ChatGPT/Codex assisted with source refactoring, contract syntax
validation, lint classification, local tests, and this summary at the
request of Anders Hellström. Static analyzers overlap and cannot establish
scientific validity or complete software correctness. The local results
are not native completion evidence, a rerun of the production simulation,
or independent verification of the formal mathematics.

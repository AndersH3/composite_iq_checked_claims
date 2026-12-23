# R88 independent baseline review

Researcher/requester: Anders Hellström  
Review date: 2026-12-23  
AI disclosure: AI-assisted review of the supplied native evidence and
implementation of the runner-side baseline admission; the measurements
below originate from the two native validation environments.

## Evidence reviewed

- Accepted source: `025f9a291ad1ce37a06ea93f3a8e6865517f9f25` (R88).
- Historical comparison source (R83): `0775549c1cb8fc7bccd7ec741ffca12999f27347`.
- Computer5: [workflow run 51459854419](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51459854419).
  All three jobs succeeded for the exact R88 source. The native gate
  passed against R83.
- Computer10: user-supplied `python-analysis-r88.tar.gz`,
  121311 bytes, SHA-256
  `50e6a8074a8768766284cf980ba96a88eff01ee98c8d4367eee31476a172d088`.
  Gzip integrity, exact recorded source, successful exit, clean source
  status, full 43-path Python inventory, and both dependency manifests
  were verified. The independent actionable counts agree with computer5.
  The native evidence records 162 passing tests and zero ChkTeX and
  lacheck findings.

## Findings and next-cycle limits

| Series | R88 raw count | R88 actionable | R89 maximum actionable |
| --- | ---: | ---: | ---: |
| Pylint | 96 | 54 | 27 |
| Prospector (raw) | 531 | — | — |
| Prospector (coherent) | 38 | 24 | 12 |
| Flake8 | 0 | 0 | 0 |
| Ruff | 1 | 0 | 0 |
| BasedPyright (annotated) | 3 | 0 | 0 |

Pylint retains 35 individually reviewed diagnostics and seven deliberate
controls. Coherent Prospector retains ten individually reviewed
diagnostics and four deliberate controls; raw Prospector also reports
493 conflicting D203/D213 docstring findings. Ruff retains its one
reviewed subprocess finding. Annotated BasedPyright retains all three
required deliberate findings. Raw diagnostics and negative controls
remain visible; no reclassification is counted as a reduction. The
R89 limits require at least 50% reduction in **each** nonzero actionable
series, and no regression in the zero series.

## Admission and preservation

The R88 evidence is eligible for the accepted baseline following the
independent review. The administrative admission workflow rechecks the
original R83-to-R88 gate on computer5 before registering the versioned
R88 directory. The historical R83 evidence, original R88 run, and their
archives remain intact. The workflow result establishes whether the
runner-side registration succeeded; this document does not assert a
successful future run.

This administrative change does not modify Python source, linter rules,
the comparison logic, tests, simulation values, seeds, or report
sources. It is not a new lint-reduction cycle. No GitHub-hosted job is
introduced. The next source candidate must descend from the admission
commit and pass the R88-based gate on computer5 before independent
verification on computer10.

# R87: predicate-specific Deal documentation candidate

Researcher/requester: Anders Hellström. AI-assisted development,
2026-12-23. This candidate is not an accepted lint-cycle baseline.

## Contract documentation and executable scope

Every Deal decorator in the 38 maintained Python paths was inspected:
3,448 decorators in 34 files now have an immediately preceding
`# Contract:` explanation (with continuation lines where necessary).
This includes 2,898 named policy references and all intentional controls.
The explanations describe actual predicate conditions, including bounds,
permitted effects/exceptions, return properties and input/output
relationships. The native analysis suite now enforces a comment at every
Deal decorator. A deliberate removed-marker probe failed as expected.
The mechanical gate checks presence and minimum wording; it cannot itself
prove that a human-language explanation is semantically accurate.

The complete comment-only pass preserved the Python AST. The separate
numeric repair in the Towers verifier changes the Plackett quadrature
integration variable from r in [0, rho] to t in [0, 1], r = rho*t;
the integral and its absolute error are scaled by rho and abs(rho)
respectively. This avoids the very short interval that caused R86's
native property test to fail at rho = 2.998520040214315e-307. The existing
independent cross-check and tolerance remain. Explicit Hypothesis examples
exercise both signs of that correlation. The only executable AST changes
are this repair and the corresponding regression examples/import.

Local results: all 162 pytest tests passed, including 60 numeric tests;
the contract audit found 215 named functions, 3,448 contracts, no
defects, and a minimum of 15 distinct contracts. Deal accepted the
positive inventory and retained the DEL012 negative control. Strict
Mypy, Flake8 and ShellCheck passed. Annotated BasedPyright reproduced
the three exact deliberate errors, confirmed by the existing AST-derived
gate. The newly documented fixture predicates remain unchanged.

## Lint accounting

The native R86 archive failed before completing analysis, so R83
(`0775549c1cb8fc7bccd7ec741ffca12999f27347`) remains the accepted
baseline. The table compares its native counts with local candidate scans.
Native execution and tool/environment comparison must be repeated on
computer10. R86 local counts are shown solely to identify the effect
of the comment pass.

| Metric | R83 native raw | R86 local raw | R87 local raw | R83 actionable | R87 actionable | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Flake8 complete | 0 | 0 | 0 | 0 | 0 | 0 |
| Ruff | 1 | 1 | 1 | 0 | 0 | 0 |
| Prospector raw | 483 | 528 | 532 | — | — | — |
| Prospector coherent | 67 | 40 | 44 | 53 | 30 | 26 |
| Pylint | 151 | 96 | 102 | 109 | 60 | 54 |
| BasedPyright annotated errors | 3 | 3 | 3 | 0 | 0 | 0 |

The same 35 Pylint and 10 coherent Prospector structural findings were
individually reverified against the new blobs and diagnostic locations.
Historical review entries are retained. All original raw classifications,
deliberate controls and the exact 50% gate remain in force. The raw/coherent
Prospector multiset differed only by the approved contradictory D203/D213
rules (488 findings). The raw upstream BasedPyright count requires native
measurement. The new comments increased module lengths, adding six Pylint
and four coherent Prospector findings relative to the R86 local results.
The candidate therefore does **not** meet the 50% actionable Pylint or
Prospector requirement; do not promote it as an accepted cycle. Further
code organization is required, not removal of the explanatory comments.

## Reports and retained evidence

The three extracted simulation-kernel listings now point to their exact
new source lines with identical kernel bytes; the IQ-difference listing
also incorporates the documented decorators. All eight XeLaTeX books
were rebuilt using Dask with no simulation rerun. The build record is
[here](../reporting/benchmarks/r87-contract-comments-document-rebuild.json);
it verifies retained simulation hashes and records PDF hashes, page counts,
layout diagnostics and required document attributes. All eight books
passed the document-build checks, and the four affected listing pages
were visually inspected. The seed catalog, simulation data, original
campaign manifest and Rocq sources were not changed.

## AI disclosure

OpenAI ChatGPT/Codex assisted with predicate explanations, the validation
gate, numerical repair, regression tests, source review and report rebuild.
Local execution is not proof of scientific correctness or a substitute
for native validation and the formal proofs. Automatically generated
explanations can contain ambiguities and should be reviewed alongside
their actual predicates.

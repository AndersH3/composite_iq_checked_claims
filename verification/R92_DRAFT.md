# R92 candidate: final duplicate-code remediation

Researcher/requester: Anders Hellström.  
Date: 2026-12-24.  
AI disclosure: AI-assisted refactoring and diagnostic review.

R91 source: `50a2bc976a2630166c1f528c2a8842ec04dc3110`.
R92 uses the separately admitted computer5 R91 baseline. The five
remaining actionable Pylint findings are R0801; the sole actionable
coherent Prospector finding is D103 at `reporting/block_finalization.py:360`.

## Refactoring

- Replace duplicated manual import rollback in the Hoeflin CLI and
  static-lint CLI with the standard-library ExitStack. Successful
  imports retain the newly inserted path; unsuccessful imports restore
  it, including failure types beyond ImportError. Existing paths are
  not removed. No named function, function body, class, decorator or
  predicate is changed.
- Single-source the six historically shared statistical schema export
  names. Both public __all__ sequences retain exactly their previous
  names and order; the re-exported objects remain the same.
- No change to the proof corpus, simulation data, seeds, report
  sources, published PDFs, analyzer rules, negative controls or
  reviewed diagnostic register.

## Evidence and remaining limitation

Local CPython 3.13 AST comparisons preserve all function and class
definitions in the four changed Python files; Python 3.12 accepts their
syntax. Both export sequences were compared with their originals.
These checks are not native analyzer or runtime test results.

The D103 diagnostic is a reproduced parser defect: pydocstyle 6.3.0
parse_definition expects an opening parenthesis immediately after the
function name; it instead encounters the PEP 695 type parameter bracket
and mistakes the constraint colon for the def suite colon. The CPython
AST recognizes the existing substantive docstring. Locally, the unchanged
upstream 6.3.0 Parser returned the ordinary function's docstring but None
for its equivalent constrained type-parameter form under CPython 3.13. See
https://github.com/PyCQA/pydocstyle/blob/6.3.0/src/pydocstyle/parser.py#L667-L725.
The exact constraint, docstring, contracts and existing diagnostic
classification remain unchanged pending the requester's decision.
No false-positive exception has been added.

Run computer5 first. The target remains at most two actionable Pylint
findings, zero actionable coherent Prospector, and zero in each other
actionable series. Do not admit R92 unless the complete native gates,
unchanged comparison policy and independent computer10 review pass.

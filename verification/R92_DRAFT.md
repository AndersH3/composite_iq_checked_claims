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

## Failed first candidate and corrected second candidate

Computer5 run [51515910918](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51515910918)
at `6cbda0909070ff7aba8bb4939573f79b39a6b0bc` passed Python/Dask
(164 tests) and Python 3.12 Deal lint. The full mandatory check failed
before the reduction gate: BasedPyright reported two unexpected
reportUnsupportedDunderAll diagnostics; Pylint and coherent Prospector
each reported 18 new C0414 import aliases; Ruff reported two new I001
findings. The original five R0801 findings fell to two, but this is not
an accepted cycle. Raw Prospector was 609 and coherent was 33. The
original computer5 archive is 122807 bytes, SHA-256
`2abe5520b66fc6e66aa994aece3b8b8ba0c4e9ddd22608dd61ed0cfdc7877afd`.

Correct the export mechanism using a dedicated literal common export
surface and statically supported `__all__ += module.__all__` and literal
list extensions. Both facade exports preserve the exact R91 name
sequence and the original objects. Remove every newly added same-name
import alias. No source exclusion or analyzer rule has changed. The
new import-only file is added to the full inventory.

Move the constrained MomentKey type variable to the canonical moment
library; its constraints remain int and tuple[int, str], and the
finalizer's generic mapping/key relationship, all function bodies,
docstrings, and Deal decorators remain unchanged. The older but valid
shared TypeVar form avoids the reproduced pydocstyle 6.3.0 parsing
defect without a new exception, an analyzer upgrade or relaxation of
the type domain. Runtime generic introspection metadata differs from
the PEP 695 declaration, but the protected numerical function is
unchanged. The pinned upstream parser now retrieves its docstring.

The same R0903 for the unchanged Hoeflin argparse Namespace was
individually re-reviewed against its new Git blob after native
measurement (run 51515910918); the exact class AST, location and
diagnostic match the prior authorized interface-only review. The
register retains the original entry for R91 and adds the exact new
blob. This is not a new diagnostic category or credit for
reclassification. No D103 exception is registered.

Local checks: all five changed/new Python files parse under CPython
3.12 and 3.13, and pinned Pyflakes 3.4.0 reports zero findings in these
files. Both static export name sequences equal R91; the original
function/class ASTs in the moment and block finalization modules are
identical after accounting solely for the moved generic declaration.
The unmodified pydocstyle 6.3.0 parser recognizes the corrected
finalizer docstring. BasedPyright 1.40.2 binder source explicitly
supports the chosen annotated literal assignment and both augmented
assignment forms. Native full validation on computer5 and independent
computer10 verification are still required before acceptance.

## Third candidate: source-ownership test correction

Computer5 run [51518907422](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51518907422)
failed the same independent regression in both Python and full native
validation: 163 passed, one failed. Python 3.12 static Deal lint passed.
The new statistics_project_exports module was absent from the explicit
import-only source ownership inventory; thus the full analyzer suite
and actionable comparison did not run. Review confirms it has a module
purpose docstring, one import, six simple alias assignments and a literal
export list, no function, lambda, class or call. Add only its exact path
to the existing reviewed import-only inventory. All remaining test AST,
decorators, minimum contract requirements and analyzer inventories are
unchanged. This is not an analyzer exclusion. The new file remains fully
analyzed, and any named function must satisfy every mandatory contract.
Local Python 3.12/3.13 syntax and exact test AST comparison passed.
R91 remains the independently accepted baseline pending further native results.

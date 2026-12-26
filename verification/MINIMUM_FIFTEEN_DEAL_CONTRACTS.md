# Deal contracts — fifteen target and five mandatory fallback

**Researcher/requester:** Anders Hellström.

> **AI disclosure:** OpenAI ChatGPT/Codex contributed to contract design, runtime testing and documentation. A count of contracts is not a proof of program correctness.

The supported computational stack is **Python, Dask, NumPy/SciPy and Deal**. [The canonical contract checker](check_contract_coverage.py) examines actual Python AST decorators rather than trusting comments or repeated decorator strings. Every tracked Python or Python/Dask named function, including test functions, fixtures and helper functions, targets **at least fifteen (>=15) distinct, meaningful Deal contracts**. For functions not yet at fifteen, **at least five (>=5)** are mandatory. Existing meaningful contracts must be retained and the selected core interfaces continue to require fifteen. Neither value is an exact count or upper limit. A file-wide total cannot substitute for individual coverage. Import-only modules have no functions to contract.

The checker counts decorators from the parsed AST, canonicalizes aliases and rejects syntactic duplicates on the same function. **Static counts cannot establish meaningfulness:** reviewers must ensure that each predicate expresses a real input boundary, numerical invariant, return guarantee, declared exception, or effect boundary. No contracts should be added solely to inflate a count.

The per-function five-contract fallback and fifteen-contract target include both positive and deliberately failing test fixtures. The negative fixture must still produce exactly one specified lint diagnostic; contracts are added only to its correct helper. The finite-real validator now documents accepted representable integers, rejected overlarge integers, and unsupported numeric/input categories.

Run these source checks:

    python verification/check_contract_coverage.py
    python verification/check_static_lint.py
    python -m pytest -q tests

The canonical code consists of [numeric helpers](../library/python/numeric.py), [statistical estimates](../library/python/statistics.py), [Dask simulation tasks](../reporting/simulate.py), [numerical output formatting](../reporting/assets.py), [document builds](../reporting/rebuild_proofs.py) and [SHA-256 provenance](../reporting/provenance.py). Contract declarations can be incomplete, and independent run-time tests cannot certify every path through an opaque external numerical library.

The intentionally failing [Deal negative fixture](../tests/fixtures/contract_negative_control.py) must cause exactly the specified DEL012 diagnostic. It is not production code, and deleting the fixture invalidates the static-lint acceptance gate. Other tests use fixed numerical examples and deliberately invalid records.

[Rocq](../proofs/rocq/README.md) checks explicit formal algebraic propositions under their assumptions. It does not certify Python floating-point accuracy, independent random draws or empirical psychometric population assumptions.

The discontinued alternate simulation and compiler code is not maintained in the active tree; its earlier source and campaign data are available through Git history, not current Python verification.

## CI acceptance criteria

`python verification/check_contract_coverage.py` exits nonzero if an executable
Python function has fewer than five distinct decorators, a decorator is
duplicated, or a named function omits the Deal import or its documentation.
The five-contract file-wide minimum remains an additional (redundant) guard,
never a substitute for the per-function floor. The JSON audit reports
`functions_at_target` and `functions_below_target` separately for the target
of fifteen. The independent test suite retains fifteen for selected core
interfaces, exercises the 4/5/6 and 14/15/16 boundaries, and ensures a file
aggregate cannot conceal an individual function below five.

Every named function must have a substantive function-specific docstring,
and every Deal decorator must have an immediately preceding explanatory
`# Contract:` comment. The native comment gate remains mandatory.

## Policy update — December 26, 2026

The requester explicitly authorized the five-contract fallback while retaining
the fifteen-contract standard and documenting every callable and contract.
At the R92 draft source `1f79660530e517697a4c85ecac535b6df153e0d3`,
the 78-file Python inventory contains 245 named functions and 3,908 Deal
decorators. The local structural audit of this policy update reports the same
inventory and minimum distinct count of fifteen, with no missing or duplicate
contracts. All 78 module purpose docstrings, 245 function docstrings and 3,908
preceding contract explanations are present. The two modified Python files
compile under 3.12 and 3.13. Boundary, alias, aggregation and duplicate
test bodies passed against the real AST checker with Deal decorators stubbed
locally; this is not Deal runtime validation. Computer5 native checks remain
required.

Only the auditor's coverage-boundary predicates and corresponding regression
expectations are changed; no existing scientific, numerical or other runtime
contract is removed. The previously reviewed `AuditArguments` namespace has
the exact identical AST and source location (line 68, column 0) as its
reviewed R92 source. Its exact new blob is individually re-reviewed under the
existing approved R0903 interface-only policy; the old entry remains and
new native findings must still be measured. No analyzer rules, flags or
negative-control fixtures changed.

## Full AI disclosure

AI systems materially assisted with source, contracts, tests and documentation. The researcher Anders Hellström supplied the scope and migration direction. Automated results are revision-specific, with no independent human peer review or empirical human score-validation dataset claimed.

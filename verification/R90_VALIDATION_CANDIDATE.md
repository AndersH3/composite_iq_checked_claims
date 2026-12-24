# R90 candidate: additive ownership and exact contract resolution

Researcher/requester: Anders Hellström  
AI disclosure: AI-assisted refactoring and local validation.

## Admission boundary

The independently accepted R89 source is
`3c13ccc872faab7c8c20385c62b5080ee74ee30b`. Its source-bound baseline
admission is `57ef9fc6e9866a3d4f2afde5600081852051e7a0`. R90 must be
validated by the computer5-iq runner before independent validation on
computer10. Do not treat local development checks as native admission.

The required actionable ceilings remain 13 Pylint, 2 coherent Prospector,
and zero for Ruff, maintained/complete Flake8, and annotated BasedPyright.
No analyzer rules, deliberate controls, or historical evidence are excluded.
Raw Prospector including D203/D213 remains independently visible.

## Implementation

- Preserve every original maintained Python path. Add focused test owners,
  preserving the original test cases, order of contract decorators, and
  independent numerical assertions. Ensure all tests are discovered by the
  independent validation script, not only the original file list.
- Share immutable test policy records across explicitly owned modules.
  Structural identity is determined by the exact defining lambda AST and
  original field order; aliases, unknown members, unsupported owners, and
  repeated bindings are rejected. The actual native Deal linter uses the
  original Astroid lambda and native defining-module dependency context.
  Concrete positive/negative controls test imported predicates, including a
  consumer that shadows a defining dependency.
- Separate Towers quadrature, row schema, row validation, and reference rows.
  Retain the script facade's public functions and direct execution behavior.
  The new simulation provenance includes both the facade and actual integral
  implementation, without altering any historical manifest or saved result.
- Consolidate repeated statistical input/domain checks and the independent
  Dask test fixture for the one lazy Towers reference task.
- Rebind only previously approved structural findings to their exact revised
  Git blobs and native diagnostic positions, after comparing their original
  class or exact-type comparison AST. Preserve all historical review entries.
- The proof hierarchy remains `proofs/rocq`, `proofs/lean`, and
  `proofs/isabelle`. No proof, generated report, seed, or simulation result
  was changed by this lint refactor.

## Independent numerical comparison

A local Python 3.13 comparison of the original R89 and R90 Towers verifier
admission rows, BASIC grid rows, and five Dask analytical reference cases
produced identical canonical JSON (3,721 bytes).
SHA-256:
`678e8eddfee88f08c6862fc8f7b15d158cb4ee907571608ee5d2c5e152718889`.

The repository-wide source audit must cover all 70 Python paths, including
18 new paths, 244 named functions, and 3,891 Deal decorators. Every maintained
function must have at least 15 distinct contracts, with no missing or
undocumented function. Native validation and exact per-category comparison
are mandatory; the candidate is not accepted until the independent
computer10 evidence has also been reviewed.

## Python 3.12 runtime compatibility correction

The initial computer5 job for Python 3.12 exposed the runtime Deal
validator's inability to inspect the built-in `bool` signature when
walking imported immutable policy definitions. Replace the two existing
bare `bool` postconditions with typed policy members checking whether the
returned dictionary has keys. This retains their nonempty-result semantics,
the original number of distinct contracts, and explicit explanatory comments.
Local focused checks verify both resolvers with the Python 3.12 signature
failure simulated, and check truth-value equivalence on empty and nonempty
mappings. Local Pylint and coherent Prospector still report 55 and 16
findings respectively before the unchanged exact reviews and controls.
The repaired source must pass all three computer5 jobs.

# R89 source candidate and verification scope

Researcher/requester: Anders Hellström  
Date: 2026-12-24  
AI disclosure: AI-assisted refactoring, source review, and preliminary
validation. The independent native validation runs, not this document,
determine whether R89 can be admitted.

## Baseline and scope

Compare with the admitted R88 source
`025f9a291ad1ce37a06ea93f3a8e6865517f9f25`, not the subsequent
administrative commits. This candidate descends from main's proof-layout
integration `d1251942736574cf3acaf98379dd37d2055c695a`. The Rocq,
Lean, and Isabelle subdirectories of `proofs/` remain intact; no proof
claim or proof body is changed by R89.

The Python inventory grows from 43 to 52 tracked files. All original
files remain analyzed, and the comparator accounts for every added
file. The independent 50% actionable reduction limits are 27 Pylint
and 12 coherent Prospector findings; the zero-actionable categories
must remain zero. The raw series and all deliberate controls remain
available. No analyzer configuration or diagnostic rule is changed.

## Refactoring boundaries

- Split event and moment input normalization, Hoeflin threshold
  calculations, IQ difference block processing, publication moment
  tables and recorded-run discussion, report document inspection,
  optional Dask distributed execution, parser namespaces, and fixture
  interfaces along existing responsibilities.
- Use immutable typed request records for `sequential_iq_fields`,
  `moment_estimates`, and `simulate_block`; update all repository
  callers. These Python call signatures intentionally change; CLI
  options, result structure, numerical formulas, and recorded
  simulation values remain unchanged. The moment request contains
  caller-owned input sequences and mappings and is shallowly immutable.
- Bind the existing synchronous distributed client and diagnostic
  factories without starting work outside their original contexts.
- Retain all distinct contracts, their explanatory comments, and
  the deliberate negative controls. Use the already supported typed
  tuple policy construction where Mypy cannot resolve comprehensions
  in NamedTuple defaults. Compare each original predicate and its type
  annotation by location-independent AST before accepting the move.
- Carry forward only prior individually reviewed diagnostic anchors
  when the exact reviewed class or expression is unchanged. Historical
  source-bound review records remain in the register.

## Preliminary checks and recorded experiment

Local exploratory validation reported 163 passing tests and 232 named
functions with 3,707 distinct Deal contracts (minimum 15); 52 analyzed
Python files and no structural coverage defects. The final native
Computer5 workflow must establish the exact source-locked full gate
before Computer10 is asked to validate.

The independent comparison of the pre-record and post-record numeric
call boundaries included 30 serialized result records: three sequential
IQ transformations, three moment estimates, and 24 IQ block-worker
outputs covering seeds 0, 19, and 2^64-1 and the selected modes and
boundary cases. Their complete JSON byte streams agreed, with SHA-256
`c979992c1b6baa541eef6b62c50d5670a7d4b81d1e62ae3b7b5e789fd470e43d`.
This finite comparison supplements the regression tests; it is not a
proof of equivalence for every input.

No new production Dask simulation was executed in this source cycle.
The IQ discrepancy simulation book was rebuilt to include line-numbered
source for the extracted IQ worker and the entry point. Its numerical
campaign evidence and all recorded seed and observation data remain
unchanged. The rebuilt 29-page PDF has SHA-256
`941838a52ded9c1004cc77b3ea61b39ac1237e02090c9377b52380285055470a`.
The local XeLaTeX build succeeded, with local driver/configuration
warnings; this is not a fresh verification of the reported experiment.

## Admission condition

This is a candidate, not an accepted baseline. Require all three
Computer5 self-hosted workflow jobs to succeed on the same commit,
including the complete actionable comparison with accepted R88. Then
execute the independent pinned-commit native validation on Computer10.
Do not admit the candidate until both sources of evidence agree.

## First computer5 run and exact corrective follow-up

[Run 51479181087](https://github.com/AndersH3/composite_iq_checked_claims/actions/runs/51479181087)
validated initial candidate `0e8400bc2d70bf02f7b4181adb4b75243e0b5000`.
Python 3.12 static Deal lint and the Python 3.13 runtime job succeeded,
including 163 tests and all three Dask scheduler smoke runs. Extended
analysis confirmed the Prospector raw/coherent counts (553/18), all
strict Mypy/Deal-compatible type checks, Flake8, and BasedPyright's
exact deliberate control. Its full gate failed before comparison:
five decorator explanations had fewer than five words, and Bandit
1.9.4's informational progress output for more than 50 files prefixed
the JSON stream.

The corrective follow-up expands those five comments without changing
either Python AST. Bandit uses its quiet output mode to prevent the
progress display from corrupting its JSON; the source inventory,
security checks, severities, thresholds, and original exit-code/JSON
validation remain unchanged. A local comparison confirmed all three
Bandit findings exactly, and the quiet output is valid JSON with no
scan errors. The exact comment gate now reports 3,707 of 3,707 documented
decorators. The failed run and its native evidence remain preserved.
The corrected commit still requires all three native jobs and the
actual R88 comparison before independent Computer10 execution.

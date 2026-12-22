# Expanded Python static analysis

**Researcher/requester:** Anders Hellström.

> **AI disclosure:** AI-assisted configuration and integration. Tool installation, execution and findings must be verified on the pinned Python 3.13 environment. No clean static-analysis result is claimed before actual execution.

Install the standalone analyzers alongside the existing tested Deal environment, and isolate Prospector's aggregator dependencies:

```bash
.venv/bin/python -m pip install -r requirements-analysis.txt
python3 -m venv .venv-prospector
.venv-prospector/bin/python -m pip install -r requirements-prospector.txt
.venv/bin/python -m pip check
.venv-prospector/bin/python -m pip check
make static-analysis PYTHON=.venv/bin/python
```

All ten requested tools scan the tracked Python inventory, including tests and fixtures. The requirements files retain the existing runtime/Deal/Astroid pins. At R22 all ten tools completed successfully in baseline mode on computer10, including the independently controlled strict type checkers. Transitive packages are recorded using pip freeze. No runtime pin is upgraded intentionally.

| Tool | Report | Initial policy |
| --- | --- | --- |
| Pylint | Full default messages, score and reports | Full report baseline; separate errors-only gate; fatal/usage errors fail |
| Flake8 | Default style and Pyflakes rules, McCabe threshold 10 | Baseline |
| Pyflakes | Independent binding/import scan | Gate (zero findings required) |
| Bandit | All severity/confidence levels in JSON | Baseline; separate high-severity/high-confidence gate |
| Vulture | Unused-code candidates, confidence >=60 | Baseline; dynamic uses need review |
| Radon | CC, MI, raw and Halstead JSON metrics | Metrics; errors fail |
| Prospector | High strictness, test and doc warnings, unblended JSON | Baseline; tool errors fail |
| Ruff | E/F/W/I/UP/B/S/SIM/C90 JSON | Baseline; F63/F7/F82/B905 and unconditional syntax-error correctness gate |
| BasedPyright 1.40.2 | Strict Python 3.13 JSON; explicit and inferred Any diagnostics | Baseline; positive/negative controls and complete scan mandatory |
| Mypy 2.4.1 | Strict Python 3.13, unreachable code and Any from untyped imports | Baseline; positive/negative controls and complete scan mandatory |

`make check` includes the extended suite in addition to all previous Deal checks and runtime tests. `make static-analysis` runs only the extended checks. `make static-analysis-strict` additionally fails on any baseline finding; Radon measurements themselves are not findings. No automatic edits or baseline-wide suppression. Strict mode is deliberately not the initial default because existing findings have not yet been triaged. Review each warning, especially Dask delayed objects, public compatibility imports, pytest fixtures and security warnings about deliberate test assertions or seeded numerical simulation. A heuristic finding is not proof of dead code or exploitability.

The runner checks that every requested distribution is installed, validates machine-readable output, and retains native stdout, stderr, exit codes, tracked source list, Git commit/status, and package environments under `.analysis-results/` (override with ANALYSIS_OUTPUT). CI uploads that directory even on failure. The CI job is independent of the existing Deal and Dask test jobs. Only the existing mandatory Deal audit interprets the deliberate DEL012 fixture as a negative control. Flake8 loads the Deal plugin automatically, so it reuses the existing `compile_fixed_locations` compatibility helper and runs serially to retain the process-local patch. Its output excludes the duplicate DEL rule family, which the independent mandatory Deal audit checks in full. Other Flake8 rules and all tracked Python files remain in scope.

Initial correctness/security gates are intentionally narrow, not a claim that all other issues are harmless. Establish the first diagnostic baseline, refactor genuine defects, and tighten the mandatory checks as findings are resolved. A zero exit from baseline mode is not proof that all ten analyzers reported no findings. No new mathematical proof development is authorized by this tooling change.

## Current remediation target (R83 onward)

The objective is at least 50% measured net reduction in annotated
BasedPyright errors per successful full validation cycle, relative to
the last successful baseline. An odd baseline rounds down the maximum
remaining errors. For R45's 680 errors, R46 must report at most 340.
See the R83 entry and AGENTS.md; the absolute targets in older entries
are historical records, not current policy.

## Initial diagnostic triage

At 42a1814 all eight tools installed successfully. Seven completed their scans; the Flake8 traceback identified Deal's synthetic AST range error in its automatically loaded plugin, not a native Flake8 defect. The runner now reuses the same location-only compatibility function as the standalone Deal lint, without modifying the installed package. Pyflakes identified ten intentional re-exports in reporting/statistics.py (now explicitly declared in __all__) and one unused math import in a test (removed). Vulture identified the pytest fixture contracts_enabled, two deliberate lint-fixture functions, the dynamically loaded compile_fixed_locations helper and MOMENT_RTOL. Retain the first four; review references to the constant before removal. These changes are pending execution regression. Full native analysis findings remain necessary before broader refactoring.

## R4 regression and strengthened gates

At 6108e96 the complete make check passed. All 26 positive Deal inputs were clean, the negative control was detected, 140 named functions retained 2232 contracts, and all 122 runtime tests passed. All eight analyzers completed. The R4 archive shows zero Pyflakes findings, zero Pylint E-category messages and zero Ruff B905 findings, so those previously clean categories now become mandatory gates. Full Pylint/Ruff diagnostic reports remain available and no style or security rule is silently suppressed. Radon metrics are still not pass/fail complexity thresholds. The new gates must be validated on the next run.

## R18 independent static type checking

Both BasedPyright and Mypy run from the same Python 3.13 virtual environment as NumPy, SciPy, Dask and Deal. The independently implemented checkers complement each other; neither proves program correctness. BasedPyright extends Pyright, and its PyPI distribution includes the checker rather than fetching an npm package on first execution. Versions are pinned in requirements-analysis.txt.

The root pyrightconfig.json uses strict mode plus explicit and inferred Any checks and rule-specific ignore comments. The root mypy.ini uses strict mode, unreachable-code diagnostics and disallows Any from unresolved type imports. No blanket missing-import or untyped-code exemptions are added. Mypy checks the core/test files together and standalone analysis scripts separately to avoid duplicate module names in hyphenated directory trees. Both checkers receive the tracked source inventory; diagnostics, package versions, and control results are retained alongside the other tools.

Mandatory generated positive and negative controls verify that each installed checker accepts an integer assignment and rejects a string assigned to an integer with the expected assignment diagnostic. Tool failures and incomplete scans fail baseline mode; ordinary repository type findings are initially retained as a baseline and fail strict mode. Establish a measured baseline, then resolve genuine defects, add specific types (including TypedDict and NumPy array types where appropriate), and tighten type-checking gates. Never use Any, cast, ignore comments, or weakened rules merely to achieve a clean result.

Reference documentation: https://docs.basedpyright.com/ and https://mypy.readthedocs.io/en/stable/.

## R22 library-assisted type refinement

The analysis environment now pins the official scipy-stubs distribution at
1.18.1.1, matching the existing SciPy 1.18.1 runtime. The runner records its
installed package metadata and rejects a missing stub package. Runtime
dependency pins and the two strict type-checker configurations are unchanged.

The canonical finite_real predicate exposes successful validation using
typing.TypeGuard[int | float]. This is one-way narrowing: rejection does not
imply a nonnumeric input because nonfinite numbers are rejected too.
Use existing typed named predicates at checked boundaries rather than
duplicating validator logic or adding unreviewed casts.

The Deal documentation also describes its optional deal.mypy plugin:
https://deal.readthedocs.io/details/contracts.html#typing
Compatibility with the pinned Mypy 2.4.1 and the repository's contract
signatures still requires an isolated validation run before enabling the
plugin in mandatory checks. BasedPyright remains independently configured.
Installing additional stubs can expose previously invisible type errors;
compare actual diagnostic categories rather than interpreting an increase
as proof of a runtime regression.

## R23 staged strict-type enforcement

R22 verified the Hoeflin calculation entry point with zero Mypy diagnostics.
The runner now requires this entry point to remain clean, even in baseline
mode. Other Mypy entry points and BasedPyright retain their full diagnostic
reports and existing strict-mode behavior. A clean Hoeflin invocation is
not evidence that its BasedPyright scan or the entire repository is clean.

The R22-resolved optype and numpy-typing-compat versions are pinned and
recorded alongside scipy-stubs. Report formatting, CSV/TeX writing and
provenance serialization use standard typed read-only interfaces. Existing
runtime contracts still enforce the concrete container requirements.
No cast, Any exemption or weakened checker configuration is introduced.

## R26 experimental evidence and R27 contract-aware verification

At d5046f8, computer10 completed all ten mandatory static-analysis
gates, 127 runtime tests, and the structural audit of 150 named Python
functions carrying 2398 Deal contracts. Both strict ordinary Mypy
calculation entry points (Hoeflin and Towers) were clean. The ordinary
Mypy scans reported 236 distinct error lines and BasedPyright reported
10475 errors across 27 tracked files.

The separate probe established that Deal 4.24.6's upstream Mypy plugin
runs with Mypy 2.4.1 on Python 3.13.5. The copied contracted division
fixture passed both configurations. Changing a single float validator
from hex() to upper() was accepted by plain Mypy but rejected by the
plugin with exactly one attr-defined error. The Hoeflin and Towers
plugin scans reported 23 and 50 errors respectively, including 11 shared
diagnostics in the numeric library. All eight invocations had empty
stderr. These are type-checking findings, not proven runtime defects.

R27 adds four independent Deal-enabled Mypy invocations over the same
tracked inventory and strict options as ordinary Mypy, using a generated
configuration and the repository's test import path. Existing ordinary
Mypy and BasedPyright policies remain unchanged. The two new mandatory
controls must accept the maintained positive fixture and reject its
isolated invalid validator for precisely the expected float attribute
error. The complete plugin scan is a baseline in ordinary mode; its
findings fail strict mode. Incomplete scans, checker crashes and failed
controls fail either mode. No blanket exemptions, unchecked casts or
local replacement Deal stubs are added.

The plugin may expose unsupported callable signatures or inference
limitations as well as real mistakes. In particular, check defaulted and
keyword-only ensure validators against actual runtime behavior before
changing them. The finite_real postcondition now independently checks
numeric membership before its bounds comparison; no accepted input
domain changes. R27 repository-wide execution remains to be validated.

## R27 validated baseline and R28 contract-boundary refinement

Computer10 validated commit 835d5872deaa7f7a065be89cc531670df6b98d39
with 127 passing tests, 150 named functions, 2398 Deal decorators,
and all 12 mandatory static-analysis gates passing. BasedPyright found
10472 errors across 27 source files. Ordinary Mypy found 235 distinct
diagnostic lines (232 in the core invocation); Deal-enabled Mypy found
433 aggregate error lines, 385 distinct, across the same four scans.
The latter is a separate baseline, not a regression in ordinary Mypy.
Both clean ordinary-Mypy entry-point gates remained clean. The complete
verification took 206.66 seconds with peak RSS 740232 KiB and zero swaps.

R28 strengthens local runtime shape guards inside Hoeflin and lint
acceptance postconditions so a successful result must establish the
original assertions without assuming another decorator has narrowed
the input. The validators still accept arbitrary objects and reject
malformed values. Fixture ensure signatures allow positional result
arguments as expected by the upstream plugin without changing the
predicate expressions. AST metadata repair uses setattr only after
the existing location-presence and range checks.

Regression tests exercise supported Hoeflin outer containers, malformed
row contents and malformed JSON diagnostic elements. All existing
decorators remain; no new named function is introduced. Defaulted
ensure signatures in the seed and moment utilities remain unchanged
pending a dedicated compatibility check. Repeated shape checks are
candidates for extraction into reusable contracted predicates once a
sound shared type boundary is established. No changes to analyzer
policies, numerical calculations, or published data are intended.
R28 execution on computer10 remains pending.

## R28 measured results and R29 reusable schema guard

Computer10 validated 486151ff98ecbc6228a5086fd7b494c9486a9771:
131 passing tests, 150 named functions, 2398 Deal decorators, all
12 mandatory gates passing, and all eight report template checks clean.
The full check took 207.27 seconds with 739032 KiB peak RSS and no swaps.
Ordinary Mypy reported 234 distinct error lines (231 core); Deal-enabled
Mypy reported 383 aggregate and 335 distinct lines (293 core).
The latter decreased from 385 distinct lines in R27. BasedPyright rose
from 10472 to 10495 errors. The regression must not be hidden by weakening
its configuration. Both ordinary-Mypy standalone calculation gates passed.
The Hoeflin source itself was clean in the plugin invocation; its nine
remaining errors were in the shared seed validator.

R29 reuses the existing Towers scalar-row validator as a TypeGuard for a
read-only Sequence of Mapping records. Its private positional argument
order changes to put the narrowed rows first; all in-module callers are
updated. The generic check deliberately does not assert that every cell is
numeric. Admission/grid probability assertions retain their own numeric
domain checks and reuse the named schema predicate. The body rejects
non-exact-string row keys, in accordance with its existing key contract,
and the grid validator explicitly rejects nonfinite or textual published
probabilities, as required by its existing postconditions. Additional
regression assertions cover supported list/tuple inputs, empty row sets,
malformed headers, scalar domains and malformed model-specific records.
No numerical reference formulas or persisted evidence change.

The defaulted seed-contract signatures are not blindly rewritten:
upstream Deal 4.24.6's explicit validator implementation calls the
validator with the original positional and keyword arguments. Removing
default values can therefore change valid runtime calls. Further plugin
compatibility work must preserve that behavior. R29 remains to be
validated on computer10, including the effect of the shared predicate
on both static checkers and runtime contract execution.

## R29 measured results and R30 defaulted-signature investigation

Computer10 validated 3d1d3d05a5cba23ad2488b2cb4a3666e91b948c9:
131 passing tests, 150 named functions, 2398 Deal decorators, all
12 mandatory gates passing, and all eight report template checks clean.
Full verification took 208.09 seconds, with peak RSS 743788 KiB and no
swaps. BasedPyright found 10460 errors. Ordinary Mypy found 235 distinct
error lines (232 core). Deal-enabled Mypy found 347 aggregate and 299
distinct error lines (294 core). The Towers plugin invocation decreased
from 48 to 11 findings, eliminating all 37 schema-related diagnostics.
Its remaining two local diagnostics concern the defaulted joint_tail
ensure validator; the other nine originate in library/python/numeric.py.
One additional ordinary-Mypy diagnostic arose in the malformed-input
regression code. Both clean ordinary-Mypy entry-point gates passed.

R30 expresses seven result-only moment invariants using deal.post instead
of deal.ensure. The predicate expressions, public default arguments,
sampling formulas and aggregation order remain unchanged. The existing
contract counts are preserved. The heterogeneous malformed row tests
now explicitly annotate their loop variables as object.

Inspection of upstream Deal 4.24.6 (deal/mypy.py, _handle_ensure)
shows that the signature hook appends a required positional result to
the wrapped function's argument kinds, even if the input signature ends
with optional positional parameters. Deal actually passes the result
as a keyword. The invalid inferred signature explains the observed
lambda diagnostics but does not establish that every remaining diagnostic
is a false positive.

scripts/probe_deal_ensure_signature.sh compares the installed plugin
against an isolated copy with one targeted signature-hook change:
append a required keyword-only result for functions with optional
inputs. Nondefaulted signatures and all other hooks remain unchanged.
The probe reuses the fully contracted division control, adds an input
default in temporary copies, and mutates one ensure validator to call
the nonexistent float.upper method. Only positive controls execute.
It also tests the copied seed validator with a keyword-only result
and verifies both runtime call styles and boundary behavior. The
installed package, tracked Python inventory, mandatory analysis
configuration and checker rules remain untouched. A successful
experiment requires positive cases to pass and both negative cases
to fail specifically on float.upper, not simply lower diagnostic counts.
The experimental patch is not adopted by the production runner.
R30 and the probe remain unvalidated on computer10.

## R30 measured results and R31 typed execution evidence

Computer10 validated f8797616be4249907ae5a2116792a9c99f3eac1e:
131 passing tests, 150 named functions, 2398 Deal decorators, all
12 mandatory gates passing, and all eight report-template checks clean.
The full check took 207.03 seconds, with 738576 KiB peak RSS and zero
swaps. BasedPyright reported 10445 errors. Ordinary Mypy reported 233
distinct diagnostic lines (230 core); Deal-enabled Mypy reported 317
aggregate and 283 distinct lines (278 core). The shared moment library
had 16 contract-aware errors, down from 30 in R29. Both ordinary-Mypy
standalone calculation gates remained clean. These findings remain
baseline diagnostics, not a certificate of repository-wide type safety.

The separate ensure-signature probe archive was not supplied with the
R30 verification archive. The experimental plugin correction therefore
remains unvalidated and is not adopted by the mandatory runner.

R31 adds typed records for the document-build evidence and final
revision manifest, preserving the existing JSON field names and
values. The successful CLI exit's output-file assertion is now a
result-only postcondition rather than an ensure validator with an
unused optional argv argument. The manifest's nonempty report check
returns an explicit Boolean. The actual document builds and visual
inspection remain outstanding.

The dry-run simulation estimator now accepts a typed PlanConfig and
returns an ExecutionPlan. The full SimulationConfig extends the plan
inputs with the existing replicate, memory and dependency-version
fields. Regression assertions confirm that the estimator preserves the
configuration object, actual task cardinality and per-case sample
count. The typed records are annotations, not new serializers or
changes to the sampling engine. No numerical formulas, persisted
evidence, proof code or checker rules are changed. Runtime and
static-analysis validation of R31 on computer10 remains outstanding.

## R31 validated results and R32 corrected Deal type checking

Computer10 validated a0a13cf1b745b868ea34b5fc2343aacf52aa5630:
131 tests, 150 named functions, 2398 decorators, minimum 15 structurally
distinct contracts, 12 mandatory gates, and eight report-template checks.
The full check took 208.53 seconds, with 727528 KiB peak RSS and no swaps.
BasedPyright reported 10395 errors, ordinary Mypy 225 distinct lines
(222 core), and unmodified Deal-enabled Mypy 278 distinct lines
(312 aggregate, 273 core). Both ordinary-Mypy calculation gates passed.

The separate R31 signature probe ran fourteen checker invocations with
empty stderr. Upstream versus corrected error counts were respectively
0/0 for ordinary positive, 1/1 for ordinary negative, 20/0 for defaulted
positive, 20/1 for defaulted negative, 18/0 for keyword-only seeds,
11/9 for Towers, and 16/0 for the moment library. The corrected negative
controls each identified precisely the nonexistent float.upper attribute.
Both defaulted-argument runtime controls passed. The remaining nine
Towers diagnostics were in the unchanged seed-validator source, not
the calculation script.

R32 adopts the tested required keyword-only result in all nine seed
ensure validators, without changing the function's offset default or
predicate expressions. The shared preparation script verifies the exact
R31 upstream and corrected plugin SHA-256 digests, produces an isolated
copy and patch evidence, and generates defaulted controls from the
maintained division fixture. It is shared by the standalone probe and
the static-analysis runner, and ShellChecked before invocation. The
installed Deal package is never edited.

The original upstream Mypy scans and all twelve existing gates remain.
A separate corrected-plugin scan covers the complete tracked Python
inventory with the same strict Mypy options. Four positive/negative
static controls, one positive runtime control, two calculation-script
gates, and one shared moment-library gate add eight mandatory checks.
The latter three code gates are prospective and must be validated at
R32. Corrected core and IQ-differences scans initially retain findings
as a separate baseline. Strict mode continues to fail for findings
from either plugin, including known upstream inference limitations.
The correction is not a proof of the soundness of every conceivable
validator signature. No blanket ignores, unchecked casts, changes to
numerical formulas, or modified installed packages are introduced.
A different installed upstream plugin digest deliberately fails closed
until its compatibility is independently assessed.

R32 execution on computer10 remains outstanding. Full-scale simulation
execution, PDF generation and inspection, merge integration, and further
Rocq proof work remain separate pending tasks.

## R32 measured results and R33 Dask import and interval refactoring

Computer10 validated a6073a6623d6046b5c481ce215c4c4b61675ca4a:
131 passing tests, 27 Python files, 150 named functions, 2398
decorators, minimum 15 structurally distinct contracts, all 20 mandatory
gates, and eight report-template checks. The full check took 272.62
seconds with peak RSS 738984 KiB and zero swaps. The upstream and
corrected plugin hashes matched. Ordinary Mypy reported 225 distinct
diagnostic lines (222 core), BasedPyright 10395 errors, upstream
Deal-enabled Mypy 287 distinct lines (339 aggregate, 282 core), and the
corrected plugin 241 distinct lines (238 core). The nine additional
upstream diagnostics relative to R31 follow the keyword-only seed
signature change; the corrected seed diagnostics are zero. Both
calculation entry points and the shared moment library passed the new
corrected-plugin gates, as did four static controls and the positive
runtime control. The corrected count is a separate R32 baseline.

R33 imports delayed, compute, and HighLevelGraph from their defining
Dask modules rather than relying on package-root implicit re-exports.
The same scheduling calls, arguments and graph operations are retained
in the simulation, report-build and regression code. Report-build
version metadata now uses importlib.metadata.version, consistent with
the installed-distribution metadata already used by simulation runs.
The external compute function remains untyped upstream; changing its
import cannot by itself resolve that obligation.

The simulation CLI's redundant success ensure is replaced with a
postcondition preserving the analysis-directory inventory; a dry run
does not need the retained manifest to exist. Result-independent
postconditions in the block-scale regression use deal.post, while the
CLI's input-dependent validator uses a required keyword-only result.
The three Wilson bound validators now independently establish that
endpoints are defined before ordering them; the zero-denominator
branch and SciPy computation remain unchanged.

scripts/validate_refactor.sh is a versioned, reusable validation entry
point accepting a numeric revision argument. It does not perform Git
pulls or modify the branch and retains diagnostic evidence on analyzer
or test failure. Callers must ShellCheck and syntax-check it before
execution. No new Python functions, reduced contract counts, checker
exemptions or changes to published data are intended. R33 has not yet
been executed on computer10. In particular, the defining-module Dask
imports and updated contracts require runtime regression validation.

## R33 measured results and R34 typed lazy graph interfaces

Computer10 validated ae0080aa9ee1e8d01f8169462ffe7bbd16a8551b:
131 passing targeted and full-suite tests, 27 Python files, 150 named
functions, 2398 decorators, minimum 15 structurally distinct contracts,
all 20 mandatory gates, and all eight report-template checks. The full
check took 269.98 seconds with peak RSS 742648 KiB and no swaps.
BasedPyright reported 10326 errors across all 27 files. Ordinary Mypy
reported 190 distinct error lines (189 core and one in the IQ simulation).
Upstream Deal Mypy reported 290 aggregate and 238 distinct error lines
(235 core). Corrected Deal Mypy reported 190 aggregate/distinct lines.
Its core diagnostic lines exactly matched ordinary Mypy, not just
the count. This agreement does not certify validator type correctness.
The corrected-plugin controls, runtime test and all three previously
clean code gates passed. The one IQ entry-point error is an untyped
external Dask compute call. The corrected core still includes 78
missing-function-annotation and 75 untyped-call diagnostics.

R34 introduces GraphConfig as the minimal typed mapping for the sampling
inputs of both Dask engines. PlanConfig extends it with the existing
scheduler/resource fields and SimulationConfig continues to extend
PlanConfig. All six graph builders declare list[Delayed] results and
the Towers builders accept a Delayed reference. This records graph
construction rather than promising a resolved numerical record type.
No sampling formula, seed, scheduling argument, or contract expression
in those builders is changed. The scaled-block and small-array regression
inputs use the shared schema; deliberately out-of-domain seed cases
remain tested with the same values.

Ten contract-auditor tests declare their Path and ModuleType fixture
arguments and None return type. Their result-independent protected-input
and protected-history checks become postconditions without changing
their predicates. Dynamically loaded module attributes remain a type
boundary; the ModuleType annotations are not proof that those attributes
have the intended signatures. The exact sequential regression declares
Fraction input and expected-result types, reads the four TypedDict fields
using literal keys, and retains the intentionally invalid runtime calls
via inspect.signature binding (an explicitly dynamic argument boundary,
not static verification of those invalid arguments). The existing
numerical assertions and expected exceptions remain intact.

R34 has not yet been executed on computer10. All 2398 decorators are
intended to remain, and no type-checker configuration or gates have been
weakened. The new annotations may reveal previously latent findings.
Full-scale simulation runs, report regeneration/inspection, integration
with main, and subsequent Rocq formalization remain outstanding.

## R34 measured results and R35 publication and numeric-boundary typing

Computer10 validated a2e9a16e345cf9b7a33a530f7756deb114e3744a:
131 passing targeted and full-suite tests, 27 Python files, 150 named
functions, 2398 decorators, minimum 15 structurally distinct contracts,
all 20 mandatory gates and eight report-template checks. Full verification
took 269.97 seconds with peak RSS 738696 KiB and zero swaps.
BasedPyright reported 10092 errors across all 27 files. Ordinary Mypy
reported 154 distinct lines (153 core and one IQ entry-point error).
Upstream Deal Mypy reported 258 aggregate and 206 distinct lines
(203 core). Corrected Deal Mypy reported 158 aggregate/distinct lines
(157 core and one IQ entry-point error). Four additional corrected
diagnostics arise from two result-independent integrity ensure
validators on the newly typed small_config fixture. The contract-auditor
and exact sequential regression modules were clean in both ordinary
and corrected Mypy. All previously mandatory controls remained clean.

R35 replaces those two result-independent ensure validators with post
validators, retaining their expressions. The static-lint regression
fixtures and tests also receive explicit parameter/return annotations,
with the shared LintReport schema for the original control evidence.
Deliberately corrupted control records are separate raw object-valued
mappings. Dynamically imported module attributes remain incompletely
typed; the annotations do not constitute independent proof of their
signatures.

The shared provenance module owns InputDigest, re-exported by the
document-only builder for compatibility. AssetBuild and SimulationPDF
describe the two existing terminal task record shapes; SimulationRun
describes the final campaign manifest. The file keys, schema identifiers,
and hash calculation are unchanged. An invalid resolved PDF path is
explicitly rejected rather than coerced. write_assets now declares its
output schema but still needs a fully typed input record and numeric
cell accessors. No new serialization format is introduced.

The statistical summaries and pooling checks exclude bool before
testing numeric ABC membership. Count bounds are compared using Python
integers after Integral membership, avoiding mixed NumPy signed/unsigned
comparison behavior. This is a domain-validation change, not a change
to the statistical estimators. The existing zero-event and nested-tail
tests compare ordinary and NumPy integer reductions and reject Boolean
and oversized unsigned counts. The change assumes standard Integral
implementations with exact int conversion; behavior of adversarial
custom virtual Integral subclasses is not established.

R35 has not been executed on computer10. The existing 2398 contract
decorators and 20 gates are intended to remain; no checker settings,
published simulation data or formal proofs are changed. Complete
statistical input/result typing, dependency typing, full-scale simulation,
PDF regeneration and inspection, merge integration, and further Rocq
formalization remain outstanding.

## R35 failed lint and recovery revision R36 (R35b)

Computer10 attempted 28e8c551eeedba2c478e3f32005d3a064429859f.
The initial standalone Deal lint exited nonzero, with a traceback
ending in ModuleNotFoundError: No module named 'conftest'. Its per-file
isolation identified tests/test_dask_simulations.py. The positive scan
was incomplete (26 requested positive files, no emitted diagnostics);
the deliberate DEL012 negative control still produced its expected
diagnostic. The validation script preserved the failure archive and
returned status 2. Neither pytest nor the subsequent contract audit,
type checkers, report checks or other mandatory analyzer gates ran.
R34 remains the latest validated baseline; zero emitted diagnostics
from a crashed analyzer must never be interpreted as a clean scan.

The R35 conversion of small_config integrity ensures to concrete
postconditions exposed a missing test-support import path in the
standalone evaluator. R36 adds the repository-owned tests directory
to its bootstrap, independently of the inspected working directory,
and adds the corresponding path to the serial Flake8 Deal bootstrap.
The same actual postconditions and mandatory acceptance rule remain
enabled. No exception is swallowed or source file excluded. The real
static-linter regression now independently lints the affected source
and checks its exact path, successful exit, empty stdout/stderr and
empty diagnostic list.

R36 is a recovery revision, not a new numerical or proof milestone.
Use scripts/validate_refactor.sh 36 after ShellCheck and Bash syntax
validation so the failed R35 archive is preserved. All R35 changes
still require execution on computer10; any further evaluator or
runtime failure must be diagnosed rather than classified as a pass.
No fresh type-analysis counts are available for R35 or R36.

## R36 measured failure and R37 dynamic fixture recovery

Computer10 attempted 3a7ce1c797e9037c02d9a1295d03bdf4b041872d.
The standalone positive Deal scan no longer crashed: stderr was empty,
but it exited 2 with two DEL012 diagnostics in
tests/test_static_lint_contracts.py (lines 43 and 73). Both report an
inferred None at a return of load_script. The deliberate negative
fixture still returned exactly its expected DEL012 with exit 1.
The overall lint acceptance remained false and validation exited 2.
No subsequent tests, contract inventory, type scans or template
checks were reached. R34 remains the last fully validated baseline.

R37 uses the existing conftest dynamic-import contract convention:
the two module-interface post predicates become ensure predicates
with identical expressions and a result-only signature. This retains
the runtime return obligations, but no longer relies on the static
post evaluator's apparent approximation of dynamically loaded
modules as None. This is a targeted change in where those two
obligations are evaluated, not a claim of a repaired upstream
inference engine. Both fixtures now also explicitly reject a
non-module or missing/noncallable required interface before returning,
independently of runtime decorator activation. The tests check the
actual imported modules' names and canonical source paths, and the
standalone lint regression checks both affected test source files
with the existing fail-closed acceptance criteria. The R36 import
path correction and negative control remain in place.

The R37 changes have not been executed on computer10. No new type
analysis counts are available. Retain the R35 and R36 archives and
run scripts/validate_refactor.sh 37 after ShellCheck and syntax
validation. Do not treat a new positive-scan failure as an expected
negative. The R35 numerical and reporting changes remain awaiting
runtime validation.

## R37 validated recovery and R38 exact integer partitions

Computer10 validated 1829921a24e6d762d40cee644f92ee47035792fb:
131 targeted tests (22.69 s), 131 full tests (22.92 s), 27 Python files,
150 named functions, 2398 decorators, minimum 15 structurally distinct
contracts, all 20 mandatory gates and eight report-template checks.
The full make check took 282.86 seconds, with peak RSS 740868 KiB and
zero swaps. The positive Deal scan covered all 26 non-negative files
with zero diagnostics and empty stderr, and the negative control
reported the expected DEL012. R35 and R36 remain failed historical
runs. Ordinary and corrected Deal Mypy each reported 133 distinct
diagnostic lines (132 core and one IQ simulation entry-point finding).
Upstream Deal Mypy reported 233 aggregate and 181 distinct lines.
BasedPyright reported 9999 errors across 27 files. Both dynamic-module
fixtures and the NumPy integer count regressions passed runtime testing.

R38 annotates all nineteen existing numerical regression functions,
including deliberately invalid input parameters, and uses ordinary
result parameters for ensure validators with required input arguments.
The predicates and numerical assertions are retained. Dynamic module
attributes and Deal-generated test cases remain typing boundaries;
additional findings may arise when the bodies become fully checked.

R38 also extends R35 exact integer bound validation to conservation:
event_result and pool_rows sum validated Integral cells as Python
integers rather than permitting mixed NumPy signed/unsigned promotion
or fixed-width overflow. The event postconditions calculate joint and
conditional probabilities from the same exact integer counts and
denominators used by the implementation. The existing event regression
tests rejection of an oversized partition at the binary64 precision
boundary, without running a large simulation. A Boolean sample size
is explicitly rejected by the pooling domain check. The estimators,
sampling laws, confidence-interval algorithms, and valid ordinary
integer inputs remain unchanged.

R38 is committed for validation, not yet executed on computer10.
The 2398 contract decorators and all 20 mandatory gates are intended
to remain. No full-scale simulation, PDF regeneration, branch merge
or Rocq proof work is claimed in this revision.

## R38 measured results and R39 typed report-data boundary

Computer10 validated bfa35a876b72c836633946a54a12092f087a86ce:
131 targeted tests (22.93 seconds), 131 full-suite tests (23.12
seconds), 27 Python files, 150 named functions, 2398 decorators,
minimum 15 structurally distinct contracts, all 20 mandatory
gates and eight report-template checks. Full make check took
283.02 seconds with peak RSS 743748 KiB and zero swaps.
BasedPyright reported 9866 errors across 27 files. Ordinary and
corrected Deal Mypy each reported 115 distinct diagnostic lines
(114 core and one IQ simulation entry-point finding). Upstream
Deal Mypy reported 215 aggregate and 163 distinct lines. The
nineteen numerical regression functions now have no reported
ordinary or corrected Deal Mypy findings. The exact partition
regression at 2**53 passed. These counts measure analyzer findings,
not mathematical proof coverage.

R39 adds a single shared _numeric_fields helper with fifteen
distinct decorators. Its ordered projection preserves the original
finite Python integer and float values, rejects missing or private
requested keys, duplicate field names and nonnumeric observations,
and creates a separate mapping. Existing finite_real validation
is reused. Required report diagnostics and narrative calculations
use checked numeric values instead of treating arbitrary scalar CSV
cells as numbers. Historical defaults for absent diagnostic fields
are retained; explicitly malformed values are not accepted as
defaults. The existing scalar CSV projection still preserves
strings, Boolean cells, and None for serialization. The two
projections therefore have deliberately different domains.
Explicitly present numeric strings previously convertible by
float are now rejected in the affected diagnostic calculations;
this is intentional input-domain tightening, not a change to
the valid numerical evidence or report formulas.

The existing CSV regression exercises the new helper with an exact
integer larger than 2**53, field ordering, input preservation,
nonfinite values, strings, Boolean and None, absent/private keys,
and duplicate/empty selections. The retained Hoeflin byte-level
narrative and macro regression remains enabled.

AssetData specifies the terminal input record, preserving nested
JSON metadata and the existing optional provenance fields.
Configuration is a read-only Mapping at this boundary rather than
a second definition of SimulationConfig. The exact positive Python
integer trial, replicate and chunk counts are checked before file
creation, and are reused in the macro expressions. analyze_and_write
declares its resolved asset return and input types and constructs
the same AssetData mapping. The three project-specific table
writers and the heterogeneous statistical constructors still need
complete typing. No scheduler arguments, random streams, estimators,
published results or formal proofs are changed.

R39 has not been executed on computer10. Expected structural
inventory is 27 Python files, 151 named functions and 2413
decorators; all existing 20 mandatory gates are retained. The
new contracts, diagnostic selection logic, and typed boundary
require validation, including the retained-output comparison.
Full-scale distributed execution and regeneration/inspection
of all eight reports remain outstanding.

## R39 measured results and R40 typed project table writers

Computer10 validated ee75611b8adfd2c99327bb84e93e74863dff90a3:
131 targeted tests (22.86 s), 131 full-suite tests (22.78 s), 27
Python files, 151 named functions, 2413 decorators, minimum 15
structurally distinct contracts, all 20 mandatory gates and eight
report-template checks. Full make check took 286.56 seconds,
peak RSS 752780 KiB, zero swaps, exit 0. BasedPyright reported 9836
errors across 27 files. Ordinary and corrected Deal Mypy each
reported 93 distinct diagnostic lines (92 core and one IQ entry
point); upstream Deal Mypy reported 193 aggregate and 141 distinct
lines. The report-assets module decreased from 27 to six ordinary
and corrected diagnostics. The retained Hoeflin discussion and
macro byte comparisons and checked numeric projection tests passed.

R40 gives all three project-specific table writers explicit scalar
row and configuration interfaces. The Towers writer returns the
original selected rows and two integer extrema, rather than a new
record format. The table writers reuse _numeric_fields at numerical
conversion sites and retain existing float/int formatting and rounding.
The optional probability and phi cells still permit None, which
means undefined rather than zero. String labels are checked before
formatting; sequential modes must identify one of the four existing
laws. Both moment-table writers validate the base seed collection
and Python integer elements. Previously coercible text-valued numeric
cells and malformed tags are intentionally rejected. This does not
constitute full count-integrality validation: existing int conversions
of finite float-valued count cells still need a separate domain audit.

The existing small-graph regressions now exercise malformed Hoeflin
numeric cells, sequential law tags and Towers labels in separate
temporary directories, without modifying the original input records.
The retained Hoeflin regression additionally compares all six table
and CSV files byte-for-byte. Publication is not transactional: an
invalid record can still leave partial files in the chosen output
directory, as before. Tests deliberately use disposable directories.

R40 is committed for validation, not yet executed on computer10.
Expected inventory remains 151 named functions, 2413 decorators,
131 tests and 20 mandatory gates. No new analyzer counts, full-scale
simulation, report rebuild, merge or Rocq proof milestone is claimed.
The statistical constructors and external Dask typing remain open.

## R40 measured results and R41 exact integer report fields

Computer10 validated 8856aaabb23a52d8dc421a2d05750057ff1575fa:
131 targeted tests (23.39 seconds), 131 full-suite tests (23.40 seconds),
27 Python files, 151 named functions, 2413 decorators, minimum 15
structurally distinct contracts, all 20 mandatory gates and eight
report-template checks. Full make check took 286.23 seconds, with
peak RSS 727456 KiB, zero swaps and exit status 0.
BasedPyright reported 9661 errors across 27 files. Ordinary and
corrected Deal Mypy each reported 84 distinct diagnostic lines
(83 core and one IQ simulation entry-point finding). Upstream Deal
Mypy reported 184 aggregate and 132 distinct lines. The complete
reporting/assets.py module is now clean in ordinary and corrected
Mypy; its ten upstream Deal plugin diagnostics remain. All eight
retained Hoeflin byte comparisons and the three malformed table
input regressions passed.

R41 separates exact count and identifier projection from finite-real
projection. The new _count_fields helper has fifteen decorators
and preserves original nonnegative Python integer objects in a
fresh ordered mapping. It rejects fractional and integral-valued
floats, Boolean, text, negative values and missing/private columns.
Twenty-four int(_numeric_fields(...)) conversion sites are replaced,
including the Towers rare-count postconditions. This prevents silent
truncation and avoids passing integers through binary64. Unlike
_numeric_fields, the exact integer helper does not require that an
integer be representable as a finite float. The existing formatter
range contract still applies to displayed values. No count upper
bound, sample partition validity or positive sample size follows
solely from this helper; the statistical layer enforces those
separate obligations.

Regression assertions exercise exact formatting of 2**53 + 1,
preserved ordering and identity, zero and malformed counts, and
rejection of a fractional Hoeflin count by the actual table writer.
The Towers rare-count test independently inspects integer cell
types before calculating its extrema. The remaining three block
regression function signatures are annotated without suppressing
untyped external dependency calls.

R41 remains unexecuted on computer10. Expected structural inventory
is 27 Python files, 152 named functions, 2428 decorators, 131 tests,
20 mandatory gates and eight template checks. Existing published
simulation records contain Python integer counts; deliberately
rejecting integral-valued floats is a tightening of the accepted
input domain and requires regression verification. Publication
remains nontransactional. Statistical constructor typing, external
dependency interfaces, full-scale simulation, PDF regeneration
and inspection, branch integration, and Rocq formalization remain
outstanding.

## R41 measured results and R42 exact stream identity

Computer10 validated 1ae4557113fad4d401783c45f735e3baafdff408:
131 targeted tests (30.05 s), 131 full-suite tests (24.84 s),
27 Python files, 152 named functions, 2428 decorators, minimum 15
structurally distinct contracts, all 20 mandatory gates and eight
template checks. Full make check took 301.96 s, with peak RSS
748232 KiB, zero swaps and exit 0. Ordinary and corrected Deal
Mypy each reported 79 distinct diagnostic lines (78 core and one
IQ entry point); upstream Deal Mypy reported 179 aggregate and
127 distinct lines. BasedPyright reported 9722 errors, up 61 from
R40. The asset module increased by 61 BasedPyright findings,
the Dask regression module by five and the block-scale regression
module decreased by five. Across the repository, unknown lambda
types increased by 30. Both ordinary and corrected Deal Mypy
remain clean in the asset module. Exact count and retained Hoeflin
output regressions passed.

R42 extracts _sample_identifiers, a typed shared statistical
boundary with sixteen decorators. It normalizes Python/NumPy
Integral sample sizes, replicate indices and stream seeds into
exact Python integers, rejects Boolean values and checks size
at least two and nonnegative identifiers. Missing metadata is
not fabricated. Both statistical constructors and the pooling
routine reuse the same validator. The statistical boundary
accepts NumPy Integral values while the serialized report count
projection requires Python ints.

Pooling previously rejected duplicate replicate IDs but allowed
the same seed to be reused under distinct IDs within a case.
R42 explicitly rejects both duplicate identifiers and duplicate
stream seeds. This is necessary to avoid knowingly counting an
identical configured stream twice, but distinct seeds alone do
not prove stochastic independence or disjoint PRNG streams.
The pooled sample count and the corresponding conservation
contract use exact Python integer addition. Seed order is
determined by normalized replicate index. The previously
redundant replicate-count postcondition is replaced by the
distinct seed-cardinality obligation, without reducing the
contract count. The Gaussian models, estimators and intervals
are unchanged.

Regression coverage adds duplicate-seed, Boolean-replicate and
negative-seed cases to the existing moment-pooling test, a
duplicate-seed event-pooling assertion, exact normalization of
a NumPy unsigned identifier above 2**53, invalid metadata
rejection, and seed-order invariance. The two metadata fixtures
and five existing regression signatures receive explicit
annotations. The fixture integrity predicates become
result-independent postconditions, retaining their expressions.
Other statistical constructor signatures and heterogeneous
result records remain incompletely typed.

R42 is committed for validation, not yet executed on computer10.
Expected inventory: 27 Python files, 153 named functions, 2444
decorators, 134 parametrized test cases, 20 mandatory gates,
eight template checks. This is a deliberate input-domain tightening
for repeated seeds and malformed pooling identifiers; valid
existing distinct-seed inputs are intended to remain unchanged.
No published data, PDFs or Rocq proof files are modified. Full
simulation execution, PDF regeneration/inspection, branch
integration and subsequent proof work remain outstanding.

## R42 failed lint and R43 exception-domain recovery

Computer10 attempted d78a43a24f010f35639651f7128b1d5a0ce29490.
The positive Deal scan exited 2 with empty stderr and two DEL021
diagnostics in library/python/statistics.py, lines 142 and 251.
Both callers of _sample_identifiers declared ValueError, TypeError
and OverflowError, whereas the extracted helper additionally
declared KeyError. The intentional DEL012 negative control passed.
Validation exited 2 before pytest, the structural contract audit,
type analysis or report template checks. R41 remains the latest
fully validated baseline. Preserve the R42 failure archive.

R43 reconciles the exception domain at its source rather than
broadening the two statistical constructors' raises contracts.
The shared helper now looks up identifier fields with Mapping.get.
Absent and explicit None values both fail the integer-domain
check with ValueError in the undecorated body. When Deal is active,
its original key-presence preconditions can reject missing keys
before the body runs. No missing key becomes a default valid
identifier. The helper removes KeyError from its raises declaration
and retains its other fifteen decorators. The existing statistical
regression additionally tests removal of each of the three required
identifier fields. No diagnostic is suppressed or excluded.

R43 retains the R42 exact identifier normalization, duplicate-seed
rejection and all other R42 changes. Expected structural inventory:
153 named functions, 2444 decorators, 134 test cases, 20 mandatory
gates, eight template checks. These are targets, not new measured
results. Run scripts/validate_refactor.sh 43 after ShellCheck and
Bash syntax validation. No runtime verification of R42 or R43,
new analyzer counts, simulation rerun or Rocq proof completion
is claimed here.

## R43 validated recovery and R44 typed event-estimate kernel

Computer10 validated d1c0316ebcac44e6b12fc5c6e473e3857d79d545:
134 targeted tests (23.69 s), 134 full-suite tests (25.83 s),
27 Python files, 153 named functions, 2444 decorators, minimum 15
structurally distinct contracts, all 20 mandatory analyzer gates
and eight report-template checks. Full make check took 353.67
seconds, peak RSS 757264 KiB, zero swaps, exit status 0.
The positive Deal scan covered all 26 positive files without
diagnostics or stderr; the negative control retained DEL012.
The R42 exception-contract failure is resolved, and the exact
identifier and duplicate-seed regressions passed.

The R43 archive reports 75 ordinary and corrected Deal Mypy
diagnostic lines each (74 core, one IQ simulation entry point).
Upstream Deal Mypy reports 175 aggregate and 123 distinct lines.
BasedPyright reports 9723 errors across 27 files, including 5122
unknown-lambda, 2655 unknown-member and 932 unknown-argument
diagnostics. No diagnostic rule is disabled. The asset writer
remains clean in ordinary and corrected Mypy. These counts
are not proof coverage or a guarantee of correctness.

R44 separates the numerical event-estimate kernel from the
heterogeneous flat public record. EventEstimates is a TypedDict
containing the 27 existing derived fields, including exact integer
cells, floating probabilities and interval bounds, and optional
conditional probabilities and phi. The new _event_estimates
function has nineteen decorators, typed inputs and output, and
validates each Integral cell before exact conversion and sum.
It checks the partition length even if runtime preconditions are
disabled. The three model probabilities are required to be actual
Real values, excluding Boolean and text, before float conversion.
This tightens the earlier coercive input domain. Existing Frechet
bounds, Wilson and exact binomial intervals, conditional denominators,
and floating arithmetic expressions are retained. The original
event_result wrapper retains its metadata normalization, insertion
order and flat result format; the arbitrary-metadata wrapper itself
is still not fully typed.

The existing asymmetric conditional regression now compares all
27 kernel fields against the public wrapper, checks that metadata
is absent from the kernel, and exercises rejection of strings,
Boolean, None and NaN for each theoretical probability field.
The existing independent SciPy interval and conditional-denominator
assertions remain in place. No reports or retained data are altered.

R44 has not been executed on computer10. Expected inventory:
27 Python files, 154 named functions, 2463 decorators, 134 tests,
20 mandatory gates and eight template checks. The new kernel's
contract evaluation, typed body, stricter probability domain and
record equivalence require validation. No fresh type counts,
full-scale simulations, PDF builds, branch integration or Rocq
proof progress are claimed.

## R44 measured results and R45 typed common moments

Computer10 validated 1e794b0025e6e6f596887c6fab68755b5d93e95a:
134 targeted tests (29.03 s), 134 full-suite tests (27.57 s),
27 Python files, 154 named functions, 2463 decorators, minimum
15 structurally distinct contracts, all 20 mandatory gates and
eight report-template checks. Full make check took 336.75 seconds,
peak RSS 761364 KiB, zero swaps, exit 0. Both Deal controls passed.
The event-estimate kernel and invalid probability regressions passed.
BasedPyright reported 9796 errors across 27 files, up 73 from R43.
Its unknown-lambda diagnostics increased from 5122 to 5170.
Ordinary and corrected Deal Mypy reported 76 distinct lines each
(75 core and one IQ simulation entry point); upstream Deal Mypy
reported 176 aggregate and 124 distinct lines. All three distinct
Mypy counts increased by one. These regressions are reported
rather than hidden. The event kernel itself has no ordinary or
corrected Deal Mypy diagnostic.

R45 extracts the analogous _moment_estimates kernel and
MomentEstimates TypedDict with 21 fields, three exact integer
counts and eighteen floating-point fields. The kernel carries
eighteen decorators. It validates the real-domain magnitude and
nonnegative variance/MSE requirements before accepting the
binary64 representation, rejects nonfinite or nonreal inputs,
and normalizes nested tail counts as Python integers. Existing
SciPy interval methods, deterministic-law tolerance, and moment
formulas are retained. The outer moment_result wrapper preserves
the flat metadata format and the Hoeflin raw-mean SD and
sequential IQ rescaling. Its dynamic metadata interface remains
incompletely typed. The order of validation and metadata
serialization is changed, so multiple simultaneous invalid
inputs need not fail in precisely the former order.

The moment regression checks all common fields, allowing the
existing Hoeflin observed-SD scale conversion. It tests a
negative Fraction whose float representation is zero, and a
Fraction above the magnitude bound whose float representation
equals the bound. Text, Boolean, None and infinity remain
invalid observations. This preserves the original real-domain
constraints rather than weakening them to simplify typing.

R45 also adds an explicit merged-sample-size check to
finish_moment before its variance and MSE divisions. This
guards the numerical body independently of enabled contracts.
A semantically redundant mean-error postcondition is replaced
with exact rare-event count conservation. The block regression
checks a valid two-block finalization and rejects mismatched
sample-size metadata.

R45 remains unexecuted on computer10. Expected inventory:
27 Python files, 155 named functions, 2481 decorators, 134
tests, 20 mandatory gates and eight template checks. These
are structural targets, not measured results. No diagnostic
rule is disabled. The extraction does not yet complete typing
of the public summary wrappers, pooling or Dask worker
interfaces, and may introduce additional diagnostics. Full
simulation execution, PDF builds and inspection, integration
with main and Rocq formalization remain outstanding.

## R45 measured results and R46 event-block finalization

Computer10 validated 5262d4d07313eba1414b4a283612326d9552747f:
134 targeted tests (23.21 s), 134 full-suite tests (23.08 s),
27 Python files, 155 named functions, 2481 decorators, minimum
15 structurally distinct contracts, all 20 mandatory gates and
eight report-template checks. Full make check took 287.60 seconds,
peak RSS 761988 KiB, zero swaps, exit 0. The original-real-domain
moment regressions, block finalization regressions and retained
publication comparisons passed. Ordinary and corrected Deal Mypy
each reported 78 distinct diagnostic lines (77 core, one IQ entry
point); upstream Deal Mypy reported 178 aggregate and 126 distinct
lines. BasedPyright reported 9900 errors across 27 files, including
5242 unknown-lambda, 2693 unknown-member and 952 unknown-argument
diagnostics. Compared with R44, the three distinct Mypy counts
each increased by two and BasedPyright increased by 104. These
remain baseline findings, not successful strict type verification.

R46 annotates the event block completion interface using the
existing ReferenceData and EventCounts schemas and a heterogeneous
dictionary return. It constructs the known reference fields
explicitly and verifies the selected case identity. It checks
that every block contains exactly four nonnegative Python integer
cells, rejects empty blocks, and verifies the exact aggregate
sample size before calling event_result. The existing partition
contract now uses exact integer arithmetic and the output
conservation contract requires each cell to match the sum of
the corresponding block cells. The two probability range
contracts explicitly guard the types of their operands. No
decorator is removed or added. The public event_result wrapper
is still untyped; assigning its result to the annotated dictionary
does not prove its entire dynamic metadata schema.

The small block regression compares a known exact event partition
with its expected joint and union rates and rejects negative-cell
cancellation and an empty block that leave the aggregate partition
unchanged. It also rejects a mismatched declared sample size.
The block payload does not independently record the requested
size of each individual block, so valid individual cells and
aggregate size cannot establish per-block sample-size provenance.
Requiring Python int cells is consistent with the maintained
towers_block worker, but intentionally rejects noncanonical
external count representations.

R46 is committed for validation, not yet executed on computer10.
Expected inventory remains 27 Python files, 155 named functions,
2481 decorators, 134 tests, 20 mandatory gates and eight template
checks. No diagnostics are suppressed. Newly annotated interfaces
may expose further typing issues. No new full-scale numerical
campaign, PDF regeneration, branch integration or Rocq proof
milestone is claimed.

## R46 measured results and R47 typed statistical interfaces

Computer10 validated 9cb99c37b6642b3cf4d69d86ff11472ce2bba4a8:
134 targeted tests (23.37 s), 134 full-suite tests (23.85 s),
27 Python files, 155 named functions, 2481 decorators, minimum
15 structurally distinct contracts, all 20 mandatory gates and
eight report-template checks. Full make check took 288.49 seconds,
peak RSS 755864 KiB, zero swaps and exit 0. The event block
negative-cell cancellation, empty-block and aggregate conservation
regressions passed. BasedPyright reported 9890 errors across 27
files (5241 unknown-lambda, 2695 unknown-member, 951 unknown-argument).
Ordinary and corrected Deal Mypy each reported 77 distinct lines
(76 core, one IQ simulation entry point). Upstream Deal Mypy
reported 177 aggregate and 125 distinct lines. The successful
baseline gates do not establish strict type compliance.

R47 annotates event_result with Mapping[str, object] metadata,
Sequence[SupportsIndex] counts and dict[str, object] return.
SupportsIndex describes the statically indexable integer inputs;
the existing runtime kernel still enforces Integral membership,
excludes Boolean values and validates the partition. The wrapper
now independently requires complete Towers case metadata before
computing the estimates, even when Deal is disabled. The probability
and marginal postconditions retain their equations and explicitly
guard heterogeneous result field types. The public output is
intentionally not a closed TypedDict: it preserves arbitrary
JSON-compatible metadata as well as the existing flat fields.
The joint-rate contract uses the shared exact sample identifier
validator for its denominator.

The moment finalizer uses a constrained MomentKey type variable
for the integer Hoeflin key and (int, str) sequential key.
Its block statistics use the existing MomentSummary interface.
Its metadata and return remain heterogeneous mappings, and its
numeric contracts include explicit type guards. The worker
theoretical variance precondition now requires non-Boolean Python
int or float values, consistent with the maintained graph metadata.
That restriction tightens the former worker contract for external
noncanonical real representations. The public moment_result
wrapper itself remains untyped; typing the finalizer does not
prove its downstream dynamic metadata schema.

The conditional and zero-event regressions receive typed fixture
interfaces, validate the numeric types before ordering comparisons,
and check preservation of extra JSON-compatible annotations and
rejection of wrong-project or incomplete case metadata.
No new functions or decorators are introduced and no diagnostic
rules are suppressed. Existing probability and moment formulas
are unchanged.

R47 is committed for validation, not yet executed on computer10.
Expected inventory remains 27 files, 155 named functions, 2481
decorators, 134 tests, 20 mandatory gates and eight template checks.
New type findings may arise because heterogeneous record fields
are now exposed as object instead of untyped results. The public
moment constructor and pooling interface remain open, as do
external Dask typing, full-scale simulations, PDF builds and
inspection, main integration and further Rocq formalization.

## R47 measured results and R48 typed public moment constructor

Computer10 validated 62e0c240a2563502856f409371925085af540929:
134 targeted tests (23.44 s), 134 full-suite tests (23.52 s),
27 Python files, 155 named functions, 2481 decorators, minimum
15 structurally distinct contracts, all 20 mandatory gates and
eight report-template checks. Full make check took 284.30 seconds,
peak RSS 745036 KiB, zero swaps, exit 0. Both Deal lint controls
passed. BasedPyright reported 9797 errors across 27 files, including
5239 unknown-lambda, 2664 unknown-member and 924 unknown-argument
diagnostics. Ordinary Mypy reported 61 distinct diagnostic lines
(60 core and one IQ entry-point finding), corrected Deal Mypy 62
(61 core and one IQ entry-point finding), and upstream Deal Mypy
162 aggregate and 110 distinct lines. The extra corrected-plugin
finding was a comparison of a string-or-numeric fixture field to
an integer in tests/test_dask_simulations.py:309. R47 reduced the
ordinary, upstream and corrected distinct counts by 16, 15 and 15
respectively. These are baseline diagnostics, not strict verification.

R48 annotates moment_result with a heterogeneous metadata mapping,
object-valued observations, a sequence of count objects, and a
heterogeneous dictionary return. These input annotations intentionally
represent a validation boundary, rather than claiming that invalid
values cannot arrive. The established real and exact integer checks
remain in _moment_estimates. The public constructor independently
checks the project identity and common required keys. Hoeflin scale
and MSE targets must now be actual non-Boolean real values, not
coercible text. The body applies the existing raw-mean SD
transformation directly to the typed common estimate, retaining
the historical numerical expression. Sequential metadata indices
are checked with exact integer conversion and the existing affine
IQ transformation uses the normalized real model parameters.
The original flat record and arbitrary JSON-compatible metadata
are retained. The moment block finalizer calls this typed interface
directly.

All fifteen existing moment_result decorators are retained. The
three ensures with defaulted input parameters use a required
keyword-only result parameter, following the corrected Deal Mypy
convention previously validated for valid_seed_values. The upstream
plugin may still diagnose these signatures. Numerical result
comparisons now guard their heterogeneous operand types. The
regression suite checks default versus explicit argument equivalence,
metadata preservation, wrong-project rejection, and malformed
Hoeflin scale and MSE fields. Three existing tests receive typed
interfaces; the zero-event fixture precondition guards sample
size before comparing, and the corruption oracle checks cell
types before performing integer arithmetic.

R48 is committed for validation, not yet executed on computer10.
Expected inventory remains 27 files, 155 named functions, 2481
decorators, 134 tests, 20 mandatory gates and eight template checks.
No diagnostic rules are disabled. The stricter Hoeflin input
domain and changes in validation order require regression testing.
Typing the heterogeneous result may expose previously unchecked
operations. Pooling, long contract predicate extraction, external
Dask typing, full-scale simulation, PDF builds and inspection,
main integration, and Rocq formalization remain open.

## R48 syntax failure and R49 recovery

Computer10 attempted 06f8f65f1a349f3ea35143f3d5a97aa71217e9e9.
The R48 archive records a clean branch and exit status 2. The
positive Deal scan stopped with a Python SyntaxError at line 240
of library/python/statistics.py: the moment_result ensure
decorator containing all(...) was missing its outer closing
parenthesis. The isolated-file scan identified the affected
module; the DEL012 negative control still behaved as expected.
Neither pytest nor the structural contract audit or type analyzer
stage was reached. R47 remains the last fully validated baseline.

R49 corrects the malformed decorator, formatting the generator,
all call and decorator call with explicit closing delimiters.
Its predicate, argument defaults and required keyword-only result
parameter are unchanged. The corrected decorator was parsed and
compiled with Python ast.parse and compile in an isolated snippet;
the AST confirmed the required keyword-only result argument.
This is a syntax check of the changed decorator, not a full
repository compilation or runtime verification. The previous
text substitution failed to preserve the outer closing delimiter;
future Python edits should be parsed before committing.

No function, contract, estimator, dependency, diagnostic rule
or published evidence is removed or changed by this recovery.
Retain the failed R48 archive. R49 must pass the complete
validation pipeline on computer10 before further refactoring.
Expected inventory remains 27 Python files, 155 named functions,
2481 decorators, 134 test cases, 20 mandatory analyzer gates
and eight report-template checks. No new measured analyzer counts
or formal proof milestones are claimed.

## R49 validated recovery and R50 typed replicate pooling

Computer10 validated 8c4f8696874559270ba2d3b06b4572c7cb0a7864:
134 targeted tests (23.66 s), 134 full-suite tests (23.41 s),
27 Python files, 155 named functions, 2481 decorators, minimum
15 structurally distinct contracts, all 20 mandatory gates and
eight report-template checks. Full make check took 292.47 seconds,
peak RSS 756568 KiB, zero swaps and exit 0. Explicit Python
compilation and the two Deal lint controls passed. The syntax
failure in R48 is resolved.

The R49 archive reports 9665 BasedPyright errors across 27 files.
Ordinary and corrected Deal Mypy each report 43 distinct diagnostic
lines (42 core and one IQ entry-point finding); upstream Deal Mypy
reports 149 aggregate and 97 distinct lines. The ordinary and
corrected scans agree. The block_simulations and assets modules
are clean in both ordinary and corrected Mypy. These are baseline
counts, not strict type compliance.

R50 types pool_rows and its private moment helper. The grouping
keys are normalized Python integer indices or an integer pair and
mode string. Duplicate stream checks, sorted case order, original
metadata preservation and seed order remain. The moment helper
consumes the existing MomentSummary records rather than
duplicating their schema. The pool validates individual replicate
cells, normalizes Integral counts to exact Python integers before
checking their nesting, and reconstructs centered sums and
weighted squared errors in the same order for the canonical
int/float report records. The two-pass merge and public formulas
remain. Event cells are accumulated only after individual
partition validation. The aggregate result keeps its historical
heterogeneous dictionary schema. All existing decorators remain;
weighted moment conservation contracts now refer to sufficient
statistics at the changed private interface.

The public pool now independently rejects wrong-project input,
invalid case indices and malformed nested metadata containers.
Moment cells must be non-Boolean int/float values at this boundary,
as produced by the maintained summary constructors. This is a
deliberate tightening: some previously accepted noncanonical Real
inputs (for example Fraction) are rejected by the pool; callers
can use the public moment constructor to normalize them. The
constructor's wider checked real-number domain is unchanged.
This avoids changing the arithmetic silently by rounding such
values during pooling.

The existing simulation diagnostic task reuses the contracted
numeric and count projections from reporting/assets.py before
performing the same fixed-threshold checks. Existing tests now
check legacy flat-record equivalence, valid mixed NumPy integer
cells, rejection of a nonnested tail partition at 2**53, noncanonical
moment cells, and invalid metadata. The malformed-observation
test passes the three explicit arguments instead of an ambiguous
keyword dictionary. The exact-count regression is not a claim
that the earlier mixed-type comparison fails on every NumPy version.

R50 is committed for validation, not yet executed on computer10.
Expected inventory remains 27 files, 155 named functions, 2481
decorators, 134 test cases, 20 mandatory gates and eight template
checks. No diagnostic rules are disabled. Full repository
compilation and tests must be performed using the pinned project
environment; no new measured diagnostic counts are claimed.
The named-predicate cleanup, external Dask typing, full simulation
execution, PDF regeneration and inspection, main integration and
Rocq formalization remain open.

## R50 measured validation and R51 exact real-ordering correction

Computer10's uploaded python-analysis-r13 archive identifies
d10384396cf7dfa154207f842179b2c4dbc0fb08 and an empty source-status
file. Standalone Deal lint passed for 26 positive files and
detected the expected DEL012 in the negative control. The retained
Hoeflin regression passed (1.64 s); full pytest passed 134 cases
(24.40 s). All eight report-template checks, ShellCheck, source
ownership and the 27-file/155-function/2481-decorator coverage
audit passed, with minimum 15 and no reported documentation or
coverage problems. All mandatory analyzer gates passed; timed
make check took 295.41 s, peak RSS 740772 KiB, no swaps, exit 0.

R50 ordinary and corrected Deal Mypy agree: 27 core errors in
five files and one IQ entry-point error. BasedPyright reports
9549 errors across 27 files, including 5235 unknown-lambda and
2594 unknown-member diagnostics. Upstream Deal Mypy reports
79 core errors in eight files. Pyflakes, Pylint error-only,
Ruff correctness and high-severity Bandit gates are clean.
Baseline findings are not clean strict static analysis.

R51 replaces the abstract Real absolute-value comparison in
_moment_estimates with direct ordering against exact integer
endpoints. This targets the one repository-owned operator
diagnostic in library/python/statistics.py without replacing
the original real-domain check with a rounded binary64 check.
The existing regression now checks rejection immediately
outside both signed endpoints (using exact Fractions whose
floats round to the endpoints) and acceptance at both endpoints.
The small Dask moment graph test receives its existing
GraphConfig, project string and Path fixture types explicitly.
No new functions, contract removals, diagnostic suppressions,
numerical campaign, report artifact or proof changes are made.

R51 is pending computer10 validation. Expected inventory:
27 files, 155 named functions, 2481 decorators and 134 tests.
The narrow refactor is not evidence that the Mypy count has
already decreased. Test standalone Deal lint, the affected
domain and small graph regressions, and full make check with
a fresh analyzer output directory. External Dask typing,
named predicate cleanup, PDF rebuilding and visual inspection,
main integration and Rocq proof completion remain open.

## R51 measured validation and R52 typed Dask test interfaces

Computer10's R14 archive identifies cdd5657b71de5b45b6b662a418ff2e28c7f0d866
with an empty source-status file. Standalone Deal lint passed (26 positive
files, expected DEL012 negative control); the three targeted regressions
passed in 3.02 s and all 134 tests passed in 24.06 s. The 27-file,
155-function, 2481-decorator inventory, minimum 15, no reported coverage
or documentation problems, ShellCheck, canonical ownership, eight
report-template checks and all 20 mandatory analyzer gates passed.
Full make check took 290.74 s, peak RSS 742092 KiB, no swaps, exit 0.

Ordinary and corrected Deal Mypy agree on 25 core errors in four files,
down from 27 in five files; both scans no longer report
library/python/statistics.py. The IQ entry point retains one untyped
Dask compute call. Upstream Deal Mypy reports 77 core errors in eight
files (previously 79). BasedPyright reports 9490 errors across 27 files,
down from 9549; unknown lambda (5235) and member (2570) diagnostics
remain dominant. These are baseline results, not strict compliance.

R52 annotates the four remaining untyped test functions in
tests/test_dask_simulations.py and introduces a partial TypedDict for
single-field invalid graph configuration overrides. The negative
configuration test reconstructs all three required GraphConfig fields
without an untyped dictionary merge. The invalid CSV key test uses a
deliberate, narrowly scoped cast at its negative-test boundary; this
preserves the actual invalid key and does not weaken the production
interface. The Towers fixture retains real Dask execution and its
existing shape and case checks, adds string-key validation, and exposes
the heterogeneous dictionary schema. The consuming test checks exact
integer cells and floating-point interval fields independently before
performing the original partition and interval assertions. It does
not replace the independent oracle with a production projection.

No new named functions, contract changes, diagnostic exemptions, report
outputs or simulations. Expected inventory remains 27 files, 155
functions, 2481 contracts and 134 tests. The R52 changes target four
missing-annotation diagnostics and one graph argument mismatch; the
resulting Mypy count is not yet measured. Twenty existing core Dask
API diagnostics plus the IQ entry-point diagnostic are deferred to a
separately reviewed external typing boundary refactor. The cast is a
documented exception for intentional negative input only. Full
computer10 validation, named-predicate cleanup, PDF rebuilding and
inspection, main integration and Rocq proof completion remain open.

## R52 measured validation and R53 local Dask execution typing

The computer10 R15 archive identifies d5b186e84681bc74c58b3e77c5c4920686cc5247
with an empty source-status file. All 34 targeted Dask tests passed
in 4.11 s and the full 134-test suite in 24.08 s. The 27-file,
155-function, 2481-decorator audit passed, minimum 15, no reported
coverage or documentation problems. ShellCheck, canonical ownership,
eight template checks, 26 positive Deal lint files, expected DEL012,
and all 20 mandatory analyzer gates passed. Timed make check took
290.04 s, peak RSS 746576 KiB, no swaps, exit 0.

Ordinary core Mypy reports 21 errors across four files, corrected
Deal Mypy 22, and upstream Deal Mypy 74 across eight files. The
original five R52 targets were removed, but the typed fixture exposed
dictionary invariance in a later loop and the corrected plugin exposed
object arithmetic in its partition contract. Twenty remaining
ordinary findings are external Dask APIs (including Delayed indexing).
One additional entry-point finding remains in the IQ simulator.
BasedPyright reports 9440 errors across 27 files, including 5235
unknown-lambda and 2559 unknown-member diagnostics.

R53 separates the fixture's raw and projected record loop variables.
Its partition postcondition now has a distinct exact-integer cell
check and a separately typed integer sum, retaining the same count
conservation requirement while rejecting Boolean cells explicitly.
Local compute calls in both report entry points and the Towers fixture
bind the existing scheduler arguments using standard-library partial.
Their narrow Callable types expose exactly one input and a tuple of
unknown objects; destructuring checks result cardinality and existing
runtime manifest/fixture validation narrows the resolved values.
Document rebuilds additionally reject a non-record or incorrect
revision schema before printing. The distributed branch, numerical
formulas, graph construction and task dependencies are unchanged.
The Callable declarations are reviewed interfaces to the pinned
external Dask implementation, not evidence that its complete API
has sound annotations. No cast, ignored diagnostic, exclusion,
new dependency or analyzer configuration change is introduced.

R53 targets four local compute call diagnostics and both repository
typing issues. Expected 27 Python files, 155 named functions, 2482
decorators (one added), 134 tests. This is a partial external typing
refactor: array construction, RNG, Delayed indexing, distributed
scheduler and remaining test/IQ compute calls still require review.
The two report CLI execution paths need separate smoke evidence;
the existing tests exercise the Towers fixture and dry-run planning,
not a fresh eight-book build or production sampling campaign.
R53 remains unvalidated on computer10. No retained evidence,
proofs or PDF artifacts are changed.

## R53 measured validation and R54 reference array typing

Computer10's R16 archive identifies 4130ad3ac0c58362cacb992d4f966b85803a717b
with an empty source-status file. Standalone Deal lint passed for
26 positive files and detected the expected DEL012. All 38 targeted
Dask tests passed in 6.14 s and all 134 tests in 24.13 s. The
27-file/155-function/2482-decorator inventory passed, minimum 15,
no reported coverage or documentation problems. All 20 mandatory
analyzer gates, ShellCheck, source ownership and eight report
template checks passed. Timed make check took 289.44 s, peak RSS
743288 KiB, no swaps, exit 0.

Ordinary and corrected Deal Mypy now agree on 16 core errors in
three files, meeting the R53 target. Upstream Deal Mypy reports
68 core errors in seven files. The IQ entry point retains one
ordinary/corrected error. BasedPyright increased from 9440 to 9446
errors across 27 files; 5236 unknown-lambda and 2561 unknown-member
diagnostics remain dominant. This six-error regression is recorded,
not treated as a clean strict check.

R54 addresses the seven ordinary/corrected Mypy diagnostics in
reference Dask Array graph construction. Narrow Callable aliases
delegate to the pinned Dask scalar from_delayed and default_rng
APIs. Each standard_normal method is bound to its original chunk
argument using functools.partial, with explicit input shape and
array return types. Seeds, generator call order, random law and
chunk sizes are preserved. Towers uses explicit pure delayed
operator.getitem projections rather than dynamically installed
Delayed indexing. This keeps reference integration and all lookups
lazy and shares the original reference task; exact task keys or
graph internals are not claimed unchanged. API references:
https://docs.dask.org/en/stable/generated/dask.array.from_delayed.html
and https://docs.dask.org/en/stable/array-random.html.

The narrower external interfaces are declarations, not verification
of Dask's internals. The stronger Array types may reveal additional
diagnostics, especially for dynamically installed operators. No
diagnostic suppression, cast, analyzer setting, numerical formula,
contract, new named function or publication artifact changes.
Expected inventory remains 27 files, 155 named functions, 2482
decorators and 134 tests. R54 targets the seven array/RNG/indexing
findings, with an ordinary/corrected target of nine remaining core
errors only if no new issues are exposed. The three distributed and
six test-side findings plus the IQ entry-point call remain open.
Validate the actual array graph tests and full make check on
computer10. The CLI smoke campaigns and full report builds remain
separate unexecuted tasks. No new Rocq proof result is claimed.

## R54 measured validation and R55 checked test/IQ execution boundaries

The computer10 R17 archive identifies 5c888c2b82574f6bdcaa910b67520c2d56b24111
with empty source-status. Standalone Deal lint passed (26 positive
files, expected DEL012). All 38 targeted tests passed in 6.10 s,
and all 134 tests in 24.21 s. ShellCheck, ownership, eight report
template checks, the 27-file/155-function/2482-decorator audit
(minimum 15, no reported problems) and all 20 mandatory analyzer
gates passed. Timed make check: 291.43 s, peak RSS 867600 KiB,
zero swaps, exit 0. Peak RSS rose 16.7% relative to R53; this is
not a matched performance experiment.

Ordinary and corrected Deal Mypy agree on nine core errors in
three files (16 previously), all no-untyped-call. Upstream Deal
Mypy has 61 errors in seven files; IQ entry-point ordinary and
corrected scans each retain one untyped compute call. BasedPyright
reports 9445 errors (9446 previously), including 5236 unknown-lambda
and 2560 unknown-member diagnostics. Strict compliance remains open.

R55 targets the six remaining test-side Dask calls and the single
IQ entry-point call. Standard-library partial binds existing scheduler
and chunk parameters; narrowly declared Callable interfaces expose
tuple results as objects. Variadic Callable inputs reflect the external
compute calling convention, not a complete typed Dask API. The tests
check resolved container/key shapes and independently narrow numeric
operands before retaining the original statistical assertions. The IQ
entry point validates the count of returned blocks, three moment
summaries per block, each exact dictionary schema, integer sample
counts equal to the requested block size, numeric moment cells and
three exact integer tail counts before invoking the canonical merge.
Three documented casts follow these complete structural checks; no
data transformation, global suppression or diagnostic exemption is
introduced. The existing shared merge contracts retain their numeric
invariants. Seeds, graph construction, scheduler settings, order of
pooling and retained campaign files are unchanged.

Expected inventory remains 27 Python files, 155 named functions,
2482 decorators and 134 tests. Target: three remaining core Mypy
diagnostics (distributed scheduler) and zero in the IQ entry point,
subject to new diagnostics exposed by these changes. R55 requires
computer10 validation and a separate scratch-output IQ CLI smoke
run; the test suite alone does not execute that entry point. No
published simulation, PDF or formal proof changes are claimed.
Named predicate cleanup and strict BasedPyright remain open.

## R55 measured validation and R56 synchronous scheduler interfaces

Computer10's R18 archive identifies a1921a8265875ee187b11976ef29f72e21877bdc
with empty source-status. Standalone Deal lint passed (26 positive
files, expected DEL012). All 38 targeted tests passed in 6.22 s and
all 134 tests in 23.98 s. ShellCheck, source ownership, all eight
template checks, the 27-file/155-function/2482-decorator inventory
(minimum 15, no reported problems), and all 20 mandatory analyzer
gates passed. Timed make check: 291.00 s, peak RSS 874408 KiB,
zero swaps, exit 0.

The isolated IQ CLI smoke run used 10000 rows per replicate, two
replicates, 2500 rows per block, two workers, seed 20261126 and
the threads scheduler. The archived summary.json reports all ten
scenarios passed, 20000 observations per scenario, 200000 overall,
and three output files outside the checkout. Wall time 1.36 s,
peak RSS 127136 KiB, exit 0. This is smoke evidence only, not a
production campaign or model validation.

Ordinary and corrected Deal Mypy agree on five errors in two
core files (previously nine). All three individual analysis entry
points now pass both scans. Upstream Deal Mypy reports 57 core
errors in six files. BasedPyright reports 9434 errors across 27
files (previously 9445), including 5236 unknown-lambda and 2557
unknown-member diagnostics. The R55 target of three core errors
was missed because two untyped Array reduction methods became
visible after annotating the test array. The five remaining
diagnostics are LocalCluster, Client, performance_report, Array.mean
and Array.var (all no-untyped-call).

R56 declares narrow Callable interfaces to the three synchronous
distributed constructors, binding the existing configuration using
functools.partial where needed. Context nesting, lazy graph,
scheduler settings and terminal-result wait are preserved. The
independent pooled-variance oracle likewise uses the original
bound Array.mean and Array.var (ddof=1) methods with explicit
Callable signatures. No cast, ignore comment, analyzer setting,
numerical formula, contract or named-function count is changed.
These interfaces describe the calls used by the project, not a
complete or formally verified Dask type library. The target is
zero ordinary and corrected Deal Mypy core errors; new errors
may still be exposed. Expected inventory: 27 files, 155 functions,
2482 decorators, 134 tests. Strict enforcement is deferred until
the zero-error result is actually measured.

R56 also requires isolated CLI smoke evidence for the distributed
scheduler, both with and without performance reporting if its
optional dependencies are installed. Run in a separate checkout
to protect the tracked campaign manifests and data. No new
production run, PDF, proof, or main merge is claimed.

## R56 measured validation and R57 mandatory typing / diagnostic preflight

Computer10's R19 archive identifies 424cf6a7ead7718a605a1654ec8209dbef2b421c
with empty source-status. All 38 targeted tests passed in 6.10 s,
and all 134 tests in 24.36 s. Deal lint passed (26 positive inputs,
expected DEL012); all 20 mandatory analyzer gates, ShellCheck, source
ownership, eight report-template checks and the 27-file/155-function/
2482-decorator inventory passed (minimum 15, no reported problems).
Timed make check: 292.27 s, peak RSS 880344 KiB, zero swaps, exit 0.

Ordinary and corrected Deal Mypy both report zero diagnostics in
all 24 core files and each of three separately scanned entry points.
Unmodified upstream Deal Mypy still reports 52 core diagnostics in
five files, with an additional standalone Towers finding scan.
BasedPyright reports 9431 errors (9434 previously), including 5236
unknown-lambda, 2557 unknown-member, 801 unknown-argument, 408
unknown-variable and 324 Any diagnostics. These outstanding baselines
are not full strict compliance.

A detached-worktree distributed block smoke run completed all three
projects, 37 cases, 24000 observations per case (888000 case
observations), 387 graph tasks, 44 output hash entries, 2.305 s
graph execution and 3.43 s wall time, peak RSS 137256 KiB, exit 0.
The second run with performance reporting failed at context exit
with ModuleNotFoundError for bokeh (3.54 s, exit 1); no diagnostic
HTML or copied second manifest was produced. Graph tasks can write
assets before this late failure. The main checkout remained clean.

R57 promotes ordinary Mypy and the corrected Deal Mypy whole-core
and remaining IQ scans to mandatory gates, increasing the measured
20 gates to a target of 24. Every ordinary/corrected inventory
scan now requires the exact success summary and zero exit status;
negative controls, strict settings, and unmodified upstream plugin
baseline remain unchanged. No finding suppression is introduced.

R57 also imports bokeh.models before graph construction when
explicit dashboard or performance reporting is requested, except
for dry-run planning. ImportError yields an argparse diagnostic
before worker startup or asset writes. The existing dry-run
regression now mocks a missing module, verifies both diagnostic
options fail before graph construction, verifies dry-run exemption,
and checks manifest preservation. This is a missing/import-failure
preflight, not a guarantee that every visualization dependency
or later file write succeeds. Optional visualization installation
remains separate from the numerical runtime. Dask documents
the diagnostics extra: https://docs.dask.org/en/stable/install.html.
For computer10, install the matching optional extra with
` .venv/bin/python -m pip install "dask[diagnostics]==2026.8.0" `
(without surrounding spaces), run pip check and retain the resolved
environment. Do not silently upgrade the pinned numerical stack.
Use a fresh detached worktree for the full diagnostics smoke test.

Expected inventory remains 27 Python files, 155 named functions,
2482 decorators and 134 tests (extended dry-run test, no new named
function). Both complete strict Mypy scans should stay clean.
R57 requires local validation, including ShellCheck before executing
the changed runner. No production simulation, published output,
PDF or Rocq proof has changed. Named predicate refactoring and
semantic contract review remain next priorities.

## R57 measured validation and R58 named covariance predicate

Computer10's R20 archive identifies 1802a5f750b0f3fb62e14792c919e66b12c7abc9
with empty source-status. All 38 targeted tests passed in 6.21 s,
all 134 tests in 24.53 s, and all 24 mandatory analyzer gates
passed, including the newly mandatory core and IQ ordinary and
corrected Deal Mypy scans (zero errors). ShellCheck, eight report
template checks, Deal lint (26 positive files and expected DEL012),
and the 27-file/155-function/2482-decorator inventory passed with
minimum 15 and no reported problems. Timed make check: 292.97 s,
peak RSS 872516 KiB, zero swaps, exit 0. Upstream Deal Mypy retains
52 core errors in five files. BasedPyright reports 9435 errors,
four more than R56; reportAny increased to 328, with 5236
unknown-lambda, 2557 unknown-member, 801 unknown-argument and
408 unknown-variable diagnostics.

The R20 optional diagnostic installation added exactly bokeh 3.10.2,
narwhals 2.31.0, pillow 13.0.0 and xyzservices 2026.9.1, with no
removals or changed versions in the before/after pip freeze.
The distributed performance smoke ran 387 tasks, 888000 case
observations, 24000 per case, 2.794 s graph time, 4.22 s wall
time and 154904 KiB peak RSS, exit 0. The archive includes the
159583-byte diagnostic HTML and a manifest with 44 output hash
entries. Browser rendering and independent validation of the
underlying output bytes are not established by these artifacts.
The full static scan preceded optional package installation; rerun
the gates against the current environment.

R58 begins named-predicate refactoring in the exact rational
sequential model. admissible_equicorrelation replaces the long
compound covariance-domain decorator with a named typed callable
matching the public model's signature. The independent eigenvalue
criterion uses exact multiplication, not a floating approximation
or a reciprocal in the implementation. The predicate has fifteen
contracts: five structural input checks, a Boolean output check,
effect and exception clauses, and seven disjoint correlation
regions specifying acceptance or rejection, including both singular
endpoints. The caller retains its existing contract count and
checks. The existing exact regression adds direct predicate cases
on both sides of the boundaries, rational perturbations of 10^-40
and the maximum count boundary without allocating a matrix.
No numerical output formula or sampling code is changed.
This first extraction deliberately adds a contracted callable:
its own decorators can increase BasedPyright diagnostics. No
promise of a net diagnostic reduction is made for this round.
Review nested Deal invocation, named-validator lint behavior and
both mandatory Mypy scans before extending the pattern. The
expected inventory is 27 files, 156 functions, 2497 contracts,
minimum 15, 134 tests and 24 mandatory analyzer gates. Upstream
Deal and BasedPyright remain baseline scans. No new Rocq proof,
production campaign, PDF build or merge is claimed.

## R58 measured validation and R59 exact-oracle typing correction

Computer10's R21 archive identifies c5766131ac90fc32f737dff597abed109ac8b04c
with empty source-status. All 46 targeted tests passed in 6.27 s,
and all 134 tests in 24.84 s. Standalone Deal lint passed (26
positive files, expected DEL012). ShellCheck, source ownership,
eight report-template checks and the 27-file/156-function/
2497-decorator audit passed (minimum 15, no reported problems).
The current numerical environment retains the pinned Dask,
Distributed, NumPy, SciPy and Deal versions, with Bokeh 3.10.2.

Full make check failed: 22 of 24 mandatory analyzer gates passed,
including the expected negative controls. Ordinary and corrected
Deal core Mypy independently reported the same two errors in
tests/test_sequential_arbitrary_n.py, lines 99 (assignment) and
105 (arg-type). The independent matrix oracle had assigned a
float to correlation; the later exact rational oracle reused
that name for a Fraction. Both scans completed all 24 core
files, despite the runner's generic incomplete-scan message.
The new strict gates correctly reject this regression. All three
standalone entry points remain clean in ordinary and corrected
Deal Mypy. Unmodified upstream Deal core Mypy reports 54 errors
in six files (52 previously). BasedPyright reports 9511 errors
(9435 previously), including 5292 unknown-lambda, 2570
unknown-member, 808 unknown-argument, 408 unknown-variable and
328 Any diagnostics. Timed make check: 405.75 s, peak RSS 885844
KiB, zero swaps, exit 2. The elapsed-time increase is not a
controlled performance measurement.

R59 separates approximate_correlation (the existing NumPy
matrix oracle) from exact_correlation (the Fraction boundary
oracle). Both mathematical calculations, all assertions,
the named predicate and all contracts are unchanged. No cast,
suppression, gate relaxation or new function is introduced.
Expected inventory: 27 files, 156 functions, 2497 decorators,
134 tests (46 targeted), minimum 15 and 24 mandatory gates.
Target zero ordinary and corrected core Mypy diagnostics,
subject to measured validation. The upstream and BasedPyright
baselines remain open. Before additional predicate extraction,
review the cost and semantic overlap of existing contracts:
R58's extraction succeeded at runtime but raised the overall
BasedPyright diagnostic count. No new production campaign,
report output or formal proof is claimed.

## R59 measured validation and R60 block-worker contract refinement

Computer10's R22 archive identifies e1d4485f1102b967130a3938e8691fec9d2414fd
with empty source-status. Mypy preflight, 46 targeted tests (6.29 s),
134 full tests (24.47 s), 24 mandatory analyzer gates, ShellCheck,
source ownership, eight report templates and standalone Deal lint
(26 positive files and expected DEL012) passed. The structural audit
reports 27 Python files, 156 functions, 2497 contracts, minimum 15,
and no problems. Both ordinary and corrected Deal core scans are
clean across 24 files; all three standalone entry points remain
clean under both. Timed make check: 401.27 s, peak RSS 867756 KiB,
zero swaps, exit 0. The upstream Deal core baseline returns to 52
errors in five files. BasedPyright remains at 9511 errors in 27
files: 5292 unknown-lambda, 2570 unknown-member, 808 unknown-argument,
408 unknown-variable, 328 Any and 105 other diagnostics.

R60 performs a limited semantic contract review of the three block
workers. Eighteen result-only ensures become posts with the same
conditions except for explicit refinements described below. This
eliminates 72 unused input parameters without adding named functions
or changing Deal's typing settings. Input-dependent conservation
and count bounds stay ensures. The Hoeflin exact case-key condition
already determines cardinality; replace its length check with finite
centered M2, strengthen tail counts to nonnegative exact integers,
and check the sample count type. For sequential blocks, exact key
coverage already implies eight cases and includes both limits.
Retain the dictionary check, replace the redundant explicit limit-key
condition with an exact integer tuple check for tail counts, and
check the sample count type. Python equality alone accepts bool and
float values equal to integers. These changes preserve all legitimate
worker results and strengthen malformed-result rejection.

The existing worker test injects infinite M2, negative and float
tail cells, a Boolean sample count, and Boolean/float zero tails
through a mocked inner moment reducer. The outer worker must reject
each corrupted result. No production sampling, seeds, chunk sizes,
summary formulas, published artifacts or proofs change. This is
a bounded review, not proof of repository-wide semantic uniqueness.
Expected inventory remains 27 files, 156 functions, 2497 decorators,
134 tests, 24 mandatory gates. Validate Deal post/ensure execution
and both Mypy gates before broader conversion. BasedPyright reduction
is a target, not a measured result. The upstream plugin's known
defaulted-ensure signature issue remains separate.

## R60 partial validation and R61 loop-accumulator lint correction

Computer10 pulled 7182388e55793393427db190f95f26aab7adf42b. The
R23 archive contains only mypy-preflight-r23.log and deal-lint-r23.log.
The ordinary Mypy preflight was clean for both modified Python files.
Deal's positive lint invocation over 26 files returned 3 with exactly
three DEL012 diagnostics in reporting/block_simulations.py, at the
return statements on lines 119, 158 and 211. All three report the
inferred return value as the empty dictionary. The separate negative
control retained the expected DEL012; no isolated failure or stderr
was reported. The positive audit is incomplete. The chained command
stopped at make lint, so targeted tests, the structural contract audit
and the full analyzer run were not executed. No new full gate count,
diagnostic baseline or working-tree attestation is available.

Each flagged function initializes a dictionary, populates it with
indexed assignments in its model-specific loop, and returns it.
The three new exact case-key posts cannot hold for an empty dictionary.
The diagnostic is consistent with the static evaluator inferring the
initial assignment while missing subsequent mutations. It is not a
measured runtime failure. R61 restores the three exact case-key
conditions to the original ensure form, including the sequential
finite and limit keys. All original predicates are preserved at
runtime. The other fifteen result-only post conversions and R60's
stronger exact integer, finite M2 and nonnegative count invariants
remain. No numeric code, contract count, analyzer setting, lint rule,
negative control, or exception policy is changed. The original ensure
form is a localized compatibility decision, not a correction to
Deal's static inference engine. The static evaluator does not
establish the complete return-key postcondition; the runtime suite
must continue to exercise it. A future upstream correction should
allow the result-only form without losing static checking.

All five corruption cases added in R60 are retained and still await
their first runtime validation. Expected inventory remains 27 files,
156 named functions, 2497 contracts, minimum 15, 46 targeted and 134
total tests, 24 mandatory analyzer gates. The last complete measured
baseline is R59; no R60 BasedPyright reduction has been established.
Run the standalone lint gate first, then the focused block tests
and the full suite. No production simulation, PDF, Rocq proof,
or main merge is claimed.

## R61 measured validation and R62 explicit report-branch typing

Computer10's R24 archive identifies 7047b9664b033dbc70fd6309ba1f518ab55e711f
with empty source-status. Deal lint passed (26 positive files, no
diagnostics, expected DEL012 negative control); Mypy preflight,
46 targeted tests (6.19 s), 134 full tests (24.66 s), 24 mandatory
analyzer gates, ShellCheck, source ownership and all eight report
template checks passed. The structural audit retains 27 files,
156 named functions, 2497 contracts, minimum 15, no problems.
The five previously unexecuted corruption checks are now covered
by the passing block-worker test. Timed make check: 402.00 s,
peak RSS 872972 KiB, zero swaps, exit 0. Ordinary and corrected
Deal Mypy remain clean across all 24 core files and three standalone
entry points. Upstream Deal Mypy core retains 52 errors in five files.

BasedPyright reports 9460 errors (9511 at R59), including 5232
unknown-lambda, 2572 unknown-member, 811 unknown-argument,
412 unknown-variable, 328 Any and 105 other diagnostics.
The net reduction of 51 includes exactly 60 fewer unknown-lambda
diagnostics, consistent with the 15 retained result-only post
conversions. Nine additional findings in other categories offset
part of that improvement. R60's blocked run supplied no complete
baseline. All strict configurations and contract counts are intact.

R62 addresses concrete type-flow diagnostics instead of suppressing
Deal or Dask findings. The five possibly-unbound-variable diagnostics
in write_assets refer to calibrated and rare_case; the values were
assigned in one project dispatch and consumed in a second identical
dispatch. Each project's table generation and narrative now share
one branch, preserving operation order, the same rare-count values,
discussion strings, and output schema. No dummy fallback records,
casts, or rule exemptions are introduced. graph_towers explicitly
annotates its heterogeneous graph-stage metadata dictionary as
dict[str, object], rather than inferring str/int values for a mapping
that also contains delayed reference projections. The projections,
keys, insertion order, task dependencies, and RNG calls are unchanged.

The existing Towers small-graph test now runs the full write_assets
branch in a temporary publication root, compares all ten generated
tables/CSV files with the direct helper outputs, checks the rare
denominator narrative and rare-count macros, and verifies that the
input data and original root remain unchanged. Existing tests and
contracts remain in scope. Expect 27 files, 156 functions, 2497
contracts, 46 targeted and 134 total tests, and 24 mandatory gates.
Target zero possibly-unbound-variable findings in write_assets and
removal of the two metadata-update diagnostics in graph_towers.
Other Dask backend/stub mismatches and the upstream defaulted
ensure plugin limitation remain open. No new simulation campaign,
Rocq proof, PDF build or merge is claimed; R62 awaits validation.

## R62 measured validation and R63 fixture integrity audit

Computer10's R25 archive identifies c74f958ede9bced23b4cf148c5a3d9132d9fcbc7
with empty source-status. Deal lint passed (26 positive files, expected
DEL012 negative control); Mypy preflight, 46 targeted tests (6.48 s),
134 full tests (24.69 s), all 24 mandatory analyzer gates, ShellCheck,
source ownership and eight report-template checks passed. Structural
audit: 27 files, 156 named functions, 2497 contracts, minimum 15,
no problems. The extended Towers publication regression passed.
Timed make check: 402.59 s, peak RSS 883216 KiB, zero swaps, exit 0.
Ordinary and corrected Deal Mypy scans remain clean (24 core files
and three standalone entry points); upstream Deal core has 52 errors
in five files.

BasedPyright reports 9450 errors, down from 9460: five possibly
unbound variables, one call issue, one argument-type error and
three unknown-argument diagnostics disappeared. Current categories
are 5232 unknown-lambda, 2572 unknown-member, 808 unknown-argument,
412 unknown-variable, 328 Any, and 98 other errors. No possibly
unbound variable or call issue remains. The remaining concrete
Dask assignment/argument and distributed-result typing issues
need separate backend-boundary review; no blanket exemptions.

R63 audits the shared pytest integrity predicates. Each of
protected_history_intact and reference_inputs_intact previously
repeated its own snapshot nonemptiness, path containment and digest
length conditions as separate preconditions even though its compound
precondition already asserted them. Remove those six redundant
decorators, leaving 16 on each predicate, and keep the independent
cross-snapshot, uniqueness, source ownership and infrastructure
checks. No distinct proposition is removed. This is a local semantic
review, not a repository-wide uniqueness certificate.

The reference snapshot is assigned once with the same lazy fallback
for an empty CSV inventory. In the remaining tuple projections, use
the conventional discard variable for the unused path or digest;
the full hash comparison still consumes both fields. These changes
target 35 unused-variable findings (four disappear with the duplicate
decorators, 31 with explicit tuple discards) and one constant
redefinition finding. The same reference files, ordering, SHA-256
hashes, and fallback behavior are preserved. No checker settings or
runtime effects are relaxed. Expected inventory: 27 Python files,
156 named functions, 2491 distinct decorator declarations, minimum
15; 134 full tests and 24 mandatory gates. Target zero unused-variable
and constant-redefinition findings in conftest. The actual count
depends on the next measured run. No Rocq proof, production
simulation, report build or merge is claimed.

## R63 measured validation and R64 synchronous distributed boundary

Computer10's R26 archive identifies 182592528b32e1807fa26a36ed09ac783106470e
with empty source-status. Deal lint passed (26 positive files, expected
DEL012 negative control), Mypy preflight passed, all 74 targeted tests
passed in 18.66 s, all 134 full tests passed in 24.77 s, and all 24
mandatory analyzer gates passed (19 clean and five expected findings).
ShellCheck, source ownership and eight report-template checks passed.
The structural audit records 27 Python files, 156 named functions,
2491 contracts, minimum 15, no problems. Timed make check: 402.63 s,
peak RSS 877164 KiB, zero swaps, exit 0. Ordinary and corrected Deal
Mypy remain clean (24 core files and three standalone entry points);
upstream Deal core retains 52 errors in five files.

BasedPyright reports 9396 errors, down 54 from 9450. The 35
unused-variable and one constant-redefinition findings disappeared,
together with twelve unknown-lambda and six unknown-member findings.
The current distribution is 5220 unknown-lambda, 2566 unknown-member,
808 unknown-argument, 412 unknown-variable, 328 Any, 36 unnecessary
isinstance, ten private-usage, six assignment-type, six argument-type,
three attribute-access and one unnecessary-comparison diagnostics.
R63's six redundant clauses were removed without dropping any
function below 15 declarations. This remains a local semantic audit.

R64 addresses the synchronous distributed terminal-task boundary.
BasedPyright reports three attribute-access findings on the direct
client.compute(terminal).result() expression because compute can
return other shapes (including asynchronous results and collections).
The CLI uses a synchronous Client and exactly one Delayed input.
Retain the dynamic return as object, require the public distributed
Future class, then call result once. The existing independent
manifest dictionary check remains. Reject an unexpected handle
explicitly with RuntimeError rather than assuming a .result method.
No cast, type suppression, private backend import, RNG change,
scheduler selection change, or contract relaxation is introduced.

The existing dry-run/diagnostics regression now exercises three
mocked synchronous-client paths: a non-Future handle, a Future
resolving to a non-dictionary manifest, and a Future resolving to
a dictionary. It uses the real public Future class as the mock
specification, constructs a small graph without submitting it,
checks call counts, checks that client and cluster contexts exit,
and retains the historical manifest byte check. These are boundary
tests, not evidence of actual distributed execution. Run a fresh
detached-worktree distributed smoke after full validation to
exercise the pinned implementation without overwriting the
maintained campaign. Expected inventory remains 27 files, 156
functions, 2491 contracts, minimum 15, 134 full tests and 24
mandatory analyzer gates. Target elimination of all three
attribute-access findings; the legacy/expression array backend
assignment and chunk-argument discrepancies remain open. No
production simulation, proof, PDF rebuild or main merge is claimed.

## R64 measured validation and R65 batched closed-contract remediation

Computer10's R27 archive identifies 9d10cb70bf467fa2083f5127363a3fb0be940e9f
with empty source-status. Deal lint (26 positive files, expected DEL012
negative control), Mypy preflight, 46 targeted tests (6.41 s), 134 full
tests (24.55 s), all 24 mandatory analyzer gates, ShellCheck, source
ownership and eight report-template checks passed. The structural
audit records 27 files, 156 named functions, 2491 contracts, minimum
15, no problems. Timed make check: 404.96 s, peak RSS 896320 KiB,
zero swaps, exit 0. Both ordinary and corrected Deal Mypy scans
remain clean across 24 core files and three standalone entry points.
Upstream Deal core retains 52 errors in five files.

A real detached-worktree distributed smoke executed R64 with two
workers, two replicates of 12000 samples, chunks of 3000, per-worker
2 GiB memory limit and performance reporting. The terminal manifest
reported 387 tasks, 24000 observations per case and 888000 total case
observations; execution time 2.944776 s, command wall time 4.39 s,
peak RSS 157688 KiB, exit 0, zero swaps. The uploaded HTML is 170159
bytes. The manifest lists 44 output hashes and 8/5/24 pooled rows,
16/10/48 replicate rows. The output bytes were not independently
rehashed and the HTML was not rendered in a browser.

BasedPyright reports 9425 errors (9396 at R63): 5220 unknown-lambda,
2566 unknown-member, 808 unknown-argument, 413 unknown-variable,
359 Any, 36 unnecessary isinstance, ten private usage, six
assignment-type, six argument-type and one unnecessary-comparison.
The three attribute-access findings disappeared, but 31 additional
Any and one unknown-variable finding offset the improvement.
Net regression: +29. All mandatory gates remained operational.

At Anders Hellström's request, R65 adopts a root-cause batching
target of at least 1000 net BasedPyright findings removed per full
cycle while feasible, not a new exemption or artificial cap. The
dominant issue is uncontextualized lambda input typing. Deal's
documented short-signature validator accepts the sole parameter
underscore (a mapping of bound call arguments); the upstream
runtime binds the actual function signature, and the Mypy plugin
does not infer its short-form parameter. Only closed preconditions
whose bodies do not reference any of their previous formal
parameters are converted. No argument-dependent validator is
converted to the short form, so no parameter-dependent validation
is lost. On true zero-argument functions use the ordinary zero-
argument lambda instead. Closed test return-frame checks for the
protected history and reference inputs move from ensure to post.
They still check both snapshots at normal return; the relative
order of postcondition failures can change. Full original bodies,
contract counts, source coverage, effect scopes, numerical models,
runtime gates and negative controls remain unchanged. The
structural auditor already normalizes closed lambda parameters.

R65 modifies nine maintained Python modules: conftest, six test
modules, and the two standalone analytic verifiers. It removes
1129 unused formal parameters by converting 650 nonzero-argument
closed preconditions, 134 zero-argument preconditions and 70
closed test-frame ensures (854 decorator rewrites). The
same body text is retained for every converted decorator. This is
a source-level count, not a measured reduction of 1129 diagnostics.
The two short-form acceptance/rejection call styles are additionally
checked using the standard-library isclose callable inside an
existing fully contracted regression test. All existing tests
remain; no new named Python function or extra counted decorator is
introduced. No checker configuration or analyzed source inventory
is changed. The minimum per-function contract count remains 15,
and expected total is 2491 across 156 named functions in 27 files.

The next full scan should target at most 8425 BasedPyright findings
with ordinary/corrected Mypy clean and all 24 mandatory gates
passing. Failures and actual counts must be recorded, not assumed.
The short-form conversion's runtime/lint compatibility with the
pinned environment still requires computer10 validation. Continue
with typed parameter-dependent predicates and Dask interfaces once
the batch is measured; do not use the short form to hide those
typing issues. No new production campaign, proof, PDF or main merge
is claimed.

References for the API and typing rationale:
- https://deal.readthedocs.io/basic/values.html
- https://github.com/life4/deal/blob/master/deal/_runtime/_validators.py
- https://github.com/life4/deal/blob/master/deal/mypy.py
- https://typing.python.org/en/latest/guides/lambda.html

## R65 measured validation and R66 Deal interface annotation

Computer10 R28 identifies 3ac2a96a677ffa7f432fac74c82ed162de241921
with empty source-status. Preliminary and full BasedPyright scans
agree: 8300 errors in 27 files, down from 9425 (1125 fewer, 11.94%,
target exceeded by 125). Unknown-lambda findings fell from 5220 to
4093; unknown-member findings rose from 2566 to 2568. Other categories
are unchanged: 808 unknown-argument, 413 unknown-variable, 359 Any,
59 other. Upstream Deal Mypy core remains 52 errors in five files.
Both full make check runs passed 24 gates, all 134 tests (24.74 and
24.77 s), Deal lint with its negative control, ShellCheck, source
ownership and eight template checks. Structural inventory: 27 Python
files, 156 named functions, 2491 contracts, minimum 15, no problems.
The archived second run took 401.34 s, peak RSS 888600 KiB, zero
swaps, exit 0; first run 401.66 s, peak RSS 880956 KiB, exit 0.

R66 identifies 2245 unknown-member findings specifically caused by
the missing upstream validator parameter annotation on Deal's public
decorator factories: pre 1323, post 479, ensure 441, reason 2.
Introduce a focused PEP 561 partial stub for the pinned 4.24.6
callable-validator subset. Callable[..., bool | str] accurately
describes the repository's value contract return protocol without
pretending that all validators have the same argument list. The
generic decorator protocols preserve the decorated function/class
type; unrelated exports are reexports of installed implementations.
VAA schema objects are outside this repository-specific subset.
No actual runtime contract, numerical function, analyzer rule,
source exclusion or installed package is changed. Declaration-only
.pyi signatures are not executable named functions and do not
require runtime Deal decorators. No blanket Any or ignore comments
are introduced.

Retain the raw upstream BasedPyright scan as a separate report,
using an empty custom-stub directory and identical strict settings,
interpreter and source list. Both scans require complete inventory.
The maintained annotated scan remains the primary baseline;
the raw upstream scan quantifies the interface correction separately.
Pin the expected Deal version in the runner. Add three mandatory
BasedPyright interface controls: well-typed callbacks and preserved
function signature; rejection of a noncallable, integer-return
validator, wrong protected-call argument and invalid typed float
member; and continued reporting of an unresolved lambda input.
The existing ordinary/corrected Mypy controls remain independent.
Expect 27 mandatory gates rather than 24. No reduction in unresolved
argument types is claimed solely from the new variadic signature.

Target at most 7300 annotated-scan errors, with raw upstream scan
retained for comparison. The 2245 factory-member diagnostics are a
target population, not a measured result; contextual lambda inference
may shift other diagnostics. This is a dependency typing correction,
not a claim to have repaired 2245 numerical bugs. The 27 runtime
Python files, 156 functions and 2491 contracts should remain
unchanged. The shell runner and stub require validation on computer10;
ShellCheck must precede execution. No new numerical campaign, Rocq
proof, report build or merge is claimed.

References: https://typing.python.org/en/latest/spec/distributing.html
and https://github.com/life4/deal/blob/master/deal/_runtime/_decorators.py.

## R66 measured validation and R67 explicit reusable predicate typing

Computer10 R29 identifies 43459fbdda4e7bf1da304e4bd4c57834d15752bc
with empty source-status. Both full checks passed all 27 mandatory
gates, 134 tests (24.52 and 25.10 s), Deal lint including DEL012
negative control, ShellCheck, source ownership and eight report-template
checks. Second run 413.07 s, peak RSS 880672 KiB, zero swaps, exit 0.
Inventory 27 Python files, 156 named functions, 2491 contracts,
minimum 15, no structural problems. Ordinary and corrected core
Mypy zero errors in 24 files; upstream Deal core 52 in five files.

Annotated BasedPyright 7983, raw 8327 (including 27 missing-type-stub
diagnostics). Compared with R65 8300, reduction 317, target missed by
683. The 2245 missing factory member annotations disappeared but
unknown argument errors grew from 808 to 2798; unknown lambda errors
fell from 4093 to 4031. Remaining distribution: 4031 unknown lambda,
2798 unknown argument, 413 unknown variable, 359 Any, 323 unknown
member, 59 other. The interface controls passed, including the
unresolved lambda input control. No claim of a 2245-error net gain.

R67 consolidates 832 repeated closed/None predicates into 109
module-local explicitly typed Final callable bindings across nine
runtime modules (650 precondition and 182 postcondition uses).
The body of each original lambda is unchanged; input-independent
short preconditions and normal-return frame checks accept object
and None-result checks inspect object directly. No arbitrary
argument-dependent validator receives an object annotation. This
is source-level contextual typing, not a diagnostic-rule change.
No extra named Python def, no new runtime library, no ignored
diagnostic, no numerical algorithm change. Predicates are not
evaluated during initialization. Reuse is module-local to preserve
runtime global lookup and Deal's local AST resolution.

The coverage checker resolves preceding, direct top-level Final
lambda bindings to their original expressions for structural
duplicate detection, and an existing test now checks two named
aliases and an inline equivalent count as one obligation.
The check is deliberately limited to this syntax and is not a
semantic equivalence proof or general name-resolution engine.
The existing static-lint regression now verifies a negative
annotated named postcondition raises DEL012, and the short-signature
runtime regression uses explicitly typed predicate variables.
Expected 27 files, 156 named functions, 2491 decorators, minimum
15, 134 tests and all 27 gates. The negative fixture and full
coverage gate must pass before claiming no loss of lint coverage.

The R29 scan identifies 652 unknown underscore lambda parameters
(650 repository decorator sites and two runtime control lambdas);
typically each is paired with an unknown validator-argument
diagnostic. Target another measured net reduction of at least 1000
from 7983, or at most 6983. The actual reduction may differ; named
validator resolution, static lint and strict Mypy compatibility
require validation on computer10. No production campaign, Rocq
proof, PDF build or main merge is claimed.

## R67 measured validation and R68 argument-dependent predicate typing

Computer10 R30 identifies 5993e0cf501cdaed83fc734f3118f4a1a6a4562f
with empty source-status. Preliminary and full annotated BasedPyright
agree at 6317 errors across 27 files, down 1666 from 7983 (20.87%).
The independent upstream scan also fell from 8327 to 7495. All
27 mandatory analyzer gates passed (20 clean and seven expected
findings); all 134 regression tests passed in 25.36 s. Deal lint
passed 26 positive files and the DEL012 negative control. ShellCheck,
source ownership and eight book template checks passed. The
structural audit records 27 files, 156 functions, 2491 contracts,
minimum 15, no problems. Ordinary and corrected core Mypy remain
clean in 24 files and the three standalone entry points; upstream
Deal core retains 52 errors in five files. Timed make check:
411.65 s, peak RSS 867000 KiB, zero swaps, exit 0.

Current annotated BasedPyright distribution: 3197 unknown lambda,
1964 unknown argument, 413 unknown variable, 365 Any, 323 unknown
member, 32 unnecessary isinstance, ten private usage, six assignment,
six argument type and one unnecessary comparison. Unknown lambda
and unknown argument each fell by 834; Any grew by six and
unnecessary isinstance fell by four. Cumulative reduction since
R64 is 3108 (32.98%), or 1036 per cycle.

R68 extends the measured R67 Final callable technique to the
argument-dependent validators. In six modules, 475 decorator
sites on 42 functions are moved into explicit, module-local
Final[Callable[[...], bool | str]] bindings. Their 1353 formal
parameters are typed from the existing protected-function annotations:
pre uses the inputs, post the return type, and ensure the inputs
plus return type. The exact lambda signatures and expressions are
retained, including keyword names and short-circuit checks. Only
ordinary positional signatures without defaults or generic type
variables are included; TypeGuard-return functions are deferred.
No object widening, cast, source exclusion, checker-rule suppression
or numerical change is used. Existing type annotations may be
object where that is already the protected function's declared
boundary. Group comments identify the owning function; predicate
names retain the phase and order. The auditor's R67 named-lambda
resolution remains applicable. No new executable def or contract
declaration is added. This batch is intentionally module-local
to preserve global lookup and avoid cross-module lint ambiguity.

The prior Deal plugin inferred validator types from their decorated
functions only for inline lambdas. Explicit bindings instead use
the matching annotations directly in both type checkers. This
does not itself enforce future signature synchronization; review
the bindings whenever the function signature changes. The existing
negative named-post lint test is extended with a negative
argument-dependent named-pre call (expected DEL011). The original
negative fixture and all existing gates remain. No static type
proof of the runtime implementation is claimed.

Target at most 5317 annotated BasedPyright errors. The 475
sites and 1353 parameters give a source-level target
population of 1828, not a measured reduction.
Type narrowing and third-party interfaces can introduce additional
findings. Expected runtime inventory 27 files, 156 named functions,
2491 contracts, minimum 15, 134 tests, 27 gates. No new production
simulation, Rocq proof, PDF build or main merge is claimed. Await
computer10 validation before accepting the batch.

## R68 failed syntax validation and R69 recovery

Computer10 R31 checked out e10a691303f8fa2d7448e7440a02bd096002959a.
The preliminary annotated BasedPyright scan reports 3824 errors in
27 files (2493 fewer than the fully validated R67 baseline of 6317).
This is provisional: two parser diagnostics and six consequent
undefined-name diagnostics appear in the Towers verifier.
Distribution: 1686 unknown lambda, 1140 unknown argument, 367 Any,
278 unknown variable, 227 unknown member, 93 unnecessary isinstance,
ten private usage, six undefined variable, six assignment-type,
six argument-type, three unnecessary comparison, two syntax errors.
ShellCheck, source ownership and eight book-template checks passed.
The contract auditor stopped at SyntaxError in the Towers verifier,
line 706, before lint, pytest or the ten-analyzer suite ran.
Timed make check: 3.34 s, peak RSS 377368 KiB, zero swaps, exit 2.
No full analyzer archive or completed gate count exists for R31.
The last fully validated baseline remains R67, not 3824.

R69 fixes the extraction defect in _check_admission_rows_post_04:
the indentation-based R68 extraction incorrectly stopped before an
unindented double closing parenthesis. Restore the complete original
lambda expression (including strict zip) inside the typed callable
binding, remove the orphan closing parentheses after the decorator,
and indent the inner expression consistently. Retain the check's
original phase, argument name, Boolean semantics and declaration
count. No numerical implementation or other runtime predicate
changes in R69.

An inverse textual audit of all six transformed modules restored
475 original decorator expressions and compared their bodies and
order against R67. After the parenthesis repair, the reconstructed
sources match the originals apart from blank lines and the added
typing imports; the final repair also adjusts whitespace inside
the parenthesized expression. This is a source-level comparison,
not a claim that the full repository has compiled or passed tests.
The repository policy now requires a syntax preflight and complete
AST source spans for future automated extraction. The added named
precondition lint control, all previous gates, and independent
upstream scan remain mandatory. R69 is a corrective cycle, not a
new 1000-finding target against an invalid preliminary baseline.
Target at most 5317 verified errors relative to R67, ideally near
the R31 provisional 3824. Expected 27 files, 156 functions, 2491
contracts, minimum 15, 134 tests, 27 mandatory gates. Actual
Mypy, Deal lint and runtime results require computer10 validation.
No new production campaign, proof, PDF build or main merge is claimed.

## R69 measured partial validation and R70 precondition-control correction

Computer10 R32 checked out 788e2e8787c76216dfaa06909cc2b6380efdb7f9.
All 27 tracked Python sources passed the syntax preflight. Annotated
BasedPyright reports 3810 errors in 27 files, down 2507 from R67's
fully validated 6317 (39.69%). R31's invalid-source count of 3824
is not an accepted baseline. R32 distribution: 1686 unknown lambda,
1134 unknown argument, 367 Any, 277 unknown variable, 227 unknown
member, 94 unnecessary isinstance, ten private usage, six
assignment-type, six argument-type and three unnecessary comparison.
No syntax or undefined-variable diagnostics remain.

ShellCheck, source ownership, all eight report-template checks,
structural contract audit (27 files, 156 functions, 2491 declarations,
minimum 15, no problems), and Deal lint (26 positives, DEL012 negative)
passed. Pytest: 133 passed, one failed in 25.88 s. Failure is the new
named-precondition call-site probe in test_new_unsafe_implementation_
is_reported_by_the_real_linter: Deal returned zero for a module-level
call checked(-1.0). Timed make check: 48.74 s, peak RSS 377392 KiB,
zero swaps, exit 2. The analyzer suite was not reached, so no current
Mypy result or completed 27-gate result exists. R67 remains the last
fully validated baseline.

R70 corrects the negative-control design, not the linter's rules.
Inspection of upstream Deal CheckPre shows it is a FuncRule and
explicitly skips uncontracted callers. Its own test_check_pre uses
a caller decorated with deal.raises(). The previous probe placed
the forbidden call at module scope, outside the checked function
bodies, so the zero result cannot establish whether named validators
are recognized. Replace that probe with matched inline and annotated
named precondition variants, each inside a contracted caller. Test
one accepted positional call, one rejected positional call, and one
rejected keyword call for each variant. Positive controls must
return zero with no diagnostics; negative controls must return one
with exactly one DEL011 diagnostic, the expected argument value,
path and source expression, and empty stderr. All generated probes
are temporary source-only minimal controls; never execute them.
The existing named-post DEL012 and exception DEL021 controls remain.

References for the control's scope and expected behavior:
- https://github.com/life4/deal/blob/master/deal/linter/_rules.py
- https://github.com/life4/deal/blob/master/deal/linter/_checker.py
- https://github.com/life4/deal/blob/master/deal/linter/_extractors/pre.py
- https://github.com/life4/deal/blob/master/tests/test_linter/test_rules.py

No numerical functions, contract declarations, analyzer settings,
or source inventory changed in R70. Test the corrected probe in
isolation and perform ordinary and corrected Deal Mypy validation
before accepting the large R68 refactor. This remains recovery from
the unvalidated R68 batch, not a new reduction against 3810. Expected
27 runtime files, 156 functions, 2491 contracts, minimum 15, 134
tests, all 27 gates and at most 5317 annotated findings relative
to R67 (ideally near 3810). If the named variant still fails while
the inline variant detects the negative input, investigate the
named resolution rather than relaxing the gate. No new numerical
campaign, Rocq proof, PDF build or main merge is claimed.

## R70 measured validation and R71 AST-driven migration preparation

Computer10 R33 identifies 538e0caf42bede77df2e7f7859036399d306f55d
with empty source-status. All 27 syntax checks and 11 targeted tests
(15.11 s) passed, including all six corrected DEL011 inline/named
call-site scenarios. Ordinary Mypy preflight passed 24 core files
and three standalone scripts. Both full make check runs passed all
27 gates, 134 regression tests (27.94 and 27.70 s), Deal lint with
26 positives and DEL012 control, ShellCheck, source ownership and
eight report templates. Inventory: 27 files, 156 named functions,
2491 contracts, minimum 15, no structural problems. Ordinary and
corrected Deal Mypy remain clean; upstream core retains 52 errors
in five files. The archived second run took 418.11 s, peak RSS
883080 KiB, zero swaps, exit 0; first run 418.35 s, peak RSS
879164 KiB, zero swaps, exit 0.

The fully validated annotated BasedPyright count is 3812 across
27 files, down 2505 (39.66%) from R67's 6317; upstream scan 5465
(down 2030 from 7495). R32's 3810 provisional count increased by
two Any findings in the repaired test. Distribution: 1686 unknown
lambda, 1134 unknown argument, 369 Any, 277 unknown variable, 227
unknown member, 94 unnecessary isinstance, ten private usage, six
assignment-type, six argument-type and three unnecessary comparison.
R68-R70 recovery is complete. Cumulative annotated reduction since
R64's 9425 is 5613 (59.55%). The next substantive target is <=2812.

R71 prepares an explicitly AST-driven, one-time migration helper
under scripts/prepare_r71_typed_predicates.sh. Its default is dry-run.
It targets reporting/simulate.py (909 findings), the IQ standalone
simulation (441), reporting/rebuild_proofs.py (190), provenance
(124), test_dask_simulations (249), contract auditor (243),
static-lint checker (170) and Deal lint compatibility (67). A
preliminary textual inventory suggests up to roughly 1352 directly
targeted lambda/argument findings before filtering and secondary
diagnostics. This is not a measured reduction or a guaranteed count.

The helper refuses changed target sources relative to the pinned
validated baseline, compiles every tracked Python source without
executing it, derives callable annotations from eligible ordinary
function signatures, and extracts full lambda expressions with AST
UTF-8 byte spans. It retains original decorator arguments/options
and source order, skips defaulted, generic, keyword-only, variadic,
positional-only and unresolved/forward-reference signatures, and
does not alter runtime function bodies. Candidate files are compiled,
and inverse AST comparison must recover the entire original AST,
including decorator order, function bodies and validator expressions,
before any file is written. No new runtime Python function, ignored
diagnostic, or checker configuration change is introduced. The
helper itself has no named Python function definitions. Its shell
syntax and embedded Python were checked locally; synthetic Git
fixtures passed dry-run, application, inverse-AST, multiline closure,
UTF-8, original decorator keyword preservation, defaulted-function
exclusion and refusal of a stale baseline. ShellCheck must be run
on computer10 before executing the helper. The synthetic tests do
not establish correctness against the real repository or pinned
Deal/Dask libraries.

The preparation commit does not yet transform the eight repository
modules: the local execution environment cannot fetch the repository
checkout directly, whereas computer10 has the maintained interpreter
and full source. Run the helper there, inspect the diff, run syntax,
contract, lint, Mypy and regression preflight, and commit the verified
candidate locally before full validation. Publish only after the
complete gates pass; retain the patch and archive if validation
fails. Record the actual transformed site count and measured scans.
Expected runtime inventory remains 27 files, 156 functions, 2491
contracts, minimum 15, 134 tests and 27 gates. No proof, publication,
numerical campaign or main merge is claimed.

## R71 measured validation and R72 remaining predicate migration

Computer10 R34 identifies 857e00c050765fe4900b922000065444518c7207
with empty source-status. The dry-run and application of the R71
AST migration both verified 421 validators, 931 parameters, 44
functions and eight modules. Diff: 2272 insertions, 489 deletions.
ShellCheck and bash syntax passed. All source candidates compiled
and inverse AST verification passed before writing. The local
migration commit was subsequently pushed to the remote branch.

Preliminary and full annotated BasedPyright agree at 1956 errors
in 27 files, down 1856 from R70's 3812 (48.69%, target exceeded by
856). Independent upstream scan 4030 (down 1435 from 5465).
Annotated distribution: 595 unknown lambda, 466 unknown argument,
375 Any, 189 unknown variable, 189 unnecessary isinstance, 117
unknown member, ten private usage, six assignment-type, six
argument-type and three unnecessary comparison. The rise in
unnecessary isinstance findings reflects improved type visibility;
do not remove runtime validation merely to silence those findings.
Cumulative reduction since R64: 7469 (79.25%).

Contract and lint preflight passed; ordinary Mypy clean for 24 core
files and all three standalone entry points. Preflight tests 134
passed in 27.72 s; full tests 134 passed in 27.65 s. All 27 mandatory
analyzer gates passed (20 clean, seven expected findings).
Ordinary and corrected Mypy clean; upstream Deal core 52 errors
in five files. Source inventory 27 files, 156 functions, 2491
contracts, minimum 15, no problems. ShellCheck, source ownership
and eight book-template checks passed. Full wall time 419.63 s,
peak RSS 896368 KiB, zero swaps, exit 0.

R72 extends the proven R71 migration helper via --remaining mode
rather than duplicating it. The default R71 workflow remains
available. The new mode pins the validated R71 source commit and
targets thirteen modules with remaining inline validators. It
allows defaulted positional preconditions only when the lambda
defaults exactly match the protected function defaults, and
allows result-only postconditions on defaulted functions. It also
types TypeGuard/TypeIs return values as bool while preserving
the actual protected function annotation. It defers keyword-only
and variadic signatures, generic types and defaulted ensures;
a positional Callable cannot faithfully express their entire
calling convention. No default argument, runtime predicate,
protected function body, or decorator option is altered. The
deliberate failing inline fixture is unchanged; both fixtures
remain in the analyzer inventory. The existing complete source
compile, inverse AST check, baseline checks and dry-run apply
unchanged to the new mode.

R72 preparation modifies the migration helper and this register,
not the production Python sources. Actual eligibility counts and
diagnostic reduction must be measured on computer10. The target
is <=956 errors (1000 net reduction), but remaining signatures
and secondary diagnostics may make that target unattainable
with this batch alone. Do not suppress diagnostics, weaken
contracts or erase runtime type checks to meet the target.
If necessary follow with typed callback protocols, generic
validators, dynamic fixture interfaces and Dask boundary
corrections. No new numerical campaign, Rocq proof, PDF build
or main merge is claimed.

## R72 failed Mypy preflight and R73 conservative correction

Computer10 R35 checked out 6e63a0458735c30e845c8b4bdd65262e8180a097.
Both the dry-run and application verified 177 validators, 334
parameters, 31 functions and thirteen modules. Diff: 1012 additions
and 236 deletions. ShellCheck, bash syntax, candidate compilation,
inverse AST verification and git diff --check passed. Preliminary
annotated BasedPyright: 1356 errors across 27 files, down 600 from
1956 (30.67%, target missed by 400 even provisionally). Distribution:
375 Any, 237 unknown argument, 232 unknown lambda, 217 unnecessary
isinstance, 167 unknown variable, 102 unknown member, ten private
usage, six assignment-type, six argument-type, four unnecessary
comparison. Structural audit passed (27 files, 156 functions,
2491 contracts, minimum 15); Deal lint passed 26 positives and
the expected DEL012 negative fixture.

Ordinary Mypy then failed with 46 'Cannot infer type of lambda'
errors in six core files. No standalone Mypy checks, pytest or
full analyzer run followed. No migration commit was created or
pushed. R71 (1956 findings) remains the validated baseline.
The archived r72-migration.patch contains exactly 47 newly typed
lambdas with positional defaults, involving 89 parameters: 15
moments (37 parameters), 11 rebuild_proofs (11), 11 simulate (11),
three numeric (six), three statistics (15), three assets (six),
and one standalone Towers (three). The 46 core errors correspond
to the core subset; the standalone lambda is a further potential
failure not yet tested.

R73 corrects the migration eligibility rather than changing Mypy,
removing default arguments, or introducing casts. The helper now
excludes every defaulted lambda and only moves result-only
postconditions on defaulted protected functions. The original
inline predicates and default values remain exactly as in R71.
Ordinary nondefaulted TypeGuard predicates retain the bool return
annotation mapping. The inverse-AST and compile checks, all
original gates and the raw upstream scan are retained. Expected
corrected batch: 130 validators and 245 parameters; verify these
counts against the actual dry-run. No extra named Python function
or runtime contract is introduced. Prefix remains _r72_check_
to preserve the already reviewed naming scheme.

The existing R35 working-tree patch must be saved and reversed
only after confirming it exactly matches the archived patch;
do not discard unrelated edits. Pull this preparation commit,
run the corrected dry-run, then reapply from the unchanged R71
Python baseline. Ordinary Mypy across core and all standalones
must pass before committing the corrected candidate, followed
by full verification. This is a corrective cycle: do not claim
another 1000-error reduction against the invalid R35 baseline.
The exact net improvement requires measurement. Callback
protocols/defaulted ensures and generic validators need a
separate cross-checker experiment. No diagnostic suppression,
contract weakening, new simulation, Rocq proof, PDF build or
main merge is claimed.

## R73 measured partial verification and R74 control-generation repair

Computer10 R36 identifies local commit
9475fd57373b98ba375abb4b93c0e1e04eac179a with empty source-status.
The application log and archived patch confirm 130 validators,
245 parameters, 31 functions and thirteen modules. The later
dry-run was refused because the migration was already committed;
the repeated commit attempt correctly found nothing to commit.
Do not reverse or reapply the completed migration.

Preliminary and full annotated BasedPyright agree at 1508 errors
in 27 files, down 448 from R71's 1956 (22.90%). Independent upstream
scan 3712, down 318 from 4030. Distribution: 375 Any, 308 unknown
lambda, 303 unknown argument, 206 unnecessary isinstance, 179
unknown variable, 111 unknown member, ten private usage, six
assignment-type, six argument-type and four unnecessary comparison.
The provisional count of 1356 from failed R35 is not a valid baseline.
The 1000-diagnostic reduction target was not met.

Ordinary Mypy passed all 24 core files and all three standalone
entry points. Contract audit (27 files, 156 functions, 2491
contracts, minimum 15), Deal lint (26 positives and DEL012 negative),
ShellCheck, ownership and eight book-template checks passed.
Pytest 134 passed in 27.94 s during repeated preflight and 28.03 s
in the archived full execution. Upstream Deal core retains 52
errors in five files. The full R36 run stopped at
deal-mypy-negative: its generated negative source remained
identical to the positive source after the old sed substitution
missed the now-named float postcondition. Exit 2, wall 303.34 s,
peak RSS 901240 KiB, zero swaps. The corrected plugin gates were
not reached. R71 remains the last fully validated baseline.

R74 updates both the ordinary and defaulted Deal Mypy control
generators to reuse a small AST-based scratch-fixture reconstruction
helper. Resolve the fixture's module-level Final lambda bindings
into the original inline decorator arguments, remove only those
resolved declarations, fail on unresolved or still-referenced
bindings, compile and round-trip the result. Both generators then
make their existing exactly-one invalid float.upper mutation.
The defaulted control still changes the denominator default and
uses a keyword-only result. No diagnostic expectation, checker
policy, runtime contract, numerical implementation or plugin
digest is weakened or changed. A local Python test of the
archived R36 fixture resolved all 26 bindings and compiled
all four positive/negative variants with exactly one invalid
expression in each negative. The installed analyzer and ShellCheck
environment must still verify the actual scripts on computer10.

The repair is isolated on a separate branch based on the
remote preparation commit, because the validated-preflight
migration is already a local unpushed commit. Cherry-pick the
repair after 9475fd5 on computer10 rather than overwriting or
diverging the remote refactor branch. Re-run full verification
in a fresh R37 evidence folder, and push only on success.
Expected count near 1508, not a new 1000-error reduction in
this corrective cycle; 27 files, 156 named functions, 2491
contracts, minimum 15, 134 tests and all 27 mandatory gates.
No simulation, Rocq proof, PDF build or main merge is claimed.

## R74 measured validation and R75 bound-default migration preparation

Computer10 R37 identifies 554dc556cd0d7351e4db5f8e4af366f284ae1c79
with empty source-status. Full make check exit 0; all 27 analyzer
gates passed (20 clean, seven expected findings), 134 tests in
27.69 s, 27 Python files, 156 functions, 2491 contracts, minimum
15, no structural problems. Ordinary and corrected Mypy clean
across all entry points. Upstream Deal core retains 52 errors in
five files; standalone upstream plugin findings are retained.
ShellCheck, Deal lint (26 positives and DEL012 negative), source
ownership and eight book templates passed. Wall 423.50 s, peak
RSS 878640 KiB, zero swaps. Both local commits were pushed.

Annotated BasedPyright 1508 (448 below validated R71's 1956,
22.90%; target missed by 552), cumulative reduction 7917 from
R64's 9425 (84.00%). Distribution: 375 Any, 308 unknown lambda,
303 unknown argument, 206 unnecessary isinstance, 179 unknown
variable, 111 unknown member, ten private usage, six assignment,
six argument type and four unnecessary comparison. The actual
R37 upstream report has 4774 errors, including 27 unresolved
repository-owned imports. This corrects the previously stated
3712 count; it is not a valid like-for-like upstream comparator.
The raw config is outside the checkout and its default execution
root differs from the annotated config. Explicitly set the raw
execution environment root and absolute inherited extraPaths.
Both scans now fail completeness verification on unresolved
repository imports (rather than silently count them as debt).
No checker diagnostic rule is disabled; keep the entire raw
report and establish a new comparable raw baseline.

R75 prepares an opt-in --bound-defaults mode of the shared
AST migration. The R35 experiment established that plain Callable
contextual typing cannot infer defaulted lambdas in Mypy.
Upstream Mypy infer_lambda_type_using_context requires matching
argument kinds; a callback Protocol is not a CallableType in
that routine. Instead, use Deal's documented single-underscore
short signature, which binds the actual protected function's
arguments and defaults and retains result for ensure. Introduce
module-local TypedDict records and typed Final lambda bindings.
Only exact original signature/default matches qualify; for ensure
the original result must be required keyword-only. Exclude generic,
variadic, shadowed, nested lambda and assignment-expression cases.
Replace free parameter loads with literal record-key access and
independently invert the body AST to verify preservation. Preserve
all other decorators and executable function bodies. Compile
all proposals, recover the complete original module AST, and
refuse stale source before writing. No new named Python functions
or numerical algorithms are added.

The short signature changes validator binding representation, not
the protected function signature, so AST equality alone is not
runtime equivalence evidence. In particular, Deal's invalid-call
diagnostics and lint inference require separate checking. Run
the existing defaulted runtime tests, independent inline plugin
controls, all regressions and ordinary/corrected Mypy before
acceptance. The migration is prepared, not yet executed on
computer10. The desired annotated target is <=508 (1000 net
reduction), but a defaulted-validator-only batch is unlikely to
meet it by itself; measure rather than claim. Follow with typed
dynamic module boundaries and generic contracts, then Dask
interface correction and the remaining legitimate defensive
validation diagnostics. No new proof, publication, simulation,
PDF build or main merge is claimed.

R75 also extends the existing contracted-caller DEL011 regression
with a typed short-signature named precondition on a defaulted
function. It must accept a positive positional value and reject
both negative positional and negative keyword values, using the
same exact diagnostic/value/path/content checks as the existing
inline and ordinary named controls. The test count and contract
inventory are unchanged. This is an additional independent lint
control, not a substitute for the defaulted runtime tests.

## R75 measured validation and R76 explicit dynamic interfaces

Computer10 R38 identifies 15571052ba97f19e77d3db0b3ce4db97ed8e4c66
with empty source-status. Both AST runs verified 60 validators,
173 parameters and nine functions across seven modules; diff 504
insertions, 84 deletions. Targeted lint controls passed twice (11
tests, 19.67 and 19.84 s). Ordinary Mypy preflight passed all
27 files. Contract and lint checks passed; 134 tests in 32.84 s
preflight and 32.43 s full. All 27 mandatory analyzer gates
passed (20 clean and seven expected findings). Inventory: 27
Python files, 156 functions, 2491 contracts, minimum 15, no
structural problems. ShellCheck, source ownership and eight book
templates passed. Full wall 430.04 s, RSS 902324 KiB, zero swaps,
exit 0. The migration was pushed.

Preliminary and full annotated BasedPyright agree at 1224
findings (284 below R74's 1508; 18.83%, target missed by 716).
Distribution: 375 Any, 218 unnecessary isinstance, 197 unknown
argument, 160 unknown lambda, 150 unknown variable, 97 unknown
member, ten private usage, six assignment, six argument type,
five unnecessary comparison. Cumulative reduction from 9425:
8201 (87.01%). Corrected raw upstream scan 3461; both local
import diagnostic lists are empty, establishing a comparable
raw baseline. Unmodified upstream Deal Mypy now reports zero
errors for the 24 core sources and all three standalone scripts,
as do ordinary and corrected Mypy. No checker rules disabled.

R76 promotes the four now-clean upstream Deal Mypy scans from
baseline to mandatory gates, retaining the full exact inventory
summary and independent positive/negative plugin controls.
Expected gate count rises from 27 to 31 (24 clean and seven
expected findings). Both corrected-plugin gates and raw
BasedPyright scans remain in place.

R76 introduces structural, runtime-checkable interfaces for
the dynamically loaded contract auditor, static lint checker and
division probe. The actual modules are still loaded at the same
canonical paths under the same distinct names. Check presence
and callable exports independently of enabled Deal checks.
Protocol declarations state the maintained source signatures;
runtime checks do not prove those signatures or return types.
Keep the original fixture contracts and counts, and preserve
module identity checks. Coverage tests receive FileAudit and
the precise path inventory, rather than ModuleType's Any.
Lint tests receive LintReport; explicitly inspect untrusted
diagnostic elements, and mutate only the selected typed outer
field of the deep-copied negative report. Malformed diagnostic
payloads, all seven mutation cases and the exact DEL011/012/021
controls remain. No blanket casts or suppression.

Promote numeric_fields, count_fields, sample_identifiers,
moment_estimates and event_estimates to public shared interfaces,
updating all known runtime and test consumers; preserve old
private spellings as compatibility aliases. The definitions
and contract expressions are otherwise unchanged. The numerical
fixtures for the standalone analysis scripts, generic finish_moment,
Dask interface discrepancies and defensive checks remain follow-up
work; their precise schemas and intentionally invalid inputs need
careful typing. Target remains <=224 annotated findings, but this
batch alone cannot be expected to remove 1000. No new named
functions or contract declarations are intended. The connector
commit is a source-level candidate, not a locally executed
repository validation. Run ordinary Mypy, structural audit,
real lint and pytest preflight followed by full verification.
No new numerical campaign, Rocq proof, PDF build or main merge
is claimed.

## R76 measured verification and R77 numerical fixture interfaces

Computer10 R39 identifies c6c9cecc7724a348daa0311b7a7cdbbadc6835b7
with empty source-status. Preliminary and full annotated BasedPyright
agree at 1120 errors (104 below R75's 1224, 8.50%; target missed by
896). Raw upstream 3358 (103 below 3461); both local-import lists
empty. Distribution: 280 Any, 214 unnecessary isinstance, 198
unknown argument, 159 unknown lambda, 152 unknown variable, 100
unknown member, six assignment type, six argument type and five
unnecessary comparison. All ten private usage findings eliminated.
Cumulative annotated reduction 8305 from 9425 (88.12%).

All 31 mandatory analyzer gates passed (24 clean, seven expected
findings). Ordinary, upstream Deal and corrected Deal Mypy all clean.
Structural audit 27 files, 156 functions, 2491 contracts, minimum
15, no problems. Deal lint 26 positives and expected DEL012 negative.
134 tests passed in 32.64 s preflight and 32.36 s full. ShellCheck,
source ownership and eight book templates passed. Full wall 428.90 s,
peak RSS 894728 KiB, zero swaps, exit 0.

R77 extends the validated runtime-checkable fixture protocol design
to the two standalone numerical verifiers. Move the unchanged
AdmissionRow and GridRow declarations to the existing shared
statistics module, import them back into the Towers verifier,
and use the same canonical schemas in test interfaces. Keep actual
dynamic modules and callable checks, no unchecked casts. Preserve
the fractional-count runtime negative test's deliberately dynamic
call rather than claim that an invalid float is a valid integer.
Corrupt table copies retain object-valued fields rather than
mutating the valid typed rows. Keep all published CSV comparisons
and Deal-generated tests. Explicitly annotate the selected generated
test function and Hypothesis strategy mapping.

Fifteen closed defaulted CLI preconditions in simulate and rebuild
are represented by named one-underscore validators; the exact
expressions are preserved and never access argv. Type the Hoeflin
mismatch reason and thirteen nested Plackett integrand predicates
that do not capture cutoff coordinates, without changing their
conditions, the nested function, or quadrature algorithm. Maintain
the 15-contract floor and all previous independent controls.
No checker setting or suppression change. This source candidate
has not been compiled or run with the pinned repository environment;
early Mypy, structural audit, lint and pytest are mandatory.
Target remains <=120 annotated diagnostics but the present batch
addresses only a subset of residual causes. Generic finish_moment,
Dask interfaces, JSON and defensive checks remain open. No new
numerical campaign, Rocq proof, PDF build or main merge is claimed.

## R77 measured validation and R78 generic-independent predicates

Computer10 R40 identifies 94ea5f24fe266608e06ce9151777ee58a63f76cd
with empty source-status. Annotated preliminary and full BasedPyright
agree at 961 findings (159 fewer than 1120, 14.20%; target missed
by 841), raw upstream 3228 (130 fewer than 3358). Cumulative
annotated reduction 8464 from 9425 (89.80%). The outstanding
population is below 1000; the ultimate remaining target is zero.
Distribution: 213 unnecessary isinstance, 169 Any, 166 unknown
argument, 152 unknown variable, 119 unknown lambda, 100 unknown
member, 25 private usage, six argument type, six assignment type,
five unnecessary comparison. Any decreased by 111; private usage
increased by 25 following typing of the numerical protocols.

All 31 mandatory gates passed (24 clean, seven expected findings).
Ordinary, upstream Deal and corrected Deal Mypy clean. Structural
audit 27 files, 156 named functions, 2491 contracts, minimum 15,
no problems. Deal lint 26 positive files and expected DEL012
negative. Pytest 134 passed in 32.29 s preflight and 32.35 s full.
ShellCheck, source ownership and eight report templates passed.
Wall 429.65 s, peak RSS 905864 KiB, zero swaps, exit 0.

R78 promotes the numerical verifier guards finite_real, valid_rows,
valid_fields_rows, valid_admissions and valid_grid to public exports,
with historical spellings retained as compatibility aliases. All
identified fixture and test consumers use their public names.
The numerical conditions and protected implementations are unchanged.

Eleven generic-independent finish_moment predicates receive named
typed lambda bindings. Unused arguments accept object; used metadata,
result, and block-collection inputs retain their structural types.
The two key-dependent indexing expressions remain inline because
a union of invariant mapping key types would lose the correlation
expressed by MomentKey. The protected generic signature and all
contract bodies are unchanged. Add precise result dictionary
annotations to the two block workers. Type the thirteen positive
identity validators in the deliberate negative fixture without
changing the failing function or its inline validators at all.
These changes use individually matched complete expressions rather
than an automated indentation-based extraction. All original
contract declarations, ordering and negative diagnostic requirements
remain mandatory. The candidate has not been executed with pinned
analyzers. Full preflight and make check required; no measured
R78 improvement, new simulation, proof, PDF build or main merge
is claimed. Dask public interface typing, dynamic JSON values and
defensive runtime validation remain important follow-up targets.

## R78 partial validation and R79 canonical-name inventory correction

Computer10 R41 checked out dc791b8849a4beb341a30ae501c14a29c879a4ae.
The archived preflight scan analyzed 27 files and found 824 errors
(no warnings or informational findings), down 137 from the fully
validated R77 count of 961 (14.26%). Distribution: 214 unnecessary
isinstance, 169 Any, 146 unknown variable, 135 unknown argument,
100 unknown member, 43 unknown lambda, six assignment type, six
argument type, five unnecessary comparison. All 25 private usage
findings disappeared. Cumulative provisional reduction from 9425:
8601 (91.26%). This is not a new validated baseline.

Ordinary Mypy passed 24 core files and all three standalone
entry points. Contract audit passed (27 files, 156 functions,
2491 contracts, minimum 15, zero problems); Deal lint accepted
26 positive files and the exact DEL012 negative control. Both
preflight and full pytest failed only the explicit repository
function inventory test, with 133 other tests passing (32.42
and 31.90 s respectively). The old _valid_rows definition name
was expected even though it was renamed to valid_rows in R78.
The Towers inventory contained the same stale private spellings.
ShellCheck, source ownership and eight book-template checks passed.
Full execution stopped before the static analyzer suite, with
exit 2, wall 58.75 s, peak RSS 435332 KiB and zero swaps.
No full annotated or raw BasedPyright scan, upstream or corrected
Deal Mypy, or 31-gate result exists for R41. The R77 validated
baseline remains 961.

R79 updates all four renamed definitions in the independent
target inventory, retaining the exact same set of callable
obligations and the minimum-15 requirement. All 22 corrected
inventory entries were checked against current top-level source
definitions in seven files. Review of twelve additional active
consumer and verification files identified a stale spelling in
check_library_layout.sh. Strengthen that duplicate finite-real
implementation guard to recognize both _finite and finite_real
definitions while allowing the canonical import. The historical
aliases in the numerical scripts remain intact. No numerical
source, predicate, test count, analyzer policy or coverage
assertion is weakened. The corrective commit is source-reviewed,
not a completed pinned-environment validation. Run the targeted
coverage regression first, then the full suite with new R42
evidence. This corrective cycle aims to validate approximately
824 findings, not claim a new 1000-diagnostic reduction. No
simulation, Rocq proof, PDF build or main merge is claimed.

## R79 measured validation and R80 Dask/CLI boundaries

Computer10 R42 identifies 149191ee1dc1cd5852f0e39e86af378003ca52ab
with empty source-status. The corrected inventory regression passed
in 0.59 s; full make check exit 0. All 31 mandatory analyzer
gates passed (24 clean, seven expected findings); ordinary,
unmodified upstream Deal and corrected Deal Mypy clean. 134 tests
passed in 32.48 s. Contract audit: 27 files, 156 named functions,
2491 contracts, minimum 15, no structural problems. Deal lint
26 positives and exact DEL012 negative; ShellCheck, source
ownership and eight book templates passed. Wall 438.53 s,
peak RSS 899004 KiB, zero swaps.

Annotated BasedPyright 824; raw upstream 3115, down 137 and
113 respectively from R77 (961 and 3228). The R41 preliminary
count is now independently confirmed in the full R42 run.
Distribution: 214 unnecessary isinstance, 169 Any, 146 unknown
variable, 135 unknown argument, 100 unknown member, 43 unknown
lambda, six assignment type, six argument type, five unnecessary
comparison. Zero private usage. Cumulative annotated reduction
8601 from 9425 (91.26%). The 1000-per-cycle target was missed in
the combined R78/R79 batch; remaining absolute target is zero.

R80 targets all twelve explicit Dask assignment/argument errors,
plus argparse Any propagation. The archived errors identify
legacy-versus-expression Generator and Array return classes and
incorrectly inferred str-only chunks parameters. Use the public
default_rng factory, treating the external result as object
until a runtime-checkable operation interface and callability
check succeed. Call the documented standard_normal operation
with the same seed, draw order, sizes and chunks. Check actual
results against the public da.Array class before further lazy
operations. No private backend imports, disabling expression
mode, casts, ignores, or eager compute introduced. The runtime
protocol establishes operation presence only; it cannot prove
the library's signature. The test uses the documented integer
chunks parameter at the external callable boundary and checks
the actual Array class and exact chunk layout. Add missing
operation and invalid-result controls to the existing two
parameterized real graph regressions. Preserve the actual
fixed-seed numerical and laziness checks.

All three CLI parsers populate typed argparse.Namespace subclasses
with their original conversion, choices and defaults. No new named
functions or Deal clauses. IQ campaign row records receive the
existing JSON schema, explicit Python float projections, a typed
task list and the same four settings; the output directory remains
excluded. Numerical sampling and pooling formulas remain unchanged.
The changes are candidate source edits, not a measured reduction:
the pinned Dask runtime and analyzers are unavailable in the
editing environment. Run targeted graph/CLI regressions and
all gates on computer10. In particular verify that the selected
public Array alias matches the actual generator implementation,
that no new Mypy or Deal-lint finding arises, and that the IQ
standalone smoke run retains the same schema and numerical output.
Do not overwrite tracked simulation evidence. Further Dask
ufunc inference, JSON, runtime validation and generic predicate
diagnostics remain. No new simulation, Rocq proof, report build
or main merge is claimed.

## R80 measured validation and R81 decoded evidence boundaries

Computer10 R43 identifies c509a67b0de232fbb6f556b52dd4e17d0166f3e5
with empty source-status. Preliminary and full annotated BasedPyright
agree at 733 findings, down 91 from 824 (11.04%); independent
upstream 3024, also down 91 from 3115. Cumulative reduction
8692 from 9425 (92.22%). Distribution: 214 unnecessary isinstance,
142 unknown variable, 130 unknown argument, 101 Any, 94 unknown
member, 43 unknown lambda, five unnecessary comparison, two
argument type and two assignment type. No private usage findings.
Eight of the twelve explicit Dask errors were eliminated; the four
remaining are two optional scheduler arguments and two reduction
return-class assignments. The zero-diagnostic target is not met.

All 31 mandatory gates passed (24 clean, seven expected findings).
Ordinary and both Deal Mypy variants clean; 27 files, 156 named
functions, 2491 contracts, minimum 15, no structural problems.
26 positive lint files and exact DEL012 negative. ShellCheck,
source ownership and eight book templates passed. Targeted Dask
38 tests passed twice (5.80 and 5.78 s); full 134 passed in
32.49 s. Full wall 433.63 s, RSS 904400 KiB, zero swaps, exit 0.
Independent IQ smoke: seed 20261126, ten scenarios, 20000
observations per scenario, two replicates, 2500-row blocks,
two workers, all diagnostics passed. Wall 1.38 s, RSS 127748
KiB, exit 0. Smoke files are outside the tracked data directory.

R81 addresses the four explicit Dask errors with the public
LocalCluster callable boundary (preserve documented None dashboard
disable), conditional performance_report creation with an actual
string, and runtime public Array checks for both test reductions.
Preserve the original scheduler context nesting, exact chunks,
ddof=1 and shared compute. No private backend or suppressed rule.

Decode plan, result and retained asset JSON as objects, then check
container/key/field types before consumption. Keep the original
asset record and all its fields; the test's schema cast follows
explicit checks of all AssetData fields and optional values.
The production writer retains its independent numeric checks.
The retained document manifest needs only its schema discriminator.
Use separate named standard-library mock objects for compute,
Future.result, context entry and exit; preserve both invalid
returns and exact call assertions, additionally checking both
context entries. No real distributed cluster is launched by that
test. Share the typed root argument namespace between the two
audit CLIs. Check actual text captures on failed lint subprocesses
rather than propagating Any. Preserve the fail-closed diagnostics
and all existing contracts.

No new named functions, contract changes, numerical campaign or
proof claim. The candidate is source-reviewed, not executed in
the pinned environment. Early Mypy, contracts, lint, Dask and
static-lint tests plus the full 31-gate suite are required.
Remaining defensive checks, unknown Dask/NumPy and SciPy results,
generic validators and dynamic numerical module exports still
need substantive remediation. No main merge or PDF rebuild.

## R81 measured failed validation and R82 corrective candidate

Computer10 R44 checked commit 70c2c1b1f3248f8172806c213132d491ec591fd6
with an empty source-status file. Annotated BasedPyright preflight
and full scans both measured 698 findings; raw upstream measured
2989, down 35 from 3024. Annotated decrease 35 from 733 (4.77%),
and 8727 from 9425 (92.59%). Distribution: 214 unnecessary
isinstance, 156 unknown variable, 130 unknown argument, 94 unknown
member, 55 Any, 43 unknown lambda, five unnecessary comparison
and one argument type (LocalCluster dashboard_address). The
annotated and upstream scans use the same 27 source files.

The mandatory gate failed: 21 clean, seven expected findings and
three unexpected findings (28 of 31). The ordinary, upstream
Deal and corrected Deal core Mypy gates each report the same
no-untyped-call error at reporting/simulate.py:1561:46, for
performance_report. The three standalone analyses pass in all
three Mypy variants. Targeted 66 tests passed in 26.39 s; full
134 tests passed in 31.76 s. Contract audit remains 27 files,
156 named functions, 2491 contracts, minimum 15, no problems.
Static Deal lint passed 26 positive files and exact DEL012
negative. ShellCheck, ownership and eight templates passed.
Full make check exited 2; wall 428.32 s, peak RSS 894100 KiB,
zero swaps. R44 is measured but not a validated baseline;
R43 remains the last fully successful run.

R82 repairs the one strict Mypy call regression by binding the
nonempty string filename to the public performance_report
factory with the previously validated partial-call pattern and
invoking a typed zero-argument callable. Test the diagnostics
choice, exact filename, dashboard disabled/address values and
nested context entry/exit order with mocked scheduler objects;
the actual Dask graph is still built by the existing regression.
No production simulation or HTML report is emitted by the test.

Eighteen independent result-class checks now accept object at
their predicate boundary; the protected function signatures,
predicate bodies, parameter binding, decorator order and runtime
tests are unchanged. These predicates verify the actual return
value, not whether its annotation already promises the type.
No argument-dependent numerical contract is widened and no
runtime type predicate is deleted. No new functions, casts,
ignores, analyzer exclusions or contract-count changes.
The LocalCluster documented optional dashboard argument still
has a pinned-inference diagnostic; do not replace None with a
dashboard address simply to satisfy the type checker.

Local Python 3.13.5 parsed and compiled all 27 sources. An
AST comparison retained all 156 named functions, all 2491
decorators, every lambda body and signature, and the minimum
of 15. An isolated execution of the exact extracted scheduler
block with standard-library mocks passed four paths: disabled
diagnostics, enabled diagnostics, invalid Future and invalid
manifest. These checks are not a pinned Deal, Dask or Mypy run.

This is a corrective candidate, not measured green evidence.
Run the full pinned validation on computer10 with fresh R45
logs. Remaining absolute reduction target is zero; the previous
1000-per-cycle target is infeasible with only 698 findings.
No main merge, Rocq proof, report rebuild, or numerical evidence
regeneration is claimed.

## R82 measured validation and R83 checked collection boundaries

Computer10 R45 identifies d147c49bf78a59cad1ac26356bcf7550c5df1e22
with empty source-status. The annotated preflight and full BasedPyright
scans agree at 680 findings (down 18 from the failed R44 and 53 from
the last green R43). Independent upstream 2971, down 18 from R44
and 53 from R43. Cumulative annotated reduction 8745 from 9425
(92.79%). Distribution: 196 unnecessary isinstance, 156 unknown
variable, 130 unknown argument, 94 unknown member, 55 Any,
43 unknown lambda, five unnecessary comparison and one argument type.

All 31 mandatory gates passed (24 clean, seven expected findings),
including all ordinary, upstream Deal and corrected Deal Mypy
checks. 134 tests passed in 31.68 s; targeted block tests four
passed in 2.88 s. Contract audit 27 files, 156 named functions,
2491 contract decorators, minimum 15, zero problems. Deal lint
26 positive files and exact DEL012 negative, ShellCheck, Python/Rocq
ownership and eight book templates passed. Full make check exit 0,
wall 428.09 s, RSS 889256 KiB, zero swaps. The Mypy regression is
closed, and R45 is the latest green baseline.

### R83 candidate — 50% net reduction policy

At Anders Hellström's request, the new minimum objective replaces the
earlier absolute 1,000-error target: reduce the last fully validated
annotated BasedPyright count by at least 50% per cycle. For R46 the
baseline is 680, the target is at most 340, and the required measured
net reduction is at least 340. Use floor(B / 2) for an odd baseline B,
and retain zero once reached. Compare identical rules, pinned packages,
and all tracked Python sources. Independently record upstream
BasedPyright and all other mandatory gates. An incomplete or failed
validation does not reset the baseline.

R83 expands the reviewed but uncommitted collection-boundary draft
across production, audit and test code. Runtime class predicates no
longer assume the very container or scalar type that they check.
Use object or read-only Sequence/Mapping annotations for the actual
shape obligation, and project arbitrary values only after the concrete
class guard. Where the same predicate requires arithmetic, the existing
finite_real guard narrows each inspected cell before its arithmetic.
Keep independent numerical, equality, type and shape clauses; do not
widen a mathematical domain to make the checker quiet.

Annotate existing collection accumulators and the two standalone CLI
namespaces, and retain the same mandatory regex capture groups via
finditer. The Towers reference boundary examines the actual run_path
exports and all case fields, uses the existing finite-real and numeric
projection helpers for quadrature results, and preserves the exact
reference integrals, root-solver parameters, marginal probabilities and
case order. Check actual Delayed block, reference, terminal and document
graph nodes before typed use. Preserve task creation, RNG seeds,
chunk sizes, scheduler settings, compute order and report destinations.
For selected test/campaign compute calls the variadic public callable
promises only object results; independently require a tuple, its
expected arity, and the concrete record/key/cell shapes before using a
typed schema. No unchecked assertion of numeric worker-result types.

Maintain all existing mandatory checks and fixtures, including the
negative fixture's original inline nonnegative postcondition, original
return -1, exact expected DEL012 failure and the same 13 postconditions.
The non-failing negative-fixture predicates receive explicit types;
they do not repair the intentional violation. Extend existing
regressions with malformed Dask graph handles and numerical exports,
plus the original one-field-at-a-time negative lint diagnostic
mutations. No analyzer configuration, stub, dependency pin, source
inventory, proof, report source, PDF or retained simulation output was
changed. No numerical campaign was launched.

Local Python 3.13.5 parsed and compiled all 27 tracked Python files.
The repository's own extracted source-only audit (without executing
Deal decorators) found 156 functions, 2491 Deal decorators, minimum
15 distinct per function, and zero duplicate, missing, below-floor or
documentation findings in both R82 and R83. Compared 156 function
signatures and all 2533 decorator slots, including non-Deal decorators;
resolved named lambdas, stripped identity projections after guards,
normalized the equivalent zero literal and substituted the checked
cell bindings. No remaining predicate or decorator-expression AST
difference. This is a structural comparison, not a semantic proof.
An isolated comparison of the original and revised actual extracted
functions gave 380 matching finite input outcomes (27 Hoeflin shape,
176 Towers shape, 133 lint acceptance, 44 number-format cases).
The actual extracted reference integrals and SciPy root solve gave
exactly identical five Towers case records and empty non-Towers case
records on the available NumPy 2.2.4/SciPy 1.15.3 environment;
the source digests necessarily reflect their respective revisions.

The R45 annotated diagnostics were mapped to original source lines and
changed typed predicate spans. More than half of the archived
diagnostic locations intersect the candidate's edits. This is a scope
measure only: it cannot establish that every affected diagnostic is
removed or that no new diagnostic is introduced. The pinned
BasedPyright, Mypy, Deal, Dask, pytest and ShellCheck executables are not
available in the editing environment. Do not report R83 as green or
claim that the 50% metric has been achieved until the R46 preflight and
full computer10 make check results are available, including the exact
negative control. Retain the existing raw and annotated reports and
all 31 mandatory gates; record any regression with the source commit.

## R83 measured preflight and failed R46 validation; R84 scalar boundary repair

Computer10 R46 pulled 6f4393d1b64759ddc7f352dd80e1d89182600d7b
and analyzed all 27 tracked Python sources with the existing annotated
BasedPyright configuration. The pasted transcript reports 294 errors,
zero warnings and information findings, and 8.999 s analyzer time.
Compared with the last fully green R45 baseline of 680 errors, this is
386 fewer findings (56.7647% reduction); the <=340 numerical target
was met. Relative to the original annotated baseline of 9425, the
provisional cumulative reduction is 9131 (96.88%).

ShellCheck, Python/Rocq source ownership, all eight report templates
and the contract inventory passed (27 Python files, 156 named
functions, 2491 decorators, minimum 15, no problems). The intentional
negative control retained its single DEL012. However, Deal static lint
reported three DEL021 findings at reporting/simulate.py:289, 296, 300:
the scalar quadrature projection called numeric_fields, whose general
mapping interface correctly permits KeyError, outside a caller whose
exception contract does not permit KeyError. Full make check stopped
at lint with exit 2, wall time 24.86 s, maximum RSS 570916 KiB and
zero swaps. Tests and the ten-analyzer suite did not run. The transcript
does not supply the individual 294 diagnostics, full upstream scan or
full validation archive contents. The last green baseline is therefore
still 680, not 294. Do not count R46 as green.

### R84 corrective candidate

Replace the three artificial singleton map projections by one scalar
boundary, checked_reference_joint, reusing finite_real and the
maintained SciPy quadrature. Its 15 distinct contracts specify the
callable, finite cutoffs and correlation, their maintained numerical
domains, real finite probability, marginal Frechet bounds, allowed
exceptions and effects. Evaluate the quadrature exactly once per
call; reject malformed numeric exports and out-of-bounds results
without coercion, including when runtime contracts are disabled.
Use explicit export lookup checks so missing required exports fail
with the existing TypeError contract. The original reference_data
exception and effect contracts, all other existing predicate
expressions, solver bracket/tolerance, probabilities, case order and
source digests are unchanged. No analyzer rule, excluded paths,
dependency pin, stub, suppression, or negative fixture is changed.

Extend the existing regression with absent/malformed exports,
nonfinite/non-real quadrature results, impossible probabilities and
a successful scalar with a single invocation. Include the new
function in the independent protected contract inventory. Source
audit now finds 27 files, 157 named functions, 2506 decorators, minimum
15 and no problems. All 27 compile under local Python 3.13.5, and exact
AST comparison preserves all 156 previous signatures and 2533 previous
decorator slots (including non-Deal decorators). Isolated execution
of extracted source bodies using the local SciPy 1.17.0/NumPy 2.3.5
environment (without Deal or Dask) reproduced all five Towers cases
and source digests exactly, preserved both empty non-Towers reference
records, and passed 15 scalar/export-boundary cases. This does not
substitute for the pinned runtime, Deal lint, Mypy, or BasedPyright.

Run the complete validation again on computer10 as R47. The required
next green count remains <=340 against R45; after a green result B,
the following cycle must reach <=floor(B/2) with unchanged rules and
source inventory. For example, if 294 becomes the green baseline, the
next target is <=147. Upload the fresh archive including individual
annotated and upstream diagnostics to support the next root-cause
batch. No new green count, report regeneration, proof result, or
production campaign is claimed by this corrective candidate.

## R84 measured R47 validation; R85 ordered random seed catalog

Computer10 R47 ran commit 30a6178ed408661a77df2e9e8e0d18e9855e9c23.
The archived annotated preflight and full BasedPyright run agree on 293
errors with zero warnings or information findings across 27 files, 387
fewer than the last green R45 count of 680 (56.91% reduction). The raw
upstream run reported 2609 errors. ShellCheck, source ownership, eight
book templates, Deal contract inventory (157 named functions, 2506
decorators, minimum 15), positive Deal lint and exact DEL012 negative
control all passed. All 134 tests passed in 32.40 seconds. Three mandatory
Mypy gates (ordinary, upstream Deal, corrected Deal core) failed on the
same single attr-defined error, tests/test_dask_block_scale.py:417:27:
accessing reporting.simulate.runpy when that imported module is not
explicitly re-exported. Full make check exit 2, wall 427.83 seconds,
RSS 899620 KiB. R47 is not a new green baseline. Patch the canonical
standard-library runpy module directly in the test instead; retain the
same mocked function and exception-control assertions.

At Anders Hellström's request, R85 switches the actual campaign CLIs to
the supplied random_seeds.txt catalog (100 exact distinct roots, first
eight by default, up to 100 explicitly selected). The maintained shared
parser adds 15 distinct contracts, validates the file without network
access, returns an immutable ordered sequence and hashes its exact bytes.
Shared reporting retains its existing generator offsets and block tags;
the IQ-differences CLI uses one selected root per replicate with
SeedSequence domain tag 1004, zero-based scenario and block indices.
The original dates used as fixed regression-test seeds are not production
defaults and are retained where they protect previous numerical controls.
New configurations and output manifests bind the root prefix and catalog
hash; historical numerical artifacts, PDFs, and proof evidence remain
unmodified.

Local Python 3.13.5 compiles all 27 sources. The repository's source-only
audit finds 158 named functions, 2521 contracts, minimum 15 and no
missing or duplicate declarations. Isolated execution of the exact
extracted parser and its 13 input/result predicates accepts all 100
supplied roots and rejects nine malformed payloads. The shared model
offset mapping yields 500 distinct uint32 values for this catalog.
Evaluation of the actual standalone task-seed comprehension with NumPy
and a mock task factory gives 20,000 distinct uint64 task seeds across
10 scenarios, 100 roots and 20 blocks, preserving the 8-root prefix in
each scenario. These are finite seed-level checks, not evidence of
independent samples, Dask execution, or correctness of any model.

The pinned runtime and static suite are not available in the editing
environment. Continue the full validation as R48 before running a
production campaign. The validated reduction baseline remains R45
(680), and the required next green annotated count remains <=340.
No analyzer rules, dependency pins, Python source inventory, negative
control, report source, PDF, or retained campaign result was changed.
The additional 100-root dry-run test does not draw observations.

## R85 measured R48 validation; R86 manifest and runtime-boundary batch

Computer10 R48 identifies b995458e82327ebf039090c873f2f0ec911d63b8.
The new random.org plans both passed: eight roots, 40,000,000 samples
per case, 3303 lazy tasks; 100 roots, 500,000,000 samples per case,
41207 lazy tasks. Both recorded the supplied catalog SHA-256
1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3.
Neither plan generated observations or rewrote retained campaign
assets. The pinned full tests passed 134/134 (34.26 s in make check;
the separately retained test log reports 34.69 s). ShellCheck, source
ownership, templates, positive Deal lint and its exact DEL012 negative,
and all 158 functions / 2521 distinct-counted contracts at minimum 15
passed.

Annotated BasedPyright reported 296 errors, zero warnings/information
over 27 files (9.027 s), compared with 293 in R47 and 680 in the last
fully green R45; the provisional reduction from R45 is 384 errors,
56.47%. Independent raw upstream was 2625. The three mandatory Mypy
core gates failed on exactly one error at reporting/simulate.py:1509:
a list concatenation inferred list[InputDigest | dict[str,str]] rather
than list[InputDigest]. Full make check exit 2, elapsed 431.08 s,
RSS 910760 KiB, zero swaps. The last green baseline remains R45.

R86 creates the source_digests: list[InputDigest] with contextual
record typing before appending the seed-source record. The actual
manifest ordering, keys, values and hashes are preserved. In the same
batch, distinguish runtime class-inspection inputs from their declared
static types. Widen the inspected values to object or the direct
predicate's argument to object; retain the literal isinstance and
all subsequent original expressions. The widening is not a claim that
an unknown value has a narrower class. The pinned Deal 4.24.6 definition
extractor does not retain nested AnnAssign bindings in synthetic
contracts: do not introduce nested named aliases that would make these
checks unevaluable. Preserve direct casts to object and the same actual
runtime tests. Materialize the existing dictionary key sets for exact
schema comparison. Bind the two block finalization predicates to their
actual typed arguments without changing their expressions. The
intentional inline negative fixture remains byte-identical.

Use one opaque pytest scalar comparison factory for numerical tests,
preserving pytest.approx itself, its installed implementation, all
arguments and tolerances, and comparison directions. At existing JSON,
Dask and subprocess boundaries widen dynamic results to object before
the already-present schema checks. Retain the original input-rejection
cases, including deliberately malformed lists/dictionaries. Explicitly
check synthetic AST location attributes are integers before comparing
or repairing them; valid AST correction uses the same conditions and
bytecode. No external library stub changes, suppressed analyzer rules,
weakened tests, source inventory changes, or result regeneration.

The local source-only audit preserves 27 Python sources, 158 named
functions, 2521 contracts, minimum 15 and no findings. All 27 compile
with Python 3.13.5. AST comparison of all existing signatures and
2563 decorator slots, resolving named predicates and identity type
widenings, retains the Deal conditions; the non-Deal parametrization
only constructs the same empty lists/dicts with explicit element
types. The extracted finalizer gave identical manifests and rejected
a changed seed-file hash in both implementations; six isolated AST
repair cases gave identical code and corrected locations. These
checks do not replace pinned Deal/Mypy/pytest execution.

The batch intersects 157 of the 296 archived diagnostic locations
by changed source line (53.04%). This is a scope
estimate, not a measured error reduction. Aim for a new count <=148
against the R48 provisional count, and require <=340 against the last
fully green R45 baseline. Run full R49 before accepting any new green
baseline. If a gate fails, record it rather than count an incomplete
run as success.

## R86 measured R49 validation; R87 scalar/array boundary batch

Computer10 R49 checked 6bf2852f16596f83494ba909dfc7f5d6593762ff.
The full validation exited 0 (elapsed 430.11 s, maximum RSS
899660 KiB, zero swaps). The separate statistical regression log
passed 134/134 tests (34.72 s); make check passed 134/134 (34.32 s).
All mandatory Mypy, Deal Mypy, compatibility, lint, static analyzer,
positive and exact negative-control gates passed. The source audit
retained 27 Python files, 158 named functions, 2521 distinct-counted
contracts and the minimum 15.

Annotated BasedPyright: 158 errors, no warnings or information,
27 files (9.114 s). Relative to R48's provisional 296, the measured
net reduction is 138 (46.62%), missing the provisional 50% target of
148 by 10 findings. Relative to the previous fully validated R45
baseline of 680, the net reduction is 522 (76.76%), meeting the
validated-cycle target. Raw independent upstream scan: 2489 errors
(8.768 s), down 136 from R48's 2625. R49 is now the fully green
baseline; the next permitted annotated count is floor(158 / 2) = 79.
No raw upstream or overlapping analyzer count is counted toward that
target.

R87 separates eager scalar coefficients from lazy vector operations
in the historical Dask Array engine, preserving binary64 expression
order and the order, shapes, sizes and root addresses of the original
random draws. Keep actual array divisions as Dask operations, and
verify that array and delayed-task results have their expected public
runtime class before using them. Keep cutoff/reference tasks lazy.
The block engine has only additional terminal-task class checks;
its default workload, root list, block addressing and numerical
workers do not change. In the distributed branch validate the actual
LocalCluster construction and synchronous context result, preserving
the documented None dashboard setting; local compute checks the
actual returned tuple before extracting the manifest. The Array
engine's graph-key tokens may differ because Python and NumPy scalars
have different types; this does not imply a different random stream.
Do not compare task identifiers as empirical simulation evidence.

Narrow admitted Towers records only after the existing complete
field and finite-scalar validation. Keep the independent BASIC grid
quadrature and accumulation order, validating its NumPy reductions
as finite real scalars before normalization. The Hoeflin limit uses
a real math square root on its positive fixed correlation. The
IQ-gap driver checks the actual NumPy uint64 child word before int
conversion, verifies the Delayed result of each unchanged submission,
and retains already validated Python float summary values for JSON.
Its three analytic values are checked after ndarray.tolist. All 100
random.org roots, first-eight default, model tags, seed addresses
and seed-file SHA-256 remain unchanged.

Retain all numerical comparison tolerances, pre/postconditions,
negative fixtures, analyzers, dependencies and source inventory.
The two truthiness predicate adaptations widen their inspected
objects without changing the truth test; the Hoeflin limit predicate
uses the same positive square-root coefficient. The existing
small-graph tests additionally reject an invalid array-division
result. The large-graph test counts the same completed row
dependencies via delayed(len) on their list, rather than an
untyped variadic lambda; its scale limits are unchanged.

Local source-only checks: Python 3.13 compilation of all 27 files,
the extracted structural contract auditor (158 functions,
2521 distinct contracts, minimum 15, no findings), and identical
function signatures and direct decorator slots. On the available
NumPy/SciPy versions an eager NumPy surrogate of all three Array
builders produced 74 exact matching result rows (16 Hoeflin,
10 Towers, 48 sequential); actual Dask laziness and graph counts
are NOT established by that surrogate. Actual NumPy/SciPy
calculation bodies yielded bit-equal three BASIC grid and four
admission records, with matching outcomes on 78 malformed-row
mutations/inputs. All six tested IQ modes/configurations produced
identical generated arrays and analytic values, and 2000 sampled
IQ root/scenario/block addresses produced identical child words.
The pinned static analyzers and Dask/Deal runtime are not installed
in the editing environment; do not treat these local checks as
a new green validation.

The changes intersect exactly 79 of the 158 archived diagnostic
locations by changed source line; scalar upstream corrections may
also remove downstream diagnostics. This is a scope estimate, not
an actual count of fixed errors or guarantee of a 50% reduction.
Run full R50 on computer10; require at most 79 annotated errors
and all mandatory gates green before accepting a new baseline.
No retained campaign outputs, report or Rocq files were regenerated.

## R87 failed R50 lint; R88 immutable report-model coefficients

Computer10 R50 checked e40b9ca9245141cdcf86f98913384f95940dbc40.
The independent Deal lint stopped before the extended analyzers and
runtime tests: 26 positive files were scanned, positive return code
14, 14 DEL021 (raises contract error) diagnostics for ZeroDivisionError,
make check exit 2. The exact deliberate DEL012 negative fixture still
passed its expected-finding control; no isolated failures were
reported. Thirteen findings are in reporting/simulate.py (three in
graph_hoeflin and ten in graph_sequential), and one in
analyses/iq-test-differences/simulate.py (simulate_block). The
2.3 KiB R50 diagnostic archive contains no BasedPyright, Mypy or test
results. R50 is not a completed validation; do not infer a count
from the R87 touched-line estimate. The last green baseline is
R49 (158 annotated errors, 2489 raw upstream); R51 must still
reach <=79 annotated errors and pass all mandatory gates.

R88 computes the invariant scalar terms once as ordered immutable
NamedTuple records at module initialization. Both graph engines
consume the same eight fixed positive Hoeflin battery sizes and
the same three sequential initial counts, each with four ordered
future-count cases (including the limit). Shared theoretical
coefficients eliminate duplicated graph-stage arithmetic; Array
engine posterior/residual weights still use the original operation
order and binary64 values. Actual vector divisions, generator
draws, task submission, block worker methods and result checks
remain as in R87. The IQ block's fixed square root of 8/9 is a
named scalar model coefficient; the vector division by three
remains NumPy's operation. All denominators in these tables are
fixed positive report-model constants. There is no exception
suppression or new ZeroDivisionError permission in the affected
functions. Reusing these immutable values is a model refactor,
not a lint-rule or exception-contract change.

The large-default-graph regression independently reconstructs all
eight battery coefficients, three posterior factors and twelve
case tuples with exact equality, preserving every existing
graph-scale assertion. No tracked Python file, named function,
contract, negative fixture, dependency pin or analyzer configuration
was added, removed or weakened. Root catalog SHA-256 remains
1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3;
eight default roots and capacity for 100 are unchanged.

Local Python 3.13 compilation and source-only contract coverage
audit: 27 files, 158 named functions, 2521 distinct contracts,
minimum 15, no findings; all existing function signatures and
decorator ASTs are identical. Structural comparison removed all
14 reported division expressions from the three affected functions
without editing raises contracts or disabling Deal lint. An eager
NumPy substitute for the three historical Array builders matched
74 rows exactly, and a block-task recording surrogate matched
64 Hoeflin/sequential task payloads and metadata exactly. The IQ
cross-group block reproduced all three 20,000-value estimand arrays
exactly on the same root. These tests establish local numerical
and structural equivalence only, not pinned Deal lint, true Dask
task execution, or a measured static-analyzer reduction. The
pinned environment remains on computer10; run the full R51
validation there before accepting a new green baseline. No
publication data, Rocq proof files or random seed inputs were changed.

## R88 measured R51 lint/listed tests; R89 scheduler factory boundary

Computer10 R51 checked e356c3d94a69847b73105e475a17d41e7326129f.
Deal lint completed successfully: all 26 positive files clean
(return code 0), deliberate negative fixture unchanged (the exact
DEL012 at line 91, return -1), no isolated failures. The immutable
coefficient refactor therefore resolved all 14 R50 DEL021 findings.
The statistical regression suite then ran 134 tests: 133 passed and
one failed in 35.31 s, exit 1. The failure was
test_dry_run_reports_scaling_without_touching_published_results:
the Mock installed at dask.distributed.LocalCluster was also used as
the second argument of isinstance, which must be a runtime class.
The R51 archive has no extended analysis logs, so neither a Mypy
result nor a BasedPyright count can be inferred. R49 remains the last
fully green baseline (158 annotated errors, 2489 raw upstream); the
next target is <=79 annotated errors with every mandatory gate passed.

R89 separates the reexported Dask constructor binding from the
canonical public distributed.LocalCluster runtime class. This retains
both nominal checks: on the constructed object and on the synchronous
context entry result, while allowing an independent replacement of
the constructor in tests. Import both bindings only in the distributed
execution branch; planning still neither starts workers nor requires
Bokeh. The test mocks now specify the actual LocalCluster class rather
than pretending any arbitrary object satisfies it. Two additional
negative paths independently reject a malformed constructor result and
a malformed context entry result. The latter must still call the
cluster exit; neither may create a client, submit work or overwrite
the published manifest. Retain the existing invalid-Future,
invalid-manifest, valid-manifest and optional diagnostic lifecycle
assertions and resource/None dashboard checks.

Local source-only audit under Python 3.13: all 27 files compile,
158 named functions, 2521 distinct-counted Deal contracts, minimum
15; no audit findings. All signatures and decorator ASTs remain
identical. The exact edited distributed-branch AST, executed with an
isolated nominal class and standard-library mocks rather than Dask,
passed six cases: malformed construction, malformed entry, invalid
Future, invalid payload, valid payload and nested diagnostic
lifecycle. This does not substitute for running the full pinned
computer10 test and analyzer suite against the actual library.
No source inventory, dependency pin, analysis rule, negative fixture,
report asset, proof or seed catalog changed. Run full R52; do not
accept a new green baseline without measured counts and all gates.

## R89 measured R52 reduction; R90 checked lazy reductions

Computer10 R52 checked 225d7cb5645abc4bd64509dc6c8edc64e794e2e1.
Deal lint completed (all 26 positive files and exact DEL012 negative),
contract audit retained 27 files, 158 named functions, 2521 distinct
contracts and minimum 15. All 134/134 statistical tests passed (35.19 s
separately, 34.86 s in make check), including the repaired distributed
scheduler boundary and all new scalar coefficient checks.

Annotated BasedPyright scanned the same 27 files with 71 errors, no
warnings or information (9.384 s), a reduction of 87 from R49's 158
(55.06%). Raw independent upstream: 2402 (9.646 s), down 87 from 2489.
The provisional annotated count meets the <=79 target. However, the
ordinary strict Mypy core, Deal Mypy core and compatibility core gates
all failed on the same five independent errors in two files: four
untyped calls to Dask Array mean/var in reporting/simulate.py
(580, 836), and one non-reexported module attribute simulate.da in
tests/test_dask_simulations.py:863. The three analysis-specific Mypy
scans and all remaining mandatory analyzer gates passed. Full make
check exited 2, elapsed 437.62 s, maximum RSS 916788 KiB, zero swaps.
R52 is not a new fully validated baseline despite reaching the
numerical reduction target; R49 remains the last green count of 158.

R90 binds the actual documented Dask reduction calls through the
standard-library operator.methodcaller, with exactly the existing
method names and arguments (mean, var(ddof=1), sum, mean(axis=1),
sum(axis=1)). The callable result type is object, not an assumed
Array. Before reduction, inspect actual lazy array intermediates,
masks and slices; before any summary submission, require public
Dask Array results. Preserve the existing vector ufuncs, RNG
draws, threshold dependencies, estimator formulas, and count order.
The test patches the independently imported dask.array module
rather than reaching through a non-reexported reporting attribute.
It also exercises rejection of malformed reduction results. Use the
same standard-library binding for the actual distributed compute
and Future.result methods, retaining the single-Future guard. For
both manifest graph counts, validate the real mapping graph inputs
and HighLevelGraph merge output; use the original graph objects and
the same public merge and count. No flattening or execution of Dask
graphs is introduced.

The IQ seed path validates the one-word shape/native uint64 dtype,
then uses ndarray.tolist and checks the exact Python integer range,
avoiding a partially typed NumPy scalar class alias. Preserve every
SeedSequence address, byte snapshot and first-eight default. Express
the two equicorrelation lower-bound predicates using scalar division
with an explicit k>=2 guard. Their interval and accepted domain are
unchanged; the guard rejects an invalid count independently rather
than dividing by zero. Preserve every distinct contract and all
exception contracts. No analyzer rules, stubs, pins, negative
controls, source inventory, report outputs or formal proof files
were changed.

On available Python 3.13/NumPy, a NumPy-backed Array surrogate
returned exactly the same 74 sample summary rows and 268 reduction
method signatures (names, shapes, positional and keyword arguments)
as R89. Both malformed reduction controls rejected opaque returns.
All 99 allowed integer battery-size correlation bounds matched the
previous NumPy expression bit-for-bit and 495 endpoint/neighbor
comparisons matched. All 2000 sampled root/scenario/block addresses
produced exactly the prior Python integer child seed. The graph
merge surrogate preserved count/deduplication and rejected invalid
inputs/returns in both entry points. The 27-file source-only
contract audit and compilation passed with 158 named functions and
2521 distinct contracts, minimum 15; signatures and decorator ASTs
are unchanged. These local surrogates are not tests of the pinned
Dask/Deal/Mypy implementations.

R90 intersects 37 of R52's 71 annotated diagnostic locations by
changed source line (52.11%); lines touched do not establish the
number of eliminated errors. Target <=35 against the measured but
not-yet-green R52 count, while the mandatory green acceptance
threshold against R49 remains <=79. Run the complete R53 validation
on computer10, including all five former Mypy errors and every
negative control, before accepting any new baseline.

## R90 measured R53 reduction; R91 typed external and contract boundaries

R53 (clean source revision `35f2445f4e42e6f22af3fc664db00eb58ade5eef`,
computer10) completed all analyzer scans. The annotated scan found 37
errors, zero warnings or information diagnostics, across the same 27
Python sources (8.964 seconds); the raw upstream scan found 2368 errors
(9.084 seconds). The reduction from provisional R52's 71 is 34/71
(47.89%, two errors short of the <=35 target); the reduction from the
last fully successful R49's 158 is 121/158 (76.58%). R53 passed 134
runtime tests both before and within make check (34.52 seconds within
make), the 26-file positive Deal lint corpus and the independent
DEL012 negative control, Pyflakes, Pylint-errors, Ruff correctness,
Bandit-high and all specialized Mypy and Deal interface controls.
However, strict core Mypy, Deal Mypy and corrected Deal core all found
the same remaining error: missing generic Future type arguments in
reporting/simulate.py:1964:50. These are overlapping reports of one
error, not three. The full make check exited 2 after 431.40 seconds
(maximum RSS 878560 KiB, zero swaps). R53 is not a green baseline.

R91 retains the existing nominal distributed Future check and invokes
its real result method on the already validated receiver. Neither the
Future payload nor the cluster context's enter result is assumed to
satisfy the manifest or LocalCluster schema. The existing checks
remain authoritative, with the same scheduler lifetime and arguments.
Bind the real public base.compute and from_delayed functions before
partial application, keeping results opaque until the existing checks.
Use the same SciPy proportion_ci method and arguments in the
independent test DAG; validate its actual lazy receiver and result.
No execution options, task dependency or numerical estimator changed.
The five compute bindings remain module-local to retain the exact
27-file analyzer inventory and avoid adding scheduler imports to
the otherwise scheduler-independent shared numerical library.

Use the concrete integer and (integer, string) block-key schemas in
the two module-level count predicates instead of an unbound type
variable. Compare keys while traversing the tiny per-block case maps;
each valid mapping contributes exactly its selected case, and a
missing key independently fails. Preserve the generic public
finalizer signature and all fifteen distinct contracts. Extend its
existing test to cover both key schemas, missing selected keys,
inconsistent sample totals, and an independently corrupted returned
rare count with otherwise valid nested counts.

Extract the Towers close exception-reason predicate with a typed
full argument list, retaining both default tolerance values and
keyword acceptance. Only the private validator can accept its
tolerance arguments positionally; the protected function's public
keyword-only signature is unchanged. Keep the same math.isclose
semantics. The IQ analytic-array predicates compare one-element
slices in the original floating dtype and use a zero-dimensional
view for the preexisting scalar math.isclose, preserving the
independent three-element shape contract. The sequential negative
tests call the actual contracted function with precisely the original
invalid tuples; no inspect.BoundArguments Any values cross the
call boundary. Use NumPy's own uint64 maximum for the overflowing
count fixture (unchanged integer value).

Local Python 3.13 source compilation and the repository's source-only
audit passed: 27 Python files, 158 named functions, 2521 distinct
contracts, minimum 15, no missing/duplicate/undocumented or
below-floor entries. All function signatures and direct decorator
counts match R90; only the Towers reason decorator intentionally
refers to a named validator. In NumPy 2.2.4/SciPy, 40840 IQ predicate
comparisons across float16, float32, float64 and longdouble agreed;
30 IQ analytic rows matched byte-for-byte; 150 Towers reason
comparisons with default/explicit tolerances agreed; 480 valid-key
count/rare checks agreed and 160 missing-key controls rejected.
The real block worker and finalizer bodies agreed for both schemas
and the deterministic rare-count predicate rejected the corrupted
result. A local context/Future surrogate preserved receiver identity,
payload and lifetime. These checks did not run the unavailable pinned
Deal/Dask/Mypy/BasedPyright stack and are not a substitute for it.

R91 intersects 29/37 R53 annotated diagnostic locations by source
line (78.38%); this is an edit-scope measure, not an observed reduction.
The R54 provisional target is <=18, and the mandatory last-green
acceptance threshold remains <=79 with every gate passing. Preserve
the deliberate negative fixture unchanged, even when it contributes
diagnostics. Analyzer settings, source inventory, package versions,
published outputs and the random.org seed catalog remain unchanged.
The decisive verification is the full R54 validation on computer10.

## R91 measured R54 reduction; R92 final production typing boundaries

R54 (clean source revision `31fc0c2fa7bcfb1dd3d9814f7587cb7e3c968a92`,
computer10) found 9 annotated BasedPyright errors, no warnings or
information diagnostics, in the unchanged 27-file inventory (9.255
seconds). The raw upstream scan found 2341 errors (9.286 seconds).
The consecutive reduction from R53's 37 is 28/37 (75.68%), achieving
the <=18 target, and the cumulative reduction from the last fully
successful R49's 158 is 149/158 (94.30%). The 134 tests passed both
before make and within make (34.63 and 34.28 seconds). The positive
Deal lint corpus (26 files), the independent DEL012 negative control,
all three strict core Mypy scans, and the remaining mandatory
positive/negative controls passed except the Towers-specific Mypy
scan and its two Deal variants. Their single shared diagnostic is
"Cannot infer type of lambda" in the R91 typed close reason lambda
at line 259. The full make check exited 2 after 434.35 seconds,
maximum RSS 877440 KiB, zero swaps. R54 cannot yet become a green
baseline.

The remaining annotated diagnostics are five partially unknown
imports of Dask's decorated delayed factory, one partially unknown
generic Future argument to the checked result adapter, and three
deliberate negative-fixture diagnostics. Keep the latter fixture and
its detection rules entirely unchanged. R92 targets all six
non-fixture locations (6/9, 66.67% edit scope, not a measured
elimination count).

Inspect the pinned Dask 2026.8.0 public delayed implementation: it
uses a curry decorator, returns a callable DelayedLeaf for wrapped
functions, and exposes a package attribute also named delayed.
Import the canonical module explicitly so its identically named
package attribute cannot be mistaken for the module. Validate the
actual factory is callable, bind that exact object, and retain the
documented two-stage callable invocation. The returned task remains
opaque until its existing nominal Delayed checks; a noncallable
wrapper fails at the actual Python call. This is a checked external
interface, not a stub or an assertion about a computed result.
Retain the five module-local bindings so no scheduler dependency is
inserted into the scheduler-independent numerical library and no
source inventory changes. The test checks that the independent
test factory and production alias are the same real object.
Validate all seven lazy Towers metadata projections before the
summary graph can consume them; test rejection of a single invalid
label with real lazy cutoff dependencies and no graph execution.
The distributed Future nominal check remains active; widen the
checked receiver to object for the existing result-method adapter,
without asserting an asynchronous payload type.

R54 demonstrated that the optional-argument lambda cannot be
contextually typed by a required-argument Callable in Mypy. Give
the mismatch predicate five required, contextually typed arguments,
then use functools.partial with the same two keyword defaults.
The bound callable's inspected signature is exactly the original
reason signature, including keyword-only tolerances and defaults.
Deal forwards the actual caller's arguments and partial allows
their keyword overrides. Preserve the public close signature, its
math.isclose comparison, default tolerances, error reason,
exception type and all other contracts. Extend the existing Towers
reference test to exercise an actual default-tolerance failure and
the explicit tolerance failure through a schema-valid corrupted
historical-grid record; require the intended labeled ValueError,
not a validator binding failure.

For local validation, obtain and Git-blob-verify 32 Python source
files from Deal's 4.24.6 tag and Vaa's version-0.2.1 source commit
d934e073966cacc1810419bed0ed8e5dca83fac8 in a disposable dependency
directory. Run the actual Deal/Vaa runtime (Python 3.13, NumPy
2.2.4 and SciPy 1.15.3). The bound reason signature exactly matches
close's argument signature, and 150 successful/failing close
calls with default or explicit keyword tolerances agreed with
math.isclose and raised the correct exception on mismatches.
The real Towers calculations and verify_known_results passed; the
schema-valid corrupted grid was rejected at the intended custom
tolerance check. Using a NumPy-backed Dask surrogate with the
actual Deal contracts, both prior and revised builders produced
148 identical terminal identities and 281 identical delayed
factory call signatures across their six graph builders. The
malformed label control failed after exactly 11 select calls.
The actual contracted source audit and Python compilation passed:
27 files, 158 named functions, 2521 distinct contracts, minimum
15. All function signatures and decorator ASTs remain unchanged.
The pinned Dask/Distributed and Mypy/BasedPyright toolchains
remain unavailable locally; the surrogate is not a Dask test.
The R55 provisional target is <=4 annotated errors, ideally the
three deliberate fixture diagnostics alone, with all mandatory
gates passing. R49 remains the last green baseline until the full
validation succeeds. Analyzer rules, source inventory, negative
controls, random.org seed catalog, and publication artifacts remain
unchanged.

## R92 measured R55 green baseline; R93 verified quote normalization

R55 (clean source revision `7a97ab93b32533d1da46d4a053eeca810ca4da2e`,
computer10) is now the fully successful baseline. The annotated strict
BasedPyright inventory of 27 files reported three errors, no warnings,
and no information diagnostics (9.384 seconds). All three are the
unchanged deliberate contract-negative-control findings at line 69;
there are zero non-fixture annotated findings. The unmodified upstream
scan reported 2335 errors (9.245 seconds), so this is not a claim that
upstream BasedPyright is clean. The reduction from R54's nine to three
is 66.67%; from R49's 158 to three it is 98.10%. Both 134-test runs
passed (34.66 and 34.45 seconds). All mandatory positive and negative
controls, including the strict Mypy and Deal-integrated variants,
passed. The contract audit found 27 files, 158 named functions, and 2521
distinct contracts, with at least 15 per applicable function. The full
make check exited zero after 432.94 seconds, with maximum RSS 877288 KiB
and zero swaps.

Do not eliminate the remaining intentional negative controls to meet
an artificial percentage target. The next independent reduction
campaign targets advisory Flake8 diagnostics while preserving the
green mandatory baseline and the exact annotated negative controls.
The archived R55 Flake8 output has 8468 diagnostic records (not 8487
lines, which includes 19 statistics rows): 4858 Q000, 3529 E/W,
71 trailing-comma findings (C812/C815), and ten C901 complexity
findings. The single-quote convention comes from the pinned
flake8-quotes checker, not from new suppressions or configuration
changes.

R93 normalizes precisely the 4858 flagged inline quote pairs in 23
Python files (4805 ordinary strings and 53 f-strings), replacing
9716 delimiter characters. The unchanged negative fixtures and all
non-Python source files are byte-identical, except for this evidence
record. Local Python 3.13 verification established identical ASTs
(including type comments) for all 27 files, identical per-line
lengths, and successful Python compilation. Using the real pinned
flake8-quotes 3.4.0 checker, the original files reproduce all 4858
archived Q000 findings, while the revised files report zero quote
findings, with no other Q codes introduced. The real pycodestyle
2.14.0 checker independently reproduces exactly the archived 3529
E/W diagnostic records, including locations and messages, both
before and after the edit. The actual Deal/Vaa contract audit still
finds 27 files, 158 named functions, 2521 distinct contracts, and a
minimum of 15, with no audit violations.

The projected Flake8 count for R56 is 3610 (a 57.37% reduction from
8468); the 50% target is at most 4234. This projection assumes the
other 81 Flake8 findings are unchanged; it is not a measured
end-to-end Flake8 result. Full pinned validation on computer10 is
still required: the annotated count must remain exactly the three
deliberate fixture findings, all mandatory controls and all tests
must pass, and actual Flake8 counts must be obtained from the R56
archive. No analyzer rules, dependencies, runtime logic, report
content, seed values, or source inventory were changed. The seed
catalog SHA-256 remains
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R93 measured R56 green baseline; R94 verified layout and comma cleanup

R56 (clean source revision `d770688606ed2e0b465924d8498f04bbd7bd39c8`,
computer10) confirmed exactly 3610 Flake8 diagnostic records, down
4858 from R55's 8468 (57.37%). Q000 is zero. Every mandatory positive
and negative gate passed, with the exact three annotated BasedPyright
negative-fixture errors, no warnings or information diagnostics,
and zero non-fixture errors in the unchanged 27-file inventory
(9.268 seconds). The raw upstream scan still reported 2335 errors
(9.309 seconds). Both 134-test runs passed (34.86 and 34.15 seconds).
The full make check exited zero after 432.15 seconds, maximum RSS
870248 KiB, zero swaps. R56 supersedes R55 as the fully successful
baseline. Other advisory analyzers are independent and overlapping;
do not sum their records or describe them as correctness failures.

R94 targets readable wrapping and continuation indentation rather
than relaxing the 79-column check. In a disposable workspace, use
the actual Black 25.1.0 source implementation (39 Git-blob-verified
source and grammar files; 16 similarly verified dependency files)
with line length 79, Python 3.13 target, and string normalization
disabled. This is an offline formatting tool, not a new project
dependency or a change to the repository's lint configuration.
Retain the pinned existing checker conventions when they differ:
restore all 58 changed docstring literal texts byte-for-byte,
correct the slice-spacing conflict with E203, and insert 847 missing
trailing commas at the real flake8-commas checker locations.
The latter includes commas exposed by wrapping, not 847 additional
baseline findings. Each change preserves the entire Python 3.13 AST
including type comments; compare every file against its R56 original
and reject changes to the AST or the ordered comment-token texts.
Both control fixtures are byte-identical. All 27 files compile.

Locally run the real pinned checker components on all 27 files:
pycodestyle 2.14.0 with the existing Flake8 default ignores,
flake8-quotes 3.4.0, flake8-commas 4.0.0, mccabe 0.7.0 at the
existing complexity threshold of ten, and Pyflakes 3.4.0. Their
combined code histogram reproduces the complete R56 archived
3610 findings exactly. The revised candidate has 615 findings,
a reduction of 2995/3610 (82.96%), with no new diagnostic category or
increase in any category. E501 falls from 2724 to 526. Q000,
C812, C813 and C815 are zero, as are Pyflakes findings. The remaining
counts are E501 526, W293 62, C901 10, E402 9, E131 6, E302 2.
The W293 records were preserved where retaining exact docstring or
fixture text takes priority, and the six E131 and two E302 records
are in the unchanged positive lint probe. Do not claim a measured
full Flake8 executable run; these are measured component results
using the same inventory and settings.

The actual Deal/Vaa contract audit again establishes 27 files, 158
named functions, 2521 distinct contracts, minimum 15 per applicable
function, with no audit violations. The R57 full validation target
is at most 1805 Flake8 findings, preferably the locally reproduced
615, and exactly the three unchanged annotated negative-fixture
findings with all mandatory gates and all tests passing. Runtime
Dask and pinned Mypy/BasedPyright validation remain to be repeated
on computer10; AST equivalence is not a replacement for these
checks. No numerical formula, contract predicate, seed, report
artifact, analyzer rule, dependency pin, or inventory was changed.
The random.org catalog hash remains
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R94 R57 console validation; R95 explanatory-text reflow

The supplied R57 console identifies source revision
`3894809cc5e9b90932beeffc6b12b86b4c22291a` after the clean
fast-forward on computer10. Both 134-test runs passed (34.50 and
34.05 seconds), all mandatory positive and negative gates passed,
and make check exited zero after 434.04 seconds, maximum RSS
875800 KiB, zero swaps. The console reports R57 validation PASS.
However, the separately uploaded archive is a duplicate of R56,
identical SHA-256
`884ad43d1abb845713e99a25ea269513f1e2de2c7d3e068244a8534e6d752de7`.
Do not substitute its diagnostics for R57. The actual R57 Flake8
and annotated BasedPyright counts require the correct
`python-analysis-r57.tar.gz` archive. R56 remains the last fully
archived measured baseline; R57 has successful console evidence.

R95 reflows 160 overlength full-line comments and 91 docstrings in
20 maintained Python files, following PEP 8's prose-wrapping guidance
(https://peps.python.org/pep-0008/). Keep the wording, paragraph
boundaries and explanatory content; remove whitespace-only blank
lines' trailing whitespace within the modified docstrings. Do not
reflow comments inside executable string literals, analyzer
directives, or the two unchanged byte-identical control fixtures.
Unlike R94, this cycle intentionally changes docstring whitespace;
the CLI help descriptions sourced from module docstrings may wrap
differently, but their words remain the same.

For each of the 27 files, compare the old/new full Python 3.13 AST
including type comments after normalizing whitespace in real
module, class, and function docstrings only. Require identical
ASTs under this comparison, identical ordered comment words,
and successful compilation. Every non-docstring constant,
contract, executable expression, signature, and identifier is
unchanged. The actual Deal/Vaa contract audit remains at 27 files,
158 named functions, 2521 distinct contracts, minimum 15 per
applicable function, and no audit violations.

Re-run all five pinned Flake8 component implementations with the
same settings and 27-file inventory as R94. The original revision
reproduces 615 local findings; the revised candidate has 275:
E501 244, C901 10, E402 9, E131 6, W293 4, E302 2. Thus the
same-tool local reduction is 340/615 (55.28%), with zero new
diagnostic categories and no increase in any category. E501
decreases from 526 to 244, and W293 from 62 to four. The remaining
38 fixture line-length findings, four fixture blank-line findings,
six fixture indentation findings and two fixture blank-line-count
findings are intentionally not changed. Pyflakes remains clean,
all quote and trailing-comma findings remain zero, and no analyzer
rule or dependency pin is changed. The target for R58 is at most
307 Flake8 findings against the provisional local 615 baseline,
preferably 275, with all mandatory gates passing and the exact
three annotated negative-fixture findings alone. The actual
consecutive reduction must be recalculated using the correct
R57 and R58 archives. The pinned full toolchain must still run
on computer10; local verification is not a full integration run.

No numerical formulas, source inventory, publication artifacts
or seed values have been changed. The ordered random.org seed
catalog retains SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R95 measured R58 validation; R96 compact private predicates and strings

The subsequently supplied correct R57 archive (SHA-256
`f445d7f8854bb1604e6120ac4d137583c14d71664c873a075abd4c44c7173b27`)
confirms the earlier R57 console evidence from revision
`3894809cc5e9b90932beeffc6b12b86b4c22291a`: exactly 615 Flake8
findings, down 82.96% from R56, with precisely the three deliberate
negative-fixture annotated BasedPyright errors and no non-fixture
findings. Raw upstream BasedPyright still reports 2335 errors.
The R57 archived 615 findings comprise E501 526, W293 62, C901 10,
E402 9, E131 6, E302 2. This completes the previously missing
archival evidence.

R58, clean revision `0b2fcfb033ee72c2e64cb9198853f65ac983a748`
on computer10, confirms exactly 275 Flake8 findings, down 340/615
(55.28%), matching the R95 local checker results. All mandatory
positive and negative gate results are as expected; both 134-test
runs passed in 34.37 and 33.89 seconds. Full make check exited zero
in 433.27 seconds, maximum RSS 872684 KiB and zero swaps.
Annotated BasedPyright reports the three unchanged deliberate
fixture findings, zero warnings/information, 27 files (9.384 s);
the raw upstream report remains 2335 errors (9.16 s). R58 is now
the fully successful archived baseline. R58's Ruff findings
decreased from 2123 to 1959 and Pylint from 1788 to 1767, while
Prospector increased from 1722 to 1768. These overlapping advisory
analyzers must be tracked independently; the Flake8 reduction is
not a claim of a 50% reduction in every analyzer.

R96 replaces excessively long private, module-local test predicate
constant identifiers with shorter descriptive identifiers, retaining
their semantic name, pre/post/ensure role and numbered suffix.
Only 46 module-local annotated symbols in six test files are
renamed, via 146 NAME-token replacements. The exact one-to-one
mapping is checked for collisions with existing names, preservation
of each module-level annotated definition, and absence of dynamic
string references in the changed modules. No public function,
pytest test function name, predicate body, decorator, or contract
role is changed. Every reference is renamed consistently.

Independently wrap 55 overlength ordinary or raw string literals
using Python's compile-time adjacent-literal concatenation
(https://docs.python.org/3.13/reference/lexical_analysis.html#string-literal-concatenation).
Require exact equality of the original and concatenated constant
values, including generated test-source snippets, diagnostic
messages, CLI text, regexes and LaTeX report fragments. No report
meaning or publication artifact is changed. For all 27 Python files,
require exact complete Python 3.13 AST equivalence, including type
comments, after applying only the inverse private-name mapping to
the changed Name nodes. All comment token strings, docstrings and
fixtures remain unchanged. All files compile. The real Deal/Vaa
audit again passes, with 27 files, 158 named functions, 2521
distinct contracts and minimum 15 per applicable function.

The same pinned five local Flake8 component implementations
reproduce the archived R58 histogram of 275 and report 89 on R96:
E501 58, C901 10, E402 9, E131 6, W293 4, E302 2. That is
186/275 (67.64%) fewer findings, and 186/244 fewer E501 findings.
No new rule category or increase in any category, and no Pyflakes,
quote, or trailing-comma findings. Fifty of the 89 are in the two
unchanged control fixtures (38 E501, six E131, four W293 and two
E302); the maintained non-fixture count is 39, down from R58's
225 (82.67%). In a subsequent cycle, do not try to halve the
total below the fixture floor; track non-fixture findings and
other independent advisory analyzer categories instead.

R59's full validation target is at most 137 Flake8 findings,
preferably the locally measured 89, with all mandatory gates
passing and exactly the three deliberate annotated negative-fixture
findings. Pinned full integration verification on computer10 is
still required. No analyzer rule, dependency, fixture, source
inventory, numeric model, seed value or published artifact has
changed. The random.org seed catalog retains SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R96 measured R59 validation; R97 final maintained-code line wrapping

R59 (clean source revision `8a7d91c53481c8befcc5cf8fa1201317de951cc8`,
computer10) confirms exactly 89 Flake8 diagnostic records: E501 58,
C901 10, E402 9, E131 6, W293 4, E302 2. This is a measured
186/275 (67.64%) reduction from R58, and exactly matches the local
component prediction. Fifty records are in the byte-identical
control fixtures and 39 in maintained code. Both 134-test runs
passed (34.48 and 34.14 seconds). All mandatory positive and
negative gates passed. Full make check exited zero in 432.26
seconds, maximum RSS 872292 KiB and zero swaps. Annotated
BasedPyright again reports exactly the three deliberate fixture
errors (line 69), no warnings/information, 27 files (9.349 s);
raw upstream BasedPyright reports 2335 errors (9.333 s). R59 is
the fully successful archived baseline. Advisory Ruff decreased
from 1959 to 1910, Prospector from 1768 to 1741, Pylint from 1767
to 1753 (score 6.59/10). These are independent analyzer counts,
not a claim of a 50% reduction in every analyzer.

R97 wraps all 20 remaining non-fixture E501 lines across nine
maintained Python files, including f-string fragments (retain all
replacement fields, conversions, formatting and output), annotated
Callable types, lambda bodies, numerical field selection, and
multi-argument calls. Retain Python's implicit concatenation and
parenthesized line continuation. The entire Python 3.13 AST,
including type comments, is byte-for-byte identical in its
location-independent serialization for each of the 27 files.
All comments and docstrings are unchanged, all source files
compile, and both fixtures are byte-identical. The actual
Deal/Vaa audit reports 27 files, 158 named functions, 2521
distinct contracts, and a minimum of 15 per applicable function,
with zero audit violations.

Run the same pinned five local Flake8 component implementations
on the complete 27-file inventory, reproducing the R59 archived
histogram exactly before edits. The revised count is 69, comprising
50 fixture findings and 19 maintained-code findings (C901 10,
E402 9). E501 is now zero outside the fixtures; the 38 remaining
E501 records are fixture-only. The maintained-code reduction is
20/39 (51.28%); the all-inventory reduction is 20/89 (22.47%).
Do not use a fixture-inclusive 50% target below the immutable
50-finding floor. No new categories or increases, and Pyflakes,
quote and trailing-comma component checks remain clean.

The R60 target is at most 19 non-fixture Flake8 findings (69 total)
with all mandatory gates and 134 tests passing and exactly the
three annotated negative-fixture findings. The remaining
maintained Flake8 findings involve intentional import ordering
around standalone execution bootstraps and real complexity.
Future changes should improve these interfaces or choose another
advisory metric without suppressing warnings or weakening the
contract checks. The complete pinned integration validation
remains to be run on computer10. No changed analyzer rules,
dependency pins, source inventory, model formulas, seed values
or published artifacts. The random.org catalog hash remains
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R97 measured R60 validation; R98 import bootstrap and admission-domain stages

R60 (clean revision `4688aee92a9a6deb286e292e65349eefc87c5248`,
computer10; evidence archive SHA-256
`989dcc7a19257b83183630cf532bb48f35c37b97c20d5e25089d4c57c981f3e3`)
confirms the local prediction of 69 Flake8 diagnostic records
(38 E501, 10 C901, nine E402, six E131, four W293 and two E302).
Fifty remain in the two unchanged negative-control fixtures; 19
are in maintained code, down from 39 in R59 (51.28%).
Both 134-test runs passed (34.21 and 34.07 seconds). All mandatory
gates passed; make check exited zero in 433.44 seconds, maximum
RSS 871680 KiB and zero swaps. Annotated BasedPyright again
reports precisely three deliberate fixture findings (line 69),
zero warnings/information, 27 files (9.147 s); raw upstream
BasedPyright remains 2335 errors (9.206 s). Independent advisory
Ruff decreased from 1910 to 1904, Prospector from 1741 to 1731
and Pylint from 1753 to 1748 (score 6.60/10). These are not
50% reductions in each analyzer. R60 is the fully validated baseline.

R98 separates necessary conditional standalone import bootstraps
from ordinary global data-path initialization in the Hoeflin and
Towers verifiers, simulation entry point and static-lint entry
point. The absolute checkout paths, canonical imported modules
and direct-path invocation support are retained. The three
previously conditional bootstraps retain their membership tests;
the reporting simulation inserts the checkout at the front unless
it is already first, avoiding a redundant first entry. No import
is replaced by a dynamic import or suppressed diagnostic.

Consolidate the Towers admissions validator into finite-domain
and event-consistency stages. Preserve the original left-to-right
short-circuit order, numerical endpoints, tolerances and all
independent Deal conditions. This removes repeated identical
failure branches; the mathematical predicates themselves are
not removed. McCabe's branch metric does not count individual
Boolean operands, so a lower score does not establish fewer
mathematical conditions. Extend the existing numerical regression
test with seven individual nonfinite/range violations, including
the phi domain.

The actual pinned five local Flake8 component implementations
reproduce all 69 R60 findings and report 59 after these changes
(50 unchanged fixture findings, nine maintained C901 findings).
All nine E402 findings and one C901 finding are gone, no new
categories or increases. This is 10/19 (52.63%) fewer maintained
findings and 10/69 (14.49%) fewer all-inventory findings.
All 27 Python files parse and compile; all named function
signatures and Deal decorator expressions are retained. The real
Deal/Vaa audit passes: 27 files, 158 named functions, 2521 distinct
contracts, minimum 15 per applicable function, no violations.

Independent local Python 3.13 checks with real Deal 4.24.6,
NumPy 2.2.4 and SciPy 1.15.3 load both numerical verifiers and
the lint entry point by absolute path from outside the checkout.
R97 and R98 yield identical nine Hoeflin threshold rows and four
Towers admission rows, and identical results across 622
admissions-validator inputs (538 rejected). This differential
check is additional evidence, not a substitute for the full
pinned environment; Dask is not installed in the local scratch
interpreter. The R61 target is no maintained E402 and at most
nine maintained C901 findings (59 total), with all mandatory
checks and 134 tests passing and exactly three intentional
annotated negative-fixture findings. Full pinned validation
on computer10 is still required, including all advisory analyzers.

Neither analyzer rules, dependency pins, source inventory, the
negative-control fixture bytes, model formulas, seed values
nor publication artifacts changed. The random.org catalog
retains SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

## R98 measured R61 validation; R99 independent five-metric reduction policy

R61 (clean revision `764687531a338cb78389377e521b5bd128dd4b29`,
computer10; evidence archive SHA-256
`0913d4a52ba45f18b697f9bb5671079e60f2025051ff237f2ebc8ee35276b5ab`)
passed all mandatory gates and both 134-test runs (34.08 and
34.15 seconds). Full make check exited zero in 434.14 seconds,
maximum RSS 872976 KiB, zero swaps. Annotated BasedPyright
reports exactly three deliberate fixture errors, zero warnings
or information, 27 files (9.271 s); raw upstream BasedPyright
remains 2335 (9.217 s). Flake8 reports 59 total records,
50 fixture style records and nine maintained C901 records.
R60 to R61 maintained Flake8 falls 19 to 9 (52.63%);
total falls 69 to 59 (14.49%). Ruff is 1894, Prospector 1721,
Pylint 1748 (6.60/10). These independent categories did not
all meet the 50% reduction target.

The requester now explicitly requires each of five independent
metrics to halve per cycle. For R61's baseline the R62 targets
are maintained Flake8 <=4, total Flake8 <=29, Ruff <=947,
Prospector <=860 and Pylint <=874. Preserve the fixed input
inventory, enabled rules and required negative-control behavior.
The requester authorized incidental style formatting in the
two fixtures, provided their complete location-independent
Python AST and deliberate failures remain unchanged. This is
a change from the earlier byte-identical fixture policy for
formatting only, not permission to repair deliberate failures.

R99 extracts three per-case reference-array graph stages from
the Hoeflin, Towers and Sequential builders. Immutable typed
case records carry the existing stream identifiers, model
coefficients and lazy arrays/references. The original per-case
executable AST statement sequence is unchanged, except returning
the former appended Delayed task(s) to the caller. Existing
generators, draw order, seeds, sizes, case order, Dask operations,
error messages and terminal task functions are retained.
Each new boundary has distinct Deal input-model and lazy graph
contracts. Checks use shape/chunk metadata, not sample
materialization. Extract the report display diagnostics into
a pure typed stage, preserving its operation order and field
defaults. Consolidate two duplicated rejection branches in
moment_estimates using short-circuit assignment expressions:
types are checked before the same single conversion and exact
bounds checks, with no condition removed.

Normalize 1285 private immutable predicate constant identifiers
across 22 maintained Python files to uppercase using exact NAME
tokens. Check collisions, dynamic string references and local
bindings; require exact complete AST equivalence after
applying the inverse one-to-one identifier mapping. Against
R61's machine-readable/logged messages, the rename corresponds
to 1054 Prospector invalid-name findings and 1238 Pylint
invalid-name findings. The projected residual counts before
other diagnostic effects are 667 and 510, respectively; these
are projections, not actual pinned analyzer measurements.

Format both negative fixtures with exact location-independent
Python AST equivalence (including all docstring literal values
and predicate expressions). A real Deal runtime check still
raises the expected PostContractError for negative_probability.
The real pinned five Flake8 component implementations report
four C901 findings and no other findings across all 27 files:
maintained 9 to 4 (55.56%), total 59 to 4 (93.22%). All files
parse and compile; actual Deal/Vaa structural audit passes,
162 named functions, 2591 distinct contracts, minimum 15.
No analyzer configuration, dependency pin, source inventory
or scientific artifact is changed.

With actual Deal 4.24.6, NumPy 2.2.4 and SciPy 1.15.3,
129 moment-estimator inputs produce identical normal results or
exceptions compared with R98. Use the three original retained
summary records retrieved from the exact R98 revision to
regenerate each report's assets in temporary directories;
the R98 and R99 writers produce byte-identical results for
10 Hoeflin, 14 Towers and 17 Sequential files, including
macros and discussion text. Dask is not installed in the
scratch interpreter; the full pinned Dask integration,
negative static-lint controls and strict type/analyzer gates
still require computer10 validation. The seed catalog retains
SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

Ruff's dominant remaining class is E731 (1292 R61 records,
1241 outside the fixtures). Correct uppercase naming does not
resolve that rule. The new meaningful case/diagnostic contract
predicates may initially add E731 records; R99 does not claim
a 50% Ruff reduction or satisfaction of all five targets.
A principled next stage is grouping typed callable validators
into immutable named policy records or using genuinely reusable
standard-library predicates where applicable. Before large-scale
migration, prove exact runtime callable and contract-expression
equivalence and extend the actual Deal linter and duplicate
audit to inspect the grouped validators with both positive and
negative controls. Do not replace lambdas by hundreds of
under-contracted named functions, introduce artificial wrappers,
or suppress E731/S101 to satisfy the numeric target.
Full R62 measurements determine which independent targets have
actually been met.

## R100: R62 mandatory-lint recovery, before full analyzer measurement

R62 (source revision `492123d12bb6072e0621d3ca8037965e021ad986`,
computer10; evidence archive SHA-256
`e56a8e55e32c89e2638d66fb221f2dd7d58f088ee7b648ea1c9e4d10a2fd239c`)
stopped at the mandatory Deal lint gate. Its only unexpected
diagnostic was DEL012 at reporting/simulate.py:1580, on
`return rows`. The checker inferred the empty initializer of a
list populated in a loop even though the case must return a
population and a conditional task. The intended negative
fixture still produced DEL012 for its deliberately invalid
return of -1, with no isolated failures. No complete analyzer
or runtime-test measurements were produced by R62; R61 remains
the fully validated baseline for all five independent targets.

R100 constructs the fixed pair directly in the original order,
using a single-mode lazy task builder with sixteen distinct
Deal contracts. The new typed boundary preserves the metadata,
seed offset, finite/limiting suffix, mean and sample variance
operations, Delayed result check, error messages and original
graph dependencies. The previous paired case boundary retains
every existing contract, including the cardinality of two and
distinct task keys. No source-level lint rule, suppression,
checker implementation, selection or fixture has changed.
Extend the existing small sequential reference-graph smoke
test to verify the entire ordered case/mode/replicate/seed
sequence, including all three limiting cases.

The actual pinned Deal 4.24.6 linter and astroid 3.3.11 source
implementations (23 and 96 Python files, respectively, verified
against their Git blob hashes) locally give zero diagnostics
for the repaired simulation module and one intended DEL012 for
the negative fixture. This is a targeted checker run, not
a full pinned-environment result; Dask, pytest and some upstream
linter stub data are unavailable in the scratch interpreter.
The unmodified R99 simulation check and changed test-module
check could not be completed there because of missing Dask
and pytest, respectively. The pinned runtime Deal/Vaa audit
counts 27 Python files, 163 named functions and 2607 distinct
contracts, with a minimum of 15 and no violations. All 27
Python sources compile. The five pinned Flake8 component
implementations still give four C901 findings across the fixed
inventory (four maintained, zero fixtures), not a full Flake8
CLI run. The seed catalog remains byte-identical with SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

R100 is a recovery revision, not completion of the five-metric
goal. Run full validation as R63 on computer10 and compare
all five independent categories with R61, not the incomplete
R62 attempt. The R61 targets remain 4 maintained Flake8, 29
total Flake8, 947 Ruff, 860 Prospector, and 874 Pylint.
Ruff E731 remediation is still outstanding; all three advisory
analyzer counts must be measured, not inferred. Do not weaken
the runtime or independent Deal lint checks to obtain those
reductions.

## R100 measured R63 validation; R101 grouped typed validator policies

R63 (clean revision `25b0d459c611d2c69716e8ae88d04c84ba2c39fc`,
computer10; evidence archive SHA-256
`ba07d1defe45a2cba1aed9f0c4cf3ac9fb7e1b2e92815ff36c28a4a7a47cc0ae`)
passed the mandatory Deal lint gate and both 134-test runs
(34.53 and 34.23 seconds). Full make check failed in three
mandatory Mypy core scans, each on the same NamedTuple field
overriding tuple.index at reporting/simulate.py:1001.
The annotated BasedPyright evidence records ten errors in
27 files (9.328 seconds), seven in the maintained simulation
and three intended negative-control diagnostics; raw upstream
BasedPyright reports 2418 (9.493 seconds). Full make check
exited 2 after 436.08 seconds, maximum RSS 875576 KiB,
zero swaps. Accordingly R61 remains the fully validated
baseline rather than R63 becoming an accepted reduction cycle.

The R63 archived analyzer records measure four independent
targets meeting the 50% reduction against R61: maintained
Flake8 9 to 4 (55.56%), total Flake8 59 to 4 (93.22%),
Prospector 1721 to 655 (61.94%), and Pylint 1748 to 500
(71.40%), Pylint score 9.05/10 rather than 6.60/10.
Ruff rises 1894 to 1938 (2.32% increase); its 1368 E731
lambda assignments and 498 S101 assertions account for most
records. These are separate overlapping analyzer metrics.

R101 repairs the reported simulation typing boundaries:
rename the Towers input index to case_index (no inherited
tuple method is overwritten), give its delayed case table an
unambiguous field name, inspect its typed positional slot at
the precondition boundary to avoid callable-descriptor
inference, and widen dynamic Dask keys to object before
Boolean inspection. The fixed tuple's layout, model indices,
task metadata, key validation and numerical operations are
unchanged. The single-mode and paired graph contracts remain.

Group 1160 independently typed named lambda constants in 111
frozen, slotted standard-library dataclass policy records,
across 17 maintained modules. Each field has the original
Callable annotation and stores the original lambda expression
with its actual argument names and defaults. The original
private predicate names map one-to-one to named fields; every
decorator still checks its individual proposition, in the
same order. Check exact location-independent whole-module AST
equivalence by reconstructing each original annotated
assignment from the migrated field annotation, keyword lambda
and inverse reference mapping. The only non-migration AST
changes are the separately documented simulation type fixes
and verifier/control changes. Original comment text is
retained, with long comments rewrapped; no fixture, scientific
formula, RNG stream, analyzer selection or pin is altered.

The original structural audit now extracts the exact original
lambda nodes from the canonical Final policy constructor.
The pinned native Deal linter receives the original astroid
lambda from the defining lexical scope, using the same
upstream resolver for every non-policy expression. Reject
unresolved or ambiguous policy bindings and absent members.
This is source-resolution support, not a diagnostic filter:
the unchanged native DEL011 and DEL012 rules and existing
location repair evaluate the expressions as before. The
policy AST parser and source resolver add 33 distinct Deal
contracts; the astroid interface uses checked dynamic nominal
classes and narrow protocols rather than assuming an untyped
dependency implements a typed interface. The maintained
controls now include grouped positive/negative postchecks,
positional and keyword prechecks, cross-module negative
prechecks, unmatched-field failure, and duplicate grouped
predicates counting as one obligation.

Locally use the pinned Deal 4.24.6 and astroid 3.3.11
implementations and their actual CLI for disposable controls.
The native positive grouped pre/post probes exit zero; the
invalid positional and keyword prechecks and cross-module
precheck report DEL011, and the invalid grouped postcheck
reports DEL012. An unresolved field produces a failing
invocation, and two equivalent fields plus one inline
predicate count as one distinct and two duplicates. Resolve
1625 grouped decorator references and compare each restored
native lambda AST to its source node: zero mismatches.
Targeted native Deal scans of numeric, moments, statistics
and simulate yield zero findings; the original negative
fixture still yields its intended DEL012 for -1. The scratch
environment lacks the complete pinned Dask/pytest/type-checker
and linter-stub environment, so this is not a complete
computer10 result. The structural audit gives 27 files,
165 named functions, 2640 distinct contracts and a minimum
of 15, with zero violations; all sources compile. The
actual pinned five Flake8 component implementations still
give exactly four maintained C901 findings, none in fixtures.

With actual Deal/NumPy/SciPy, 264 input cases (including 192
moment-estimator combinations) produce byte-identical
serialized outcomes or exception categories in R100 and
R101. Regenerating the three retained summary records gives
byte-identical hashes for all 41 produced report files
(10 Hoeflin, 14 Towers, 17 Sequential). The two fixtures
remain byte-identical to R100, and the ordered random.org
seed catalog retains SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.

The actual R63 Ruff E731 count exactly matches the 1368
source AST lambda assignments. R101 has 237 such assignments,
a net reduction of 1131 (82.68%), after adding both fully
contracted verifier helpers. The twelve added test assertions
bring the source assertion count from 498 to 510. Holding
other codes constant would put Ruff at 819, below the R61
target of 947. This is a structural projection, not a
measured pinned Ruff run, and the new policy declarations
and verifier code may change other analyzer findings.
R64 must measure all five categories with the unchanged
inventories and rules, rerun strict typing and all real
runtime/static negative controls, and pass all mandatory
gates. The R61 five-metric acceptance bounds remain
4, 29, 947, 860, and 874, respectively.

## R101 measured R64 validation; R102 exact type boundary and second remediation batch

The clean R101 commit
`f1d09a217eaf6bb8eb68779dbadeca3b6535b682`
was validated on computer10. The R64 archive SHA-256 is
`8da0bf03070bf5c834d7cc3a4367aa2dca50067d20745f0e2b354b2c5ea53901`.
The complete make check exited 0 in 457.41 seconds with 901412 KiB peak
resident memory, no swaps, and two independent 134-test runs (42.03 and
41.47 seconds). All mandatory gates, including Mypy, Deal lint, runtime
controls, and the original source-inventory checks, passed.

| Analyzer metric | R61 baseline | R64 actual | Reduction | Next target |
| --- | ---: | ---: | ---: | ---: |
| Maintained-code Flake8 | 9 | 4 | 55.56% | 2 |
| Complete-inventory Flake8 | 59 | 4 | 93.22% | 2 |
| Ruff | 1894 | 892 | 52.90% | 446 |
| Prospector | 1721 | 834 | 51.54% | 417 |
| Pylint | 1748 | 570 | 67.39% | 285 |

All five independent metrics met the R61-to-R64 reduction objective.
R64 annotated BasedPyright nevertheless reported 15 errors (12 unintended
diagnostics plus three deliberate control findings); the independent raw
upstream run reported 2452. This is not a claim of clean strict typing.
The twelve unexpected diagnostics arise from an overly broad class registry
annotation in the Deal AST compatibility adapter. R102 checks and retains
the exact seven required classes, then narrows the validated registry to
`Mapping[str, type[object]]`. No diagnostic suppression or altered runtime
class identity comparison is used.

R102 addresses four independent root causes:

* Extract the per-replicate count partition, centered moments, and per-case
  pooling operations; extract the single-cell Towers reference verifier.
  Retain existing numerical validation order, exact integer arithmetic,
  tolerance, labels, sorted case ordering, and all original public
  contracts. Each new helper has at least fifteen distinct contracts.
* Consolidate 126 existing verification-tool callbacks into 20 small
  frozen, slotted, explicitly typed policy records. Their original
  predicate ASTs, parameter names, decorator uses and ordering were checked
  by an exact inverse AST transformation. Runtime and native Deal controls
  remain mandatory.
* With the requester's explicit approval, migrate 311 ordinary test
  comparisons and truth checks to standard-library unittest.TestCase
  methods. Check an exact inverse AST of every migrated test condition.
  Retain the other 199 assertions, including explicit type narrowing,
  message-bearing and complex cases. Unlike assert statements, these
  unittest checks run under Python -O; failure presentation can differ.
  Both deliberate negative-control fixture files are byte-identical.
* Apply the 70 actual R64 safe UP034 edits with exact AST equivalence.
  Improve 52 wrapped docstring summaries without removing explanatory
  content, and rename 17 private class/constant identifiers to their
  conventional case with exact inverse lexical/AST comparison.

Local verification with the pinned-compatible actual Flake8 components
(Pyflakes, pycodestyle, McCabe, flake8-commas, flake8-quotes) reports two
C901 findings, one in the IQ-gap command entry point and one in the
campaign main function, and zero other findings across all 27 sources.
The structural contract audit found 169 named functions and 2707 distinct
contracts, no insufficient or duplicate contracts or undocumented functions.
The actual Deal linter accepted the changed verification tools, pooling
module, and Towers verifier and safe-division probe; the original deliberate
failure retained exactly DEL012. In the local numerical differential,
all 104 pooling cases (including retained full summaries for all three
projects and invalid rows) and all 13 CSV verification cases produced
identical serialized results or exception outcomes in R101 and R102.
The 100-entry random.org catalog is byte-identical with SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`;
the default of eight replicates and maximum of 100 are unchanged.

The AST assertion count falls from 510 to 199 and lambda assignments from
237 to 111. Together with the 70 confirmed parenthesis edits, these
address 507 R64 Ruff findings before new diagnostics; holding other rules
constant projects 385 findings, below the target 446. This is not a pinned
Ruff measurement. The remaining exact type checks and contradictory
Prospector docstring findings are not exemptions; preserve exact scientific
domains and informative documentation instead of satisfying a diagnostic
by weakening or deleting a check. Prospector and Pylint reductions of 50%
are not established for R102. All five targets and strict typing require
measurement on computer10 in R65 before acceptance of a new baseline.
No analyzer inventory, rules, dependency pins, or deliberate controls were
removed or suppressed.

## R102 measured R65 validation; R103 exact numerical predicates and campaign stages

The clean R102 commit
`3dfbd13b17d5a0f672d9eca2f4feefbb430d068e`
completed computer10's full make check in 462.09 seconds, peak RSS
905452 KiB, zero swaps, exit 0. Both runtime suites passed all 134 tests
(42.08 and 41.72 seconds), and all mandatory native Deal, Mypy and
positive/negative control gates passed. R65 archive SHA-256:
`9f5acf6b37e0a7c1668fd7a7b0064d5090db3aefe5e7dad3471f16180435d4cb`.

| Metric | R64 actual | R65 actual | Reduction | R64 target | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Maintained Flake8 | 4 | 2 | 50.00% | 2 | met |
| Complete Flake8 | 4 | 2 | 50.00% | 2 | met |
| Ruff | 892 | 399 | 55.27% | 446 | met |
| Prospector | 834 | 705 | 15.47% | 417 | missed |
| Pylint | 570 | 554 | 2.81% | 285 | missed |

This is a successful mandatory validation, but not a successful full
five-metric reduction cycle. Pylint score 9.04/10 is not an error count.
Annotated BasedPyright now reports only the three original deliberate
negative-control diagnostics, zero unintended errors (15 to 3 total).
Raw upstream diagnostic count increased from 2452 to 2499 and is
retained separately; no change in rules or inventory is authorized.

R103 targets the measured R65 root causes: 150 full Pylint C0123
findings (130 in Prospector), 62 Pylint invalid names (51 private
fixture identifiers), ungrouped/wrong-order imports, test assertions,
and the complex campaign entry point.

* Introduce the shared exact_python_int TypeGuard with 15 distinct
  contracts covering exact class, sign domains, excluded scalar and
  container classes, exceptions and effects. Centralize 96 original
  exact-class comparisons in numerical predicates and the two pure
  domains for seed and rational-score validation. Preserve the
  location-independent inverse AST of those expressions. Keep
  time-sensitive Dask worker body guards and independent test oracles
  unchanged, avoiding new worker-side socket monkeypatches. Test 25
  representative values with contracts on and off, including int
  subclasses, IntEnum, NumPy signed/unsigned integers, bool, a spoofed
  __class__ property, and huge exact integers.
* With the requester's explicit approval, rename only 51 private
  predicate identifiers in the two deliberate-control fixtures to
  conventional uppercase. An exact inverse lexical/AST transformation
  verifies every original predicate, decorator, argument and failure
  remains intact. Actual Deal linter continues to report precisely
  DEL012 in the negative fixture and accepts the positive division probe.
* Extract the campaign parser, lazy graph construction, and scheduler
  execution into three documented 15-contract stages. Check exact
  inverse AST reconstruction of the original main function and original
  statement ordering before safe import formatting. Keep the original
  dynamic checks, diagnostic error handling, graph construction, scheduler
  lifetime, and final record semantics. Avoid socket effect patchers
  around the scheduler. The dictionary-class result check remains an
  ensure, since native Deal infers the initially None local rather than
  its scheduler assignments. The actual native lint accepts the stages.
* Apply 27 actual safe R65 I001 edits (excluding fixture import reordering)
  and all 15 UP034 edits with AST equivalence for executable statements
  and the complete inventory of imports. Preserve import bootstrap
  boundaries. Give seven pytest fixture factories explicit registered
  names, preserving the injected argument names, parameters, scope,
  test conditions, and original Deal declarations. Remove one redundant
  local import of the already imported nominal Delayed class.
* Migrate another 106 ordinary test conditions to standard-library
  unittest assertions with exact AST verification of conditions and
  messages. Keep 93 assertions for explicit type narrowing or other
  sensitive cases. Explicit test messages that are transferred contain
  only literals or already-bound locals, not effectful expressions.
  Failure formatting may differ; no check is deleted.

Local checks using the actual pinned-compatible Python 3.13 Deal
and Flake8 components found 173 documented named functions, 2767
distinct contracts, no below-floor or duplicate contracts, and one
remaining C901 finding (standalone IQ-gap entry point, complexity 25).
There are no other Flake8 component findings. All 225 numerical
differential observations matched R102 (full and malformed pooling,
seed boundaries, exact equicorrelation cases, and catalog). All 16
parser cases matched R102's extracted original parsing code with real
argparse and Deal, including argument errors, help and missing optional
diagnostic support. Local native Deal lint accepted 24 positive source files and
retained the deliberate DEL012 finding. Two positive test-file scans
(test_dask_simulations.py and test_static_lint_contracts.py) could not
complete locally because pytest is unavailable; the same scans produce
identical missing-pytest tracebacks at R102 in this environment. These
are not counted as clean local executions. This does not substitute for
Dask execution or the pinned full make check. The 100-element random.org catalog remains
byte-identical with SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.
Eight default replicates and the maximum of 100 remain unchanged.

For historical R65 diagnostics, 106 S101 assertions, 27 I001 import
blocks, 15 UP034 and one named-function C901 are addressed before
accounting for new diagnostics. A constant-other-rules estimate is
250 Ruff findings, not a measured Ruff result. No 50% Prospector
or Pylint result is asserted.

Prospector 1.17.3's high strictness pydocstyle profile invokes the
checker on all source files with an ignore list not excluding D203,
D211, D212 or D213. The pairs D203/D211 and D212/D213 demand
mutually exclusive docstring layouts. R65 retains 205 class-spacing
findings and 179 multiline-summary findings: at least 384 findings
from those pairs for that documented source structure. The 352
half-of-R65 target cannot be attained solely by fixing the other
findings without changing the documented structure or rules. Do not
remove substantive docstrings or hide rules to claim a reduction.
These are actual baseline findings, not exceptions. If a future
request explicitly authorizes a separate coherent diagnostic profile,
retain the unchanged raw counts alongside it and do not compare the
normalized count as though it were the original metric.

R66 must measure all five metrics and confirm zero unintended strict
type findings and unchanged negative controls. Relative to R65,
the 50% maximum counts are 1, 1, 199, 352, and 277. The previous
unmet R64-to-next-cycle bounds for Prospector and Pylint were 417
and 285; neither was met at R65. All reductions remain independent.


### R66 measured failure and R104 structural audit correction

The requester-validated R66 archive (SHA-256
`aeb7cdf110e099dcabf269ef51ccdc5fcf5f30fa882795c68134376f6e4caab2`)
records clean source commit
`4e3491d371af0046135bf2d660cea145d8b776c1` (R103).
Actual Deal lint accepted all 26 positive files of the 27-file
inventory, and the unchanged negative fixture reported precisely DEL012
at row 137. All 134 targeted regression tests passed in 42.35 seconds,
including Dask, numerical, and contract-coverage tests. ShellCheck for
all tracked scripts passed. The subsequent mandatory make check stopped
at the library ownership check with "Missing shared numeric consumer:
hoeflin-ferguson" and exit status 2 (elapsed 2.90 seconds, peak RSS
570812 KiB, zero swaps). No static-analyzer count was produced. R66 is
not a successful reduction cycle and R65 remains the last fully
measured baseline.

The cause is a literal grep of the first imported name: R103 imports
the actual canonical finite_real predicate in the same statement as
exact_python_int, which is alphabetically first. R104 replaces only
this formatting-dependent check in check_library_layout.sh with an
AST-based check for an absolute ImportFrom of finite_real from
library.python.numeric. The configured Makefile Python interpreter is
used, and all source files supplied to the checker must parse. The
existing mandatory library-file, duplicate helper, Rocq directory,
centered-moment ownership, and retired-source exclusion checks are
retained. No Python source, analyzer profile, analyzer inventory,
contract, control, or seed changes are included in R104.

Local testing of the actual embedded Python payload using Python 3.13
accepted both real report verifiers plus simple, grouped, multiline,
and aliased imports. It rejected incorrect names, modules, relative
imports, comments, string literals, local duplicate implementations
without canonical imports, missing imports, malformed syntax, wildcard
imports, and module-only imports. Fourteen single-file and three
multiple-file cases passed the expected outcomes; multi-file parsing
also rejects a malformed second file despite a valid first import.
Bash syntax checking passed. ShellCheck is unavailable in this local
environment, so the modified shell script was not executed here.
Run ShellCheck on computer10 before executing it. The full R67 run
must confirm every mandatory gate and provide the actual five counts.

Unchanged R65-to-R67 maximum counts are 1 (maintained Flake8),
1 (complete Flake8), 199 (Ruff), 352 (Prospector), and 277 (Pylint).
The previous Prospector and Pylint shortfalls and contradictory
docstring-rule floor are still unresolved. No new reductions are
asserted on the basis of R66.


### R67 measured diagnostics (failed validation) and R105 corrective batch

R67 archive SHA-256
`c1c84a8bbbdb670f8b75f001a85163ff5e5b70c4d050cf45c60474b8449ecc43`,
clean R104 commit `f0e706f5d8a8fc8c68bd41ae1d748dfc9faaabdb`.
Library ownership and report structure checks succeeded; both 134-test
runs passed (42.00 s and 41.98 s), all 26 positive Deal lint files
passed, and the unchanged deliberate DEL012 control failed exactly as
required. The coverage gate recorded 173 documented functions and 2767
distinct contracts, no duplicates or below-floor functions. Full make
check ran 464.38 seconds, maximum RSS 927996 KiB, zero swaps, exit 2.
The plain, contract-aware and corrected-Deal core Mypy gates all report
the same missing annotation for invalid_value in test_dask_block_scale.
Other mandatory static gates succeeded. BasedPyright annotated 7 errors
(3 deliberate, 4 unintended); upstream raw 2561 (R65 2499). The
mandatory validation is incomplete; R65 remains the last fully
validated baseline.

| Metric | R65 actual | R67 actual | Reduction | R65 target | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Maintained Flake8 | 2 | 1 | 50.00% | 1 | met |
| Complete Flake8 | 2 | 1 | 50.00% | 1 | met |
| Ruff | 399 | 262 | 34.34% | 199 | missed |
| Prospector (raw) | 705 | 620 | 12.06% | 352 | missed |
| Pylint | 554 | 359 | 35.20% | 277 | missed |

These are actual partial-run analyzer results, not a successful five-metric
cycle. Pylint 9.39/10 (R65 9.04/10) is not a count and does not establish
a reduction target.

R105 fixes the newly introduced type diagnostics without weakening checks:
widen the already checked dictionary result to object at its opaque
return boundary, explicitly type the heterogeneous invalid seed inputs
and their empty containers, and retain the nominal Delayed checks using
a read-only Sequence[object] view rather than assuming the inferred
graph type. No data is modified by the widening. The first-graph
nominal oracle also uses the same view after the assertion migration.

With explicit requester approval, migrate 51 type-sensitive assertions
to explicit conditional AssertionError guards and 15 ordinary assertions
to equivalent standard-library unittest checks. Exact inverse AST
comparison of every original test predicate and message succeeded before
subsequent verified formatting and type fixes. Normal failure display
may differ, but the migrated guards continue to run under Python -O.
Retain 27 assertions because converting them to branching guards would
exceed the unchanged McCabe complexity limit of 10. Apply five actual
R67 I001 edits (the negative fixture edit is whitespace-only and has
exact AST identity), seven UP034 edits, and four equivalent nested-with
consolidations; one additional UP034 was resolved in the graph typing
fix. The positive-control fixture is byte-identical, including its
independent oracle. The deliberate negative still reports DEL012 on
return -1 (row 136 due solely to whitespace). Use an ordered explicit
dict literal for the sequential IQ fields, an equivalent float f-string
for the Towers console message, and an explicit chained error for
unexpected non-text subprocess capture. No contract is removed.
Local direct use of the actual Flake8 components reports only the
existing IQ-gap C901 complexity 25; all 27 files parse and the actual
coverage auditor still accounts for 173 functions and 2767 contracts.
Actual local native Deal lint accepted modified positive files except
the same two pytest-dependent test files that cannot be scanned without
pytest in this environment. Native Mypy, BasedPyright, Dask runtime and
the full analyzer counts remain to be verified on computer10.

The requester has also explicitly authorized a separate coherent
Prospector profile while retaining the original raw scan and count.
R67 contains 213 class-spacing diagnostics (D203/D211) and 183
multiline-summary diagnostics (D213), a 396-finding floor for the
existing documented structure. Choose D211 (no blank line before the
class docstring) and D212 (summary on the first line), removing only
the opposing D203 and D213 in the supplemental native run. No changes
to the original command or source inventory are made. Run the
supplemental profile over the same exact files and preserve its own
JSON, stderr and exit status. The checker requires identical tool,
library and strictness settings plus exact diagnostic multiset
equivalence after deleting only those pydocstyle codes from the raw
same-commit report. Eight synthetic equivalence controls using the
real R67 JSON passed, including order changes, missing or extra
diagnostics, altered message with unchanged count, incomplete count,
wrong tool inventory and missing profile identity. Bash syntax
checking passed, but ShellCheck and Prospector are unavailable locally,
so the modified shell script has not been executed here.

For orientation only, filtering the archived R65 raw report by these
two codes leaves 438 messages; the same operation on R67 leaves 341
(22.15% retrospective reduction). These are not native coherent scans
or additional raw reductions. The first fully verified native coherent
run will establish its own baseline. Raw Prospector remains one of
the five independent metrics, with the unchanged R65 target of 352.

R68 must complete every gate and report the five raw metrics against
R65: maximum 1, 1, 199, 352, 277. The prospective Ruff count after
the 66 assertion conversions and reviewed style edits is not a
measured number: any newly introduced diagnostics must be included.
The raw Prospector floor and Pylint structural findings remain
unresolved; no full 50% reduction is claimed. The seed catalog remains
byte-identical, with eight default replicates and a maximum of 100.

### R68 measured validation and R106 immutable predicate records

R68 archive SHA-256
`96e36b4d3908f04b1cdb4405140f75d061df8d1ad3421bfcb99d6beae261c534`
covers clean R105 commit `252f12466d265d73d70601ee034004f095e1a46d`,
tree `1041e0cec547997afd18b2e8021c4a39623a2771`.
Full mandatory validation succeeded: both 134-test runs passed
(42.31 s and 42.49 s); all Mypy gates passed; annotated BasedPyright
reports exactly three deliberate errors and no unintended errors
(upstream raw 2557). The 27-file inventory, 173 documented named
functions, 2767 contracts and native Deal controls passed. Full
make check: 486.75 seconds, maximum RSS 914580 KiB, zero swaps.
The supplemental native Prospector equivalence gate also succeeded.

| Metric | R65 baseline | R68 actual | Reduction vs R65 | R69 maximum (half R68) |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 2 | 7 | -250.00% | 3 |
| Complete Flake8 | 2 | 7 | -250.00% | 3 |
| Ruff | 399 | 177 | 55.64% | 88 |
| Prospector (raw) | 705 | 624 | 11.49% | 312 |
| Pylint | 554 | 357 | 35.56% | 178 |
| Prospector (coherent, separate native baseline) | n/a | 345 | n/a | 172 |

Only Ruff met the independent R65 half-count target. Six incidental
Flake8 formatting regressions entered R105; the earlier local
formatting verification missed these, and R106 corrects all six.
The native coherent count excludes exactly 279 contradictory
pydocstyle messages from the same R68 raw report; no raw finding
is removed from the historical metric.

R106 replaces 142 frozen, slotted dataclass predicate-only records
with typed standard-library NamedTuple records. These are immutable
collections of callable fields, not mutable domain objects with
independent instance state. The records are used only for their
named predicate members; no repository caller uses dataclass
reflection, equality, representation, or identity of the records.
NamedTuple changes those unused representation details, and its
inherited tuple count method requires the private seed-parser field
to be named seed_count instead of count. No domain data type is
converted. Preserve each callable annotation, original lambda body,
signature, construction arguments and decorator reference.

With explicit requester approval for the fixtures, consolidate
108 module-level annotated lambda assignments into ten new typed
policy records and two existing records, using descriptive field
names and the same lazy validator bodies. This includes all 51
typed bindings in the two intentional control fixtures. The three
nested annotated lambdas remain. Organize the division fixture's
imports without changing its arithmetic or checks. Remove 117
blank lines before class docstrings (R68 D211); retain the entire
documented structure, using the coherent profile's D211 convention.
The original raw Prospector command, all analysis settings,
and the full tracked inventory remain unchanged.

Local verification using Python 3.13:
- All 27 files parse. After resolving named predicates and policy
  members, the complete AST of every one of the 173 named function
  definitions, bodies and decorator lists matches R105.
- The actual coverage auditor reports 173 documented functions and
  2767 distinct contracts, with no missing, duplicate or below-floor
  function or file. The seed catalog remains byte-identical (SHA-256
  `1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`);
  default eight replicates and maximum 100 are unchanged.
- Direct Pycodestyle, Pyflakes, McCabe, flake8-commas and
  flake8-quotes scans reproduce all seven archived R68 findings
  against R105, and now report only the pre-existing IQ-gap C901
  complexity 25 for R106. These are actual component results,
  not a full computer10 run.
- Native Deal lint accepted 21 of the 23 modified positive Python
  files; the same two tests requiring unavailable pytest dependencies
  could not be checked locally. The positive division control passes,
  and the deliberate negative produces exactly one DEL012 with
  unchanged value -1, text and source content. Its row changes from
  136 to 144 due to storage and docstring formatting. With native
  Deal enabled and disabled, 90 differential calls comparing R105
  and R106 fixture outputs or exception types match.
- No shell script was changed or executed. The full runtime suite,
  Mypy, BasedPyright, pinned Ruff, raw and coherent Prospector, and
  Pylint remain pending R69 validation on computer10.

The 108 removed E731 binding patterns (R68 111) and the 117
corrected D211 class layouts are directly counted source changes,
not native Ruff or Prospector measurements. R68's 82 Pylint
and 75 Prospector too-many-instance-attributes findings on
predicate records motivate the immutable data-only representation;
the actual resulting counts require the pinned analyzers. Using
the no-blank-line convention changes each D211 into D203 in the
raw scan, so spacing alone cannot reduce the raw metric. Its
R68 mutually conflicting class and multiline-summary rules
contribute 396 findings for the existing documented structure,
above the R69 target of 312; the supplemental coherent metric
is tracked separately and never substituted for raw Prospector.
Do not claim an all-five 50% reduction until native measurements
establish it.

### R69 measured diagnostics (failed validation) and R107 recovery

R69 archive SHA-256
`a92eaca68f2aae184e3723245ec249ba63039993ce773c5bfd03096ee6248f0f`
covers clean R106 commit `5f7e8a86a9dabac0670ee7f1d04f5ac5d56710e8`,
tree `1ad0d8f1ce3727528f23836978faadbcfefb705c`.
Both 134-test runs passed, native Deal lint passed all 26 positive
files and reported exactly one deliberate DEL012 on return -1, and
the actual coverage audit still accounted for 173 documented
functions, 2767 distinct contracts and 27 Python sources. All executed
Mypy gates passed, including plain and upstream Deal plugin scans.
Make check exited 2 after 349.05 s, maximum RSS 940800 KiB, zero swaps.
The inline control generator aborted because it did not resolve the
new grouped division-fixture predicate members. Subsequent gates
did not run; R68 remains the last fully validated baseline.

| Metric | R68 actual | R69 actual | Reduction | R68 half-count target | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Maintained Flake8 | 7 | 1 | 85.71% | 3 | met |
| Total Flake8 | 7 | 1 | 85.71% | 3 | met |
| Ruff | 177 | 70 | 60.45% | 88 | met |
| Prospector (raw) | 624 | 554 | 11.22% | 312 | missed |
| Pylint | 357 | 274 | 23.25% | 178 | missed |
| Prospector (coherent, supplemental) | 345 | 148 | 57.10% | 172 | met |

The supplemental equivalence gate verified 406 contradictory
formatting findings in the unchanged raw R69 report. These are
partial-run measured reductions, not a successful cycle; do not
advance the validated baseline. The raw 554 findings include
223 D203 and 183 D213. R106 eliminated the measured wide-record
instance-attribute findings but the annotated BasedPyright scan
regressed from three deliberate errors at R68 to 5248 errors
(raw upstream 7802, previously 2557). Of those annotated errors,
3713 are unknown-lambda diagnostics. Local inspection associates at
least one diagnostic with the declaration, construction, or use
of each of the 152 converted or newly grouped NamedTuple policy
records. The pinned Mypy checks did not detect this contextual
typing regression; the prior local Deal and component scans also
could not detect it.

R107 therefore restores frozen, slotted standard-library dataclasses
for all 152 affected predicate-only records, returning to the R68
constructor-context technique. Retain the 108 grouped typed
predicates, their named fields, the private seed_count field, all
117 class-docstring spacing corrections, and the actual positive
and negative controls. The preexisting NamedTuple domain records
are untouched. This intentionally gives up the R106 representation's
wide-record design-count improvement until an independently
validated type-safe alternative is available. No claim is made that
R107 reduces Pylint or raw Prospector relative to R69. Restore the
two R68 typing import orders (R69 I001), consolidate five actual
SIM117 nested context managers with exact inverse AST comparison,
remove one redundant float-literal constructor (UP018), and
replace three non-narrowing test assertions with corresponding
unittest assertions that also run under Python -O. No test
condition or scientific calculation is removed. All 173 resolved
Deal decorator ASTs and callable signatures equal R105, and the
only five changed callable bodies are the described test edits.

Update the inline-control generator to independently resolve all
standalone or immutable record policy bindings. Require a canonical
Final constructor, an immutable predicate-only class, exact unique
field correspondence, lambda values, and complete decorator
consumption; reject residual executable references. Remove only
the resolved scratch declarations after reconstructing the exact
inline validators. Local extracted-Python tests accept R105,
R106, and R107 fixtures; the R107 generated inline control has
the exact same executable non-import AST as R105. Eight negative
controls reject missing/unreferenced, duplicated, non-lambda,
non-immutable, or otherwise malformed members, residual references,
and same-file overwrite. The actual defaulted positive Deal runtime
checks pass; the deliberately invalid scratch control is never
executed.

Add a separate exact annotated BasedPyright gate: the original
source scan and full native JSON remain unchanged. Derive the three
R68 intentional diagnostics' locations from the deliberate inline
negative fixture lambda, require the exact diagnostic multiset
(path, severity, rule, span, first message line) and summary counts,
and reject any other or missing finding. Native R68 and R69 JSON
with paths relocated to their verified local source snapshots
respectively pass and fail this checker; seven controls for absent,
duplicate, wrong-location, wrong-rule, wrong-message, wrong-path,
or inconsistent summary diagnostics are rejected. This is a
strengthened validation gate, not a diagnostic exclusion. The
independent raw upstream scan remains a separate baseline.

Add separate informational Mypy and BasedPyright scratch
construction probes for future work, comparing the R68 reference
dataclass, NamedTuple keyword and positional constructors, and
explicitly typed tuple arguments, including a deliberately mistyped
float validator in each case. The probe results are not part of
any of the five tracked-source metrics. Do not change the maintained
representation again until a candidate is demonstrated clean for
the positive examples and detects the concrete negative errors.

Local Python 3.13 verification: all 27 Python files parse; the
actual coverage auditor still reports all 173 documented functions
and 2767 distinct contracts with no missing, duplicate or below-floor
functions or files. Direct Flake8 constituent analyzers report
only the unchanged IQ-gap C901 complexity 25; native Deal lint
accepts the actual division fixture and retains precisely one
DEL012 with value -1, identical text and source content (row 147).
The original random.org seed catalog SHA-256 remains
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`,
eight default and 100 maximum replicates. Both edited shell
scripts pass Bash syntax checks, but ShellCheck is unavailable
here and the shell scripts have not been executed locally; the
embedded Python controls were executed independently. The full
R70 suite and all pinned type/analyzer scans remain pending on
computer10. R70 is recovery from failed R69, not a new validated
50-percent baseline; the independent R68 targets remain
3, 3, 88, 312 and 178, with supplemental coherent target 172.

### R70 measured recovery and R108 IQ-gap staged validation

R70 fully validated clean R107 commit
`d134e8dd15b26b0cde72b4a7d97770dc6e658558`, tree
`a1162eb0aa458db2b86955bebb7fa7399a91793b` on computer10.
The supplied `python-analysis-r70.tar.gz` archive SHA-256 is
`82d6f27949d25f3173eb88e8be4a3bed412a493da7ed3c23a948bdb9ca1a5ebf`.
All mandatory gates succeeded, including the repaired inline-control
generator and exact annotated BasedPyright control gate. Both 134-test
runs passed (42.87 s and 42.55 s). Complete make check elapsed 487.76 s,
maximum RSS 922780 KiB, no swaps, exit 0. The coverage audit retained
27 Python files, 173 documented functions, 2767 distinct contracts,
and minimum 15; actual Deal accepted 26 positive files and retained
exactly DEL012 on return -1. Annotated BasedPyright: three deliberate,
zero unintended errors; unmodified upstream scan: 2557 diagnostics.

| Metric | R68 fully measured | R70 fully measured | R68 maximum | R71 maximum (half R70) |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 7 | 1 | 3 | 0 |
| Complete Flake8 | 7 | 1 | 3 | 0 |
| Ruff | 177 | 65 | 88 | 32 |
| Prospector (raw) | 624 | 629 | 312 | 314 |
| Pylint | 357 | 363 | 178 | 181 |
| Prospector (coherent, supplemental) | 345 | 223 | 172 | 111 |

R70 is a successful mandatory recovery and the latest fully validated
measurement, not a successful all-five reduction cycle. Raw Prospector
and Pylint rose compared with R68 and the coherent half-count target
was also missed. The raw/coherent multiset equivalence gate identified
406 mutually contradictory D203/D213 findings in the original raw
report; do not subtract them from that series. The unchanged class and
docstring structure already exceeds the R71 raw target.

The R70 scratch construction probe gives an actionable direction for
the unsolved wide-policy-record design counts. Both positional and
keyword NamedTuple constructors leave lambda inputs unknown to
BasedPyright. In contrast, the explicitly annotated tuple of Callable
arguments passed to a NamedTuple constructor via unpacking contextualizes
the two valid lambdas and detects the intentionally invalid float
.upper() call. Mypy identifies the intentional error in all four
patterns; BasedPyright detects the concrete invalid float attribute in
the dataclass and typed-tuple variants only. The typed-tuple approach
requires extending and independently testing source resolution and the
inline-control generator before a maintained migration; no further
blanket representation change is made in R108.

R108 addresses the one remaining Flake8 C901 finding, the remaining
Ruff batches, and repeated source-local contract declarations:

* Extract the standalone IQ-gap campaign's ordered lazy block construction
  and checked result-schema boundary into two documented, individually
  contracted helpers (17 and 16 distinct Deal contracts respectively).
  Preserve root/tag/scenario/block entropy addresses, uint64 conversion,
  original delayed tasks and scheduler, precise result checks, arithmetic,
  and publication order. The result-schema boundary returns the original
  tuple by identity. Guard both divisors inside their own predicates;
  Deal need not evaluate related preconditions in declaration order.
  Rename command-local bindings to avoid collisions with helper locals.
* Reuse 70 identical earlier same-module named predicates across eleven
  source modules. Require identical callable annotation AST and exact
  lambda AST, no defaults, preceding immutable definition, direct
  decorator-only uses, and preserve declarations bearing comments.
  Resolve every affected function's named members back to the original
  lambda AST and compare all function bodies, signatures and decorator
  order against the pre-deduplication candidate: exact equality.
  These are removed repeated storage fields, not removed contracts.
* Apply 17 of the actual safe R70 Ruff I001, SIM300, and B009 fixes
  (the other three B009/B010 fixes would break the precise AST/private
  Deal interface typing). Inline the scalar root-finding closure at its
  typed numerical call site; contextually type the two Deal test callbacks
  as a tuple instead of two untyped inline call arguments. Convert 14
  ordinary or type-sensitive test assertions to unittest checks while
  preserving their predicates, maintaining narrowing through already
  checked casts where needed. Such checks continue under Python -O.
  Retain the remaining complex independent assertions and the explicit
  exact-class checks rather than weakening the test or numerical domains.
  Neither deliberate fixture, analyzer inventory, rule set, dependency
  pin, nor shell script changes.

Local Python 3.13.5 tests use the actual pinned primary analyzer and
runtime versions (Deal 4.24.6, Astroid 3.3.11, Dask 2026.8.0,
NumPy 2.5.4, SciPy 1.18.1, Pytest 8.4.2, Mypy 2.4.1,
BasedPyright 1.40.2, Ruff 0.15.10, Flake8 7.3.0, Pylint 3.3.8,
Prospector 1.17.3). Source snapshots were verified against original
Git blob hashes. The scratch environment is not computer10's complete
dependency lock or checkout. Every tracked Python source parses; the
structural audit gives 175 documented functions and 2800 distinct
contracts, zero problems and minimum 15. Native Deal lint accepted the
26 positive sources and retained precisely DEL012 (row 147, value -1)
on the unchanged negative fixture; the 134-test local regression
suite passed. Independent plain and upstream Deal-plugin Mypy scans
of the three standalone entries and 24-file core passed. The annotated
BasedPyright report matches the exact three deliberate R70 diagnostics
(including spans and message, with only the scratch root relocated).
The two proof/control fixtures remain byte-identical, as does the seed
catalog SHA-256
`1b02296cb983378a5acecc09f0a497b602b91df0c4f18355982b5b747305aed3`.
Eight default and 100 maximum replicates are unchanged.

A real CLI differential used two roots, 1000 rows per replicate,
500-row blocks and two workers: all ten scenario records, including
both replicate means, and both generated LaTeX tables are identical
to R107. Only elapsed time and source/reducer/seed-parser provenance
hashes differ. With Deal enabled and disabled the result-schema helper
returns the valid object by identity and rejects 15 different malformed
worker collections (size, type, fields, and nested counts). A real
four-task lazy graph has four distinct keys; seven malformed graph
configurations are rejected by Deal preconditions, including zero
block size and one test in the correlation domain. These additional
IQ-gap checks were disposable scratch tests, not new tracked tests.

Native local scans with the unchanged 27-source inventory and exact
commands give the following candidate counts. Flake8 includes the
same plugins and bootstrap, with no findings; the final guard-only
change was rechecked in the edited module. Prospector's actual raw
and coherent scans satisfy exact diagnostic multiset equivalence;
the 414 contradictory messages remain included in the raw count.

| Metric | R70 actual | R108 local candidate | Reduction | R71 target |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 1 | 0 | 100.00% | 0 |
| Complete Flake8 | 1 | 0 | 100.00% | 0 |
| Ruff | 65 | 31 | 52.31% | 32 |
| Prospector (raw) | 629 | 625 | 0.64% | 314 |
| Pylint | 363 | 352 | 3.03% | 181 |
| Prospector (coherent, supplemental) | 223 | 211 | 5.38% | 111 |

The two remaining Pylint and Prospector raw reduction objectives are
not achieved; the coherent supplemental target is also missed.
The raw structured-documentation conflict is unresolved and the
new documented helpers add some contradictory layout diagnostics.
R108 is a partial candidate. It has not run full make check in the
complete computer10 checkout, including the upstream raw BasedPyright
scan and all patched Deal plugin and auxiliary analyzer controls;
do not advance the validated baseline before R71. No report or proof
source or historical simulation artifact was modified. The appropriate
next step is to measure R71 on computer10 using the existing
ShellCheck-first validation instructions, then investigate the
typed-tuple policy representation with independent native lint,
coverage, runtime, and strict typing controls.

## R71 measured verification and R109 typed immutable tuple policies (2026-12-20)

Computer10 supplied a clean full baseline run of R108,
`6f3b38b8f2a027f3334cc1f0b1017e9eb3db6a77`. The R71
`python-analysis-r71.tar.gz` archive has SHA-256
`8961c5f5fbd2950dff5b080b1bd3140a12e4c51c510f7fbfd82318bfc7a777f7`.
The elapsed time was 486.03 seconds, peak RSS 895976 KiB, no swaps,
exit status 0. The 134 tests, all mandatory gates and native positive
and negative controls passed. Both Flake8 counts are now zero;
annotated BasedPyright has exactly the three deliberately retained
negative-fixture findings; the unchanged upstream scan has 2588.
The audited source inventory is 27 Python files, 175 named functions,
2800 distinct contracts, minimum fifteen.

R109 replaces 80 wide frozen dataclass policy records with immutable
standard-library NamedTuple records. A preceding explicitly typed, fixed
length Final tuple supplies contextual lambda argument and result types
without casts or unknown-type exemptions. Shared lazy callable type
aliases abbreviate repeated signatures while keeping per-field and
per-slot annotations identical. The scratch AST differential compared
all 1071 migrated lambda expressions and resolved field annotations
against the exact R108 Git blobs: all are identical. Neither deliberate
control fixture was changed. Policy bindings remain module-local and
decorators continue to refer to named fields, not positional indexes.

The coverage auditor checks the exact adjacent schema, fixed tuple
annotation, field order, arity, distinct names and original AST lambda
identity, reusing the validated keyword-policy parser. Native Deal
source resolution uses the original astroid lambda in its defining
statement scope. Independent committed tests verify duplicate detection,
malformed annotation/arity/binding rejection, successful and failing
postconditions selecting the second tuple field, imported negative
preconditions, and unresolved members. Legacy keyword policies and the
original inline/native fixture controls remain in place. No analyzer
rules or source-inventory exclusions were changed.

Resolve fixed external program names before subprocess creation, using
standard-library PATH discovery and a typed absolute Path preserving the
selected executable's basename and symlink spelling. Git enumeration
also resolves its executable before spawning. Missing executables are
explicit FileNotFoundError failures at the appropriate Deal boundaries.
A disposable regression fixture tests discovery, alias identity and
missing-program errors without launching the marker file. Replace all
ten remaining type-sensitive test asserts with standard-library
TestCase checks and only narrow a value after its explicit runtime
class guard. The original independent numerical checks remain.
Use Python 3.13's constrained generic type-parameter syntax for the
block moment finalizer. Report builds were not executed locally.

Local evidence on the exact 27-file inventory: 181 named functions,
2901 distinct Deal decorators, minimum fifteen, no missing,
duplicate or undocumented functions. Native Deal accepted 26 positive
sources and found precisely DEL012 (row 147, value -1) in the unchanged
negative fixture; the 137-test regression suite passed before the final
two-exception propagation amendment to the lint entry point. The lint
entry-point tests were rerun on that amendment. Plain and Deal-plugin
Mypy accepted the 24-file core and each of the three standalone entries.
The final annotated BasedPyright scan matches R71's exact three
deliberate diagnostics, including spans and messages after source-root
relocation. Flake8 was clean across all 27 files before the final
exception-list amendment, which was independently rechecked. Local raw
and coherent Prospector diagnostics have exact multiset equivalence
after excluding exactly D203/D213 (426 messages). Native Pylint's
too-many-instance-attributes findings decrease from 84 to 5;
Prospector's corresponding count decreases from 70 to 1. Python source
changes cover 22 files (+6585/-3922 lines); the extra typed declarations
and verification code increase net source length, not scientific scope.

| Metric | R71 actual | R109 local candidate | Reduction | R72 target |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | stays zero | 0 |
| Complete Flake8 | 0 | 0 | stays zero | 0 |
| Ruff | 31 | 12 | 61.29% | 15 |
| Prospector (raw) | 625 | 578 | 7.52% | 312 |
| Pylint | 352 | 302 | 14.20% | 176 |
| Prospector (coherent, supplemental) | 211 | 152 | 27.96% | 105 |

R109 meets the two zero-Flake8 objectives and the Ruff reduction target,
but misses the raw Prospector, Pylint, and supplemental coherent
Prospector targets. The contradictory raw docstring diagnostics alone
exceed the raw target; they were not suppressed. Remaining Pylint
findings include shared source signatures, exact runtime type checks,
unnecessary-lambda suggestions, and complexity. Keep exact-type
semantics and independently meaningful Deal checks; do not substitute
subclass acceptance merely to quiet an analyzer.

R109 is a partial candidate, not a new fully validated baseline. The
complete computer10 checkout, ShellCheck (unavailable in the local
snapshot), report ownership checks, full auxiliary analyzer/negative
control suite and upstream raw BasedPyright measurement remain for R72.
No repository shell script was executed without ShellCheck. No Rocq
proof, LaTeX report, PDF, seed catalog or retained numerical artifact
was changed. Run the existing ShellCheck-first validation script for
R72 against the exact new branch head and retain its archive.

## R72 measured verification and R110 shared report boundaries (2026-12-20)

Computer10 supplied the full validation result for R109,
`5df4f5f6d759e4628cc9f71df9752766de63449f`. The R72 archive
`python-analysis-r72.tar.gz` has SHA-256
`b84692d1f76b8e9157735438b36b22bcffa73b20441f68a3c711b2c022ae49f5`.
Elapsed wall time 488.16 seconds, peak RSS 893336 KiB, no swaps,
exit status 0. All mandatory gates and 137 tests passed. The 27
Python files contained 181 documented functions and 2901 distinct
contracts, minimum 15. Annotated BasedPyright has the exact three
deliberate fixture diagnostics; upstream BasedPyright has 2680.
The actual measured baseline matches all R109 candidate lint counts.

R110 centralizes seven shell-free external report command sites in
three documented, independently contracted helpers in
`reporting/provenance.py`: XeLaTeX/latexmk compilation, Poppler
metadata/title extraction, and binary page rendering. Preserve the
original flags and bibliography search order, force rebuild only for
document-only revisions, 240/180-second compiler timeouts, 30-second
text extraction, 180/120-second render timeouts, and separate stale-page
cleanup policies. Preserve exact native process text, report author
and layout checks, and command failure propagation. The typed native
CompletedProcess boundary checks captured text and metadata; reject
missing/unreadable input and unsafe or source-overlapping destinations.
Both metadata call sites explicitly supply the mode rather than rely on
Deal's runtime forwarding of omitted default arguments.

Use runtime-checkable writable endpoint protocols and an immutable
exact-class identity registry in the native lint compatibility module.
Identity-based dispatch retains the prior exact-class semantics (not
subclass or custom metaclass equality). Retain the pinned dynamic
private API lookup. Centralize the five duplicate Dask callable
adapters in the existing shared block simulation module; the adapters
still reference the original upstream callables. Reuse existing
module-level imports rather than repeat test-local imports; leave
optional distributed imports lazy. Include the shared Dask adapter
source digest in the standalone IQ-gap run metadata and in the
document revision source digest inventory.

Add three regression tests verifying all report process flags, text
versus binary capture, timeouts, and independent cleanup/failure
behavior, including preserving the simulation stale-image policy.
A separate real Poppler smoke test used a disposable two-page PDF,
verified author metadata and title extraction, and produced two page
images under active Deal contracts. This was not an actual repository
XeLaTeX report build. The live smoke test caught an omitted argument
at the newly factored boundary; require and pass the mode explicitly.
A real IQ-gap CLI differential with two roots, 1000 rows per
replicate, 500-row blocks, and two workers produced all ten scenario
records exactly equal and both generated LaTeX tables byte-identical
to R109. Metadata changes are limited to elapsed time, source and
provenance hashes, and the new adapter hash. Eight default/100 maximum
replicates, seed catalog, and prior retained artifacts are unchanged.

Nine Python files changed (+716/-279 lines before the final same-line
explicit-mode correction). Both deliberate control fixtures, analyzer
rules, inventory, dependency pins, report and Rocq proof sources,
historical simulation artifacts, and shell scripts are unchanged.
The native local structural audit covers 187 documented functions,
3006 distinct Deal contracts, minimum 15, zero coverage problems.
Native Deal accepts all 26 positive files and retains exactly DEL012
(row 147, value -1) on the original negative fixture. Runtime regression,
plain and Deal-plugin Mypy, annotated BasedPyright exact-control
and auxiliary static-analysis evidence are detailed below.

| Metric | R72 actual | R110 local candidate | Reduction | R73 target |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | stays zero | 0 |
| Complete Flake8 | 0 | 0 | stays zero | 0 |
| Ruff | 12 | 6 | 50.00% | 6 |
| Prospector (raw) | 578 | 570 | 1.38% | 289 |
| Pylint | 302 | 269 | 10.93% | 151 |
| Prospector (coherent, supplemental) | 152 | 132 | 13.16% | 76 |

The two zero-Flake8 objectives and Ruff target are met. The raw
Prospector, Pylint and supplemental coherent targets are not met.
Raw and coherent diagnostic multisets are identical after removing
exactly 438 contradictory D203/D213 messages (241/197 respectively);
these messages are still included in the raw count, exceeding the raw
target by themselves. Exact-class dispatch reduces Pylint C0123
findings from 63 to 45. Remaining Ruff findings are five S603 external
process boundaries and one B009 pinned private-interface lookup;
do not suppress or conceal them merely to meet a numeric goal.

On the final corrected source the local regression suite passed all
140 tests (52.26 seconds). Plain and native upstream Deal-plugin
Mypy both accepted the 24-file core and all three standalone
entry points independently. Pyflakes is clean. The annotated
BasedPyright report matches the exact three R72 deliberate control
diagnostics (including spans and text, after relocating the source
root). The local upstream BasedPyright scan reports 2776 errors,
96 more (3.58% higher) than the actual R72 baseline; this is a
regression in the unannotated measurement and not a successful
reduction. No new annotated diagnostic or analyzer exemption was
introduced. Full exact-inventory local scans were repeated after
the explicit-mode correction; their counts are as tabulated.

R110 is a partial candidate, not a newly established validated
baseline. The complete computer10 checkout, full make check including
the full auxiliary analyzer and patched plugin controls, and
ShellCheck (unavailable in the local snapshot) remain for R73.
No unchecked repository shell scripts were executed. Run
the existing ShellCheck-first validation instructions for R73 and
retain the full measurement archive before advancing the validated
baseline. Prioritize raw Prospector's incompatible documentation
rules as a separately transparent configuration issue, and continue
structural reduction of Pylint and coherent Prospector findings
without deleting meaningful predicates or weakening soundness.

## R73 measured verification and R111 shared command and policy boundaries (2026-12-21)

Computer10 supplied a full successful validation of R110,
`facd9f299a5354f41ed0ac9d8f9f5414624a375f`. The R73 archive
`python-analysis-r73.tar.gz` has SHA-256
`8bafabf29b797789a2898549162f535b813db81501475c4748310a2f5634754c`.
The clean branch checkout passed all mandatory gates, including all
140 tests. Elapsed time 490.81 seconds, peak RSS 903676 KiB, no swaps,
exit status zero. The 27 Python files contain 187 named functions and
3006 distinct contracts with minimum 15. All six static-analysis
counts match R110's candidate. Annotated BasedPyright retained the
exact three deliberate fixture findings; upstream BasedPyright 2776.

R111 centralizes the remaining five external execution sites into two
explicitly contracted, shell-free argument-vector adapters. The text
adapter is shared by the Git source inventory, native Deal subprocess
and Poppler text observations. It preserves universal newline decoding,
checked status, original argument order, captured stdout and stderr,
working directory and individual timeout. The binary adapter retains
the compiler's combined-log redirection and renderer's byte capture
without decoding diagnostic bytes. Existing report modes, cleanup
policy and timeouts, source enumeration fallback and native lint
negative control remain intact. Both adapters validate an absolute,
nonempty argument vector, reject NUL arguments, check working-directory
and positive timeout conditions, and preserve native exception
evidence. They do not constitute a general sandbox or claim that an
arbitrary caller's command is trustworthy.

Fifty structurally identical closed zero-argument predicate groups
(150 occurrences) are consolidated into existing module-local typed
immutable records in six modules. This removes 100 repeated lambda
declarations, not contracts. The original closure expressions are
evaluated at contract-call time. Place the closed history predicate
after its decorated function to avoid circular type inference.
Separately combine 30 adjacent single-callable keyword-policy
records into 13 typed immutable NamedTuple records in four modules,
using the already independently tested fixed tuple constructor
pattern. Preserve the exact 183 original lambda ASTs and corresponding
resolved callable annotations, source field identities and decorator
order. A scratch inverse expansion checks the original function ASTs
(including signatures and bodies) against the new source. Incidental
formatter trailing commas, parentheses and quote layout were
corrected with exact AST comparisons. The two deliberate control
fixtures and every analyzer configuration and source-inventory rule
remain unchanged.

Add a committed live-process test checking native text normalization,
argument evidence, nonzero binary error output and code, and rejection
of empty/relative argument vectors through unittest's exception
assertion API. Retain prior mocked report process tests. A disposable
real two-page PDF smoke test confirmed the title text, author and
two rendered pages under active Deal contracts. No actual repository
XeLaTeX reports were built. A separate seeded IQ-gap differential,
two roots and 1000 rows per replicate, 500-row blocks, two workers,
produces all ten numerical result rows exactly equal to R110 and both
generated LaTeX tables byte-identical. Only elapsed time and the
source/provenance hashes change. The 100-entry seed catalog, default
eight and maximum 100 replicates, report sources, proofs, historical
assets and shell scripts are unchanged.

The exact R110 baseline for every Python file was checked against
its Git blob SHA. Eleven Python files changed (+1919/-1460 lines),
with the same 27-source inventory. The final coverage audit finds
190 documented functions, 3057 distinct contracts, minimum fifteen,
zero coverage violations. The two new adapters have 16 distinct
contracts each, the new regression test 19.

| Metric | R73 actual | R111 local candidate | Reduction | R74 target |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | stays zero | 0 |
| Complete Flake8 | 0 | 0 | stays zero | 0 |
| Ruff | 6 | 3 | 50.00% | 3 |
| Prospector (raw) | 570 | 559 | 1.93% | 285 |
| Pylint | 269 | 246 | 8.55% | 134 |
| Prospector (coherent, supplemental) | 132 | 131 | 0.76% | 66 |

Pylint W0108 unnecessary-lambda findings fell from 45 to 21.
The raw Prospector/coherent multiset equivalence check removes
exactly D203/D213 (226 and 202 messages respectively) from raw
diagnostics and matches all 131 native coherent diagnostics. The
remaining 428 contradictory docstring findings alone exceed the
raw target. Do not treat their removal from the supplementary
profile as a raw reduction. Ruff's two remaining S603 command sites
and B009 private Deal hook are not suppressed; keep them explicit.
Upstream unannotated BasedPyright reports 2822 diagnostics, an
increase of 46 (1.66%) versus R73; annotated BasedPyright matches
the same exact deliberate control (including spans and messages
after root relocation). No change to the typing interfaces or
suppression policy.

On the final source all 141 local tests passed (108.31 seconds).
Both plain and native Deal-plugin Mypy accepted the 24-file core
and each standalone analysis entry point. Full inventory Flake8 and
Pyflakes, Pylint errors-only and Ruff correctness scans are clean.
The native positive inventory accepts all 26 files; the unchanged
negative control returns exactly DEL012 at row 147, value -1.
The parallel local analyzer run timed out during its independent
native Deal lint subprocess; a standalone rerun with the original
120-second timeout completed successfully in 36.76 seconds. All
reported final lint counts use the corrected sources; the runtime
and static control suites were not weakened. The serial rerun,
not the timed-out attempt, establishes the local native lint result.
The complete source-inventory audit and raw/coherent equivalence
also pass.

R111 meets the two zero-Flake8 objectives and Ruff's 50% reduction,
but misses raw Prospector, Pylint and supplemental coherent targets.
This is a partial local candidate, not a new fully validated
baseline. The complete computer10 checkout, full auxiliary checks
and ShellCheck are not locally available. In particular Bandit's
pinned package was absent locally, so its high-severity gate has
not been remeasured. No unchecked repository shell script was
executed. Run the ShellCheck-first R74 validation against the new
branch head and retain the archive. Continue structural remediation
and do not change the raw denominator or weaken the proof, contract,
or negative-control requirements.

## R74 measured verification and R112 independent LaTeX analysis (2026-12-21)

Computer10 supplied a clean-branch validation of R111,
`e44cf30b030ff303f299b2433594e4c753d06f78`. The archive
`python-analysis-r74.tar.gz` has SHA-256
`4182aa17cdc9c8a6a39ed291e4eddca73071a6de5d15a7cf30cd788764c8f763`.
All mandatory gates passed; 141 regression tests passed in 46.05
seconds in the separately recorded verbose test run. Full make check
elapsed 490.69 seconds, peak RSS 910460 KiB, no swaps, exit status
zero. Coverage confirmed 190 documented functions, 3057 distinct
Deal contracts, minimum fifteen and zero coverage violations, on the
same 27-source inventory. Native Deal accepted the 26 positive files
and retained the original negative DEL012 at row 147, value -1.

| Metric | R73 actual | R74 actual | Reduction | Next 50% target |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | stays zero | 0 |
| Complete Flake8 | 0 | 0 | stays zero | 0 |
| Ruff | 6 | 3 | 50.00% | 1 |
| Prospector (raw) | 570 | 559 | 1.93% | 279 |
| Pylint | 269 | 246 | 8.55% | 123 |
| Prospector (coherent, supplemental) | 132 | 131 | 0.76% | 65 |

All six primary/supplementary counts match the R111 local candidate.
The raw/coherent equivalence gate passes; D203/D213 remain 226 and
202 findings, respectively. Upstream BasedPyright reports 2822,
annotated BasedPyright retains the exact three intentional findings.
Plain and Deal-related Mypy and type controls, Ruff correctness,
Pylint errors-only, Bandit high severity, and all other mandatory
gates passed. The three reduction targets missed in R111 remain
unmet; reinstating the confirmed baseline is not a new reduction.

At Anders Hellström's request R112 adds native ChkTeX and LaCheck
analysis to `make check`, with separate diagnostic and strict
targets, an independent CI workflow, raw source inventories, tool
identity and package-version evidence, positive and negative controls,
timeouts, per-invocation exit status and complete raw streams.
ChkTeX scans the 58 tracked TeX/style/class sources once, including
shared and generated fragments; LaCheck checks the eight books from
their build directories. See [the LaTeX analysis policy](LATEX_STATIC_ANALYSIS.md).
The normal revision archive includes the separate LaTeX directory.
No Python source, requirements, analyzer rule, seed catalog, Rocq
proof, report source, PDF, or historical simulation evidence changed.
Thus R112 does not claim any additional Python diagnostic reduction;
it isolates the requested new validation infrastructure.

All fifteen tracked shell scripts passed local native ShellCheck
0.12.0 and Bash syntax checks, after correcting the existing retired
source audit's early-consumer SIGPIPE race. The eight canonical
template checks passed on exact copies of the 58 tracked TeX files.
Disposable mock binaries verified 58/8 source invocations, clean
and finding-bearing baseline/strict modes, ChkTeX failure and
inconsistent exit handling, LaCheck zero-status stderr failure,
negative-control failure, and the missing-tool gate. These are
harness tests, not native findings. Native ChkTeX/LaCheck packages
could not be installed in the local execution environment. The first
actual LaTeX baseline and the full computer10 check therefore remain
for R75. Do not count mock diagnostic totals as measured LaTeX
findings, and do not mix LaTeX observations into the original Python
metrics. The previous numerical reduction targets carry forward.

## R75 measured validation and R113 report-only remediation

Computer10 R75 validated clean source commit
`94472be2468e16217c45243349024865ac4dfec5` with exit status zero.
The archive `python-analysis-r75.tar.gz` has SHA-256
`d57020176aa5a44f5a15381effcfaf3fb59ef8305e7842fba6d44bb93e1dd938`.
Full make check elapsed 491.90 seconds, peak RSS 902928 KiB, no
swaps. All 141 regression tests passed. Coverage retained 27 sources,
190 functions, 3057 distinct contracts, minimum fifteen and zero
coverage violations; the 26 positive Deal files and the original
negative control remained effective.

| Metric | R74 actual | R75 actual | Next 50% maximum |
| --- | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | 0 |
| Complete Flake8 | 0 | 0 | 0 |
| Ruff | 3 | 3 | 1 |
| Prospector (raw) | 559 | 559 | 279 |
| Pylint | 246 | 246 | 123 |
| Prospector (coherent, supplemental) | 131 | 131 | 65 |

Upstream BasedPyright remains 2822; the annotated scan retains
three deliberate findings. Raw Prospector D203/D213 remain 226/202.
These mutually incompatible style rules account for 428 raw
observations, exceeding the entire raw target of 279; the coherent
profile must not be substituted for the raw series.

R75 also confirms the first native LaTeX baseline: ChkTeX 692
findings across 58 sources and LaCheck 158 raw observations across
the eight books. Both tools had zero execution errors and passed
their controls. R113 addresses 381 ChkTeX locations and overlapping
LaCheck reference-space locations, rebuilding all eight PDFs while
retaining the recorded numerical evidence. See the
[LaTeX analysis policy](LATEX_STATIC_ANALYSIS.md) for precise
measurement, projected reductions and build evidence.

R113 does not modify Python code or claim any reduction in Python
diagnostics; Ruff, raw Prospector, Pylint and supplemental coherent
targets remain unmet and carry forward. Full R76 native and Python
validation must confirm the new revision. Do not count projected
LaTeX findings as measured reductions, or document builds as newly
executed simulations.

## R76 measured validation and R114 report formatting

Computer10's R76 archive `python-analysis-r76.tar.gz`, SHA-256
`6453600208b728f4b51107025643c43541db03007f8d02a54bc0cb80c68c9d23`,
records clean commit `5ec3381d48f8b2cdedb8303e7746954186d4525b`.
Full check passed (491.17 seconds, peak RSS 916660 KiB, no swaps,
exit status zero); 141 regression tests passed in 45.91 seconds.
The same 27 sources and 190 named functions retain 3057 distinct
Deal contracts, minimum fifteen, all purpose/function documentation
checks, zero coverage violations, 26 positive lint files and the
exact intentional negative control. The annotated BasedPyright
gate retained exactly its three intentional findings.

| Metric | R75 actual | R76 actual | Next 50% maximum |
| --- | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | 0 |
| Complete Flake8 | 0 | 0 | 0 |
| Ruff | 3 | 3 | 1 |
| Prospector (raw) | 559 | 559 | 279 |
| Pylint | 246 | 246 | 123 |
| Prospector (coherent, supplemental) | 131 | 131 | 65 |

Raw Prospector still has 226 D203 and 202 D213 observations; these
contradictory rules alone exceed the entire next raw target. No
suppression or denominator change is used. R76 confirms the native
LaTeX improvements from R113: ChkTeX 692 to 311 and LaCheck 158
to 43, both with their original rules/inventory and zero execution
errors. R114 explicitly groups TeX math bases and adjacent scripts,
uses booktabs in the older tables, removes direct accesses to KOMA
title internals, strengthens the report structure check, and
rebuilds the eight reports. See [the LaTeX ledger](LATEX_STATIC_ANALYSIS.md)
for measured and projected results.

There is no Python source change in R114 and therefore no claimed
Python diagnostic reduction. The unmet Python targets carry
forward; the R77 full check is still required.

## R77 measured validation and R115 formatting derivation

Computer10 validated clean source commit
`0ae43ae38ae2b8dbc3da4c8e2d789c8f415bcca2`. The archive
`python-analysis-r77.tar.gz` has SHA-256
`05111e2487dcfdec7be35bfff5da3a61c430eac594b2b4ce7d7d586efd846c0a`.
Full `make check` passed in 492.39 seconds (peak RSS 926616 KiB,
zero swaps). All 141 regression tests passed in 46.11 seconds, and
Deal lint accepted 26 positive files plus the intentional negative
control. The full coverage and typed positive/negative gates passed.

| Metric | R76 measured | R77 measured | Next 50% maximum |
| --- | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | 0 |
| Complete Flake8 | 0 | 0 | 0 |
| Ruff | 3 | 3 | 1 |
| Prospector (raw) | 559 | 559 | 279 |
| Pylint | 246 | 246 | 123 |
| Prospector (coherent, supplemental) | 131 | 131 | 65 |

Upstream BasedPyright retains 2822 findings and the annotated gate retains
its exact three deliberate findings. The raw/coherent Prospector difference
is 428 contradictory formatting findings, which alone exceed the raw 279
next-cycle target. The zero-count Flake8 targets remain satisfied; Ruff,
raw Prospector, Pylint and coherent Prospector reduction objectives remain
unmet. No analyzer policy or source inventory changes are authorized to
manufacture a reduction. The LaTeX measurements are separately recorded in
[the LaTeX ledger](LATEX_STATIC_ANALYSIS.md).

R115 edits only the shared table renderer's three TeX control-word
terminators and its documentation, extends an existing contracted test,
and adjusts report sources/templates. The local AST audit parses all 27
Python sources, confirms 190 named functions, 3057 syntactically distinct
Deal decorators and unchanged decorator ASTs, with a minimum of fifteen
per function. Independent execution of the isolated original and revised
`write_table` bodies against the retained header/cell strings reproduces
all 19 old and new table prefixes byte-for-byte; trailing contents are
identical. This isolated I/O regression does not exercise Deal's runtime
or replace the actual Python/Dask suite. Native Python 3.13 and the pinned
Deal/Dask/analyzer installation were unavailable locally, so R78 on
computer10 must validate the new revision and its revised test. No new
Python analyzer reduction is claimed.

## Computer10 R78 measured validation and R116 report-only remediation

Computer10 R78 validated clean source commit
`fe70c3a983dffe256d23140f2aad324f47c28b71`. The archive
`python-analysis-r78.tar.gz` has SHA-256
`9bd91dc61d0a936abd3862f25238779bba0328e363b6dd073dc301a538c8ad82`.
Full `make check` passed in 492.02 seconds, peak RSS 915396 KiB,
zero swaps; all 141 regression tests passed in 46.09 seconds. Coverage
retained 27 sources, 190 functions, 3057 distinct contracts, minimum
fifteen and zero violations. All 26 positive Deal lint files, the
original negative control and the typed positive/negative gates passed.

| Metric | R77 measured | R78 measured | Next 50% maximum |
| --- | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | 0 |
| Complete Flake8 | 0 | 0 | 0 |
| Ruff | 3 | 3 | 1 |
| Prospector (raw) | 559 | 559 | 279 |
| Pylint | 246 | 246 | 123 |
| Prospector (coherent, supplemental) | 131 | 131 | 65 |

Upstream BasedPyright records 2822 findings; the annotated scan retains
the exact three deliberate findings. The raw/coherent Prospector
equivalence gate passed (428 contradictory formatting observations).
The nonzero Python reduction targets are still missed. The two Ruff
S603 observations exercise distinct audited subprocess dispatch modes;
the third, B009, identifies a pinned Deal private-resolver compatibility
access. These require a typed, regression-tested redesign rather than
suppressions or replacement spellings. Pylint includes 45 exact-type
comparisons (some are deliberately required to reject bool and integer
subclasses), 33 excessive-local-count observations and 22 too-few-public-
methods observations. Do not weaken the domain checks or add fake public
methods to records merely to make these counts smaller. A raw Prospector
50% reduction cannot be obtained simply by fixing all 131 noncontradictory
findings while retaining the 428 contradictory observations. Continue to
report the original and supplemental series separately.

R116 contains no Python, Rocq, shell, analyzer policy, test, simulation
asset or campaign-manifest changes. It addresses independently measured
LaTeX diagnostics with explicit XeLaTeX mathematical notation, typography
and reference wording. See [the LaTeX ledger](LATEX_STATIC_ANALYSIS.md).
No further Python diagnostic reduction or full native R79 pass is claimed.

## R118: measured lint refactor after the R117 new-seed campaign

Remeasured the exact 27-file Python inventory against R117 using Python
3.13.5, Pylint 3.3.8, Flake8 7.3.0, Ruff 0.15.10, Prospector 1.17.3
and Bandit 1.9.4. The original rules, deliberate controls and the coherent
supplementary profile are unchanged. See the [machine-readable R118 audit](lint-r118.json).

| Metric | R117 local | R118 local | Reduction | Half target | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Maintained Flake8 | 0 | 0 | stays zero | 0 | met |
| Complete Flake8 | 0 | 0 | stays zero | 0 | met |
| Ruff | 3 | 1 | 66.67% | 1 | met |
| Prospector (raw) | 559 | 518 | 7.33% | 279 | not met |
| Pylint | 246 | 189 | 23.17% | 123 | not met |
| Prospector (coherent, supplemental) | 131 | 87 | 33.59% | 65 | not met |
| Bandit | 15 | 3 | 80.00% | 7 | met |


The native process adapters now share one absolute-argv execution site
with explicit text, byte-capture and log-redirection modes. Their original
contracts remain; the shared boundary declares 21 additional distinct
contracts. Native process exception classes are shared without changing
their identity. Both Flake8 inventories remain clean, and Ruff retains
one explicit S603 observation; Bandit retains B603 at the same native
boundary and two B404 imports (production boundary and independent test).
A pinned Deal staticmethod descriptor is validated explicitly rather than
using unconstrained attribute resolution. No security finding was
suppressed. Exact integer guards reuse the established nominal predicate,
not a broader isinstance(int) test. Boolean checks retain the same
Boolean-only domain. Sequential validation separates type, range and
schema stages without altering the numeric operations. The document-only
builder checks the retained campaign before compiling and declares the
wall-clock effect it actually uses.

Pylint falls by 57 findings, including 32 exact-type diagnostics, all
seven self-import aliases and five list-unpacking warnings. The
coherent Prospector count falls by 44. Raw Prospector falls by 41.
A native style probe independently demonstrated D203 versus D211 and
D213 versus D212 to be mutually incompatible; the remaining raw 431
docstring-style observations (228 D203 and 203 D213) alone exceed the
half target of 279 for the maintained class and multiline-docstring
structure. Their counterpart cannot be removed by changing line spacing
without introducing the opposite diagnostic. Neither the raw count nor
Pylint/coherent Prospector met the 50 percent reduction target. Future
cycles should prioritize genuine functional decomposition and shared
code rather than dummy methods, unsafe exact-type widening, or suppressions.

Verified: all 141 regression tests, zero maintained native Deal
diagnostics with the exact DEL012 deliberate control, 191 named
functions and 3,078 distinct contract declarations (minimum 15, no
coverage problems); strict Mypy clean for all 27 files; annotated
BasedPyright exactly the three deliberate findings; Pyflakes and Ruff
correctness clean. Actual text, binary and redirected subprocess modes
also passed with Deal enabled. ShellCheck and syntax verification passed
for the unchanged validation scripts. ChkTeX and LaCheck are unavailable
in this local environment; the full native computer10 R79 validation
remains pending. No simulation was rerun in R118. All 49 retained
seed/catalog/manifests/generated-data inputs are byte-identical to R117.
Four simulation PDFs were regenerated solely to synchronize syntax-
highlighted line-numbered listings and distinguish the executed R117
source from current lint-only changes. The [document-only rebuild record](../reporting/benchmarks/r118-lint-document-rebuild.json) preserves
both PDF hashes and source deltas without rewriting the R117 campaign record.

## R119: native R79 structural-gate correction

The user-supplied python-analysis-r79.tar.gz verifies R118 commit
c3751adc7fdfbfbddcc81652af19eb45c558876e. Deal lint passed and
all 141 regression tests passed on computer10, but make check stopped
with exit status 2 at the unchanged check_library_layout.sh gate:
Hoeflin's module-style import no longer matched the required absolute
ImportFrom of the canonical finite_real predicate. The archive
contains no subsequent native Python or LaTeX analyzer results.
Its SHA-256 is
6ff1a85e268537f8efb82e0091b405b750491d23098481a676c6600a630ccb39.

R119 corrects both affected deterministic analysis consumers (Hoeflin
and Towers) to import finite_real directly from library.python.numeric
under a distinct private name and assign their public compatibility
alias to that exact object. No predicate, mathematical calculation,
contract, structural check, lint rule or negative control is changed.
Runtime identity checks confirmed both public aliases are the shared
predicate. The unchanged library-layout and all eight book-template
gates now pass locally; all 15 tracked shell scripts pass ShellCheck.
The complete 27-file Python inventory passes contract coverage (191
functions, 3,078 distinct decorators, minimum 15), the maintained Deal
gate and exact negative control, and all 141 regression tests.
Strict Mypy is clean for both changed scripts; annotated BasedPyright
retains only the three deliberate findings.

Native R79 did not reach the analyzers. Local repetition confirms the
R118 counts are unchanged: both Flake8 inventories zero, Ruff 1,
raw Prospector 518, coherent Prospector 87 and Pylint 189. No additional
lint reduction is claimed for this gate correction. The seed catalog,
simulation data, original manifests and all published PDFs are unchanged.
See the [R119 corrective audit](lint-r119.json). Run the next complete
computer10 validation as native R80, preserving the failed R79 archive.

## R120: computer10 R80 validation and native-plugin lint remediation

Native R80 fully validated commit
`4c6696028bf8458c498b9b544c2a08be06ed6316` with exit status 0 in
8 min 13.40 s. The supplied archive SHA-256 is
`2795db65cdd2ff9e07d47acb8de798e0d41a488392f689df3b92e225d52700c3`.
All 141 regression tests and required positive/negative gates passed.
The actual native Flake8 result was **16**, not the plugin-incomplete
earlier local estimate of zero: 15 Q000 findings and one C812 finding,
all in maintained code. Native Flake8 7.3.0 included flake8-commas 4.0.0
and flake8-quotes 3.4.0. R120 pins those exact already-active native
plugin versions to make future local environments comparable; no native
rule or source denominator is changed.

| Metric | Native R80 | R120 local candidate | Required maximum | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 16 | 0 | 8 | 100% |
| Complete Flake8 | 16 | 0 | 8 | 100% |
| Ruff | 1 | 1 | 0 | 0% |
| Raw Prospector | 518 | 511 | 259 | 1.35% |
| Pylint | 189 | 181 | 94 | 4.23% |
| Coherent Prospector (supplemental) | 87 | 82 | 43 | 5.75% |
| Bandit (supplemental) | 3 | 3 | 1 | 0% |

The candidate satisfies two of the five primary reduction targets, not
all five. The 16 native style findings were fixed with AST-preserving
quote and trailing-comma edits; the complete inventory is locally clean
with both native plugins. Remove identity aliases at checked Dask
boundaries without removing the runtime class checks, retain exact
arithmetic order and streamline case-schema validation by using
the existing checked TypeGuard. Divide eight independent regression
scenarios out of overloaded tests without removing any existing test
assertions or boundary probes. The test-splitting audit checks a
multiset of original statement ASTs; the CLI split also adds explicit
manifest-preservation assertions for separate phases. Each new test
retains the original distinct frame and infrastructure obligations.
The local result is 199 documented named functions with 3,201 distinct
Deal contracts, minimum 15, and 149 passing tests. Strict Mypy is clean
on all 27 modules, Pyflakes is clean, annotated BasedPyright contains
only the same three deliberate fixture findings, and the maintained
Deal lint and exact negative-control gate passes. Library and book
template checks and all 15 ShellCheck checks pass.

The raw Prospector docstring contradictions account for 431 findings
in native R80 (D203 228 plus D213 203), and 429 in the candidate. With
the current documented class and multiline docstring inventory,
eliminating every noncontradictory finding would still exceed the
raw target of 259. The coherent profile removes exactly those two
incompatible codes; the local raw/coherent diagnostic multiset
equivalence is verified. Ruff S603 and three Bandit findings refer to
the existing audited native subprocess boundary; no unchecked external
execution is introduced or hidden. Raw upstream BasedPyright in
native R80 was 2,841 and Vulture was 123; these are not claimed as
remeasured for R120. No source exclusion, rule suppression, fixture
change or contract weakening was used.

All eight books are regenerated; see the separate
[document-only rebuild](../reporting/benchmarks/r120-lint-document-rebuild.json).
The original executed seed catalog, CSV/JSON numerical evidence and
campaign manifests remain unchanged. The one generated prose fragment
has an exact byte-reversible sentence-spacing derivation. Native
ChkTeX/LaCheck are not installed in the local analysis environment;
their R80 findings were addressed at the source, but current analyzer
counts are pending. The complete native R81 suite is required before
accepting a new measured baseline. See [the R120 audit](lint-r120.json).

## R121: native R81 validation and typed request/schema refactoring

The native R81 validation fully passed at R120 commit
`f2906be4dcbddc5f64aeef7954360f0940aa8328`: exit status 0,
8 min 13.19 s, all 149 tests and all mandatory controls passed. The
uploaded archive SHA-256 is
`0056b76f5c55f7f5fb752511510d1c826fa993fd17b0cd05e70d1925ff24fbea`.
The native Flake8 plugin-complete results confirm both zero inventories;
Ruff, Prospector, Pylint and Bandit exactly match the R120 local counts.
Native ChkTeX was 1 and LaCheck was 0, with zero execution errors.

| Metric | Native R81 | R121 local candidate | Required maximum | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Maintained Flake8 | 0 | 0 | 0 | stays zero |
| Complete Flake8 | 0 | 0 | 0 | stays zero |
| Ruff | 1 | 1 | 0 | 0% |
| Raw Prospector | 511 | 504 | 255 | 1.37% |
| Pylint | 181 | 168 | 90 | 7.18% |
| Coherent Prospector | 82 | 76 | supplemental | 7.32% |
| Bandit | 3 | 3 | supplemental | 0% |
| Vulture | 123 | 124 | supplemental | −0.81% |
| Raw upstream BasedPyright | 2,950 | 3,054 | supplemental | −3.53% |
| Annotated BasedPyright | 3 | 3 | 1 | 0% |

Two of five primary metrics meet their targets; the complete 50%
objective is **not met**. Pylint too-many-locals falls from 28 to 19
and too-many-statements from 7 to 4, with one fewer duplicate-code
finding. Use named immutable Dask request records directly rather than
recreating positional aliases; retain the precise stored callable and
Delayed types where the type checker interprets them as descriptors.
The BASIC grid uses a transposed broadcast view of the same standardized
grid, and its validated reductions reuse their checked value bindings.
Use the shared ordered event-case schema for both required metadata
and lazy projections. Normalize the public metadata dict once, retaining
the independent archival metadata copy and all original numeric and
identity validation.

Move repeated graph execution and numerical checks into a contracted
pytest fixture used by the separately focused Hoeflin and Sequential
report-table tests, retaining the original two seed/chunk executions
per project. Separate the event, pooling, moment and native-linter
regression scenarios; AST statement multisets establish that the
original assertion and failure-probe bodies remain. Cheap synthetic
record construction is repeated only to isolate independent oracles.
In a direct parent/candidate comparison, the 3 BASIC grid rows and 37
resolved Dask Array graph rows (one catalog root, 2,000 trials, chunks
of 500, single-threaded scheduler) serialized to identical JSON bytes
with SHA-256
`07b18be6a6a3e493fb5a10141b5723aaa641100dad2ede8ecc097cb771388eac`.
This is a small regression comparison, not a replacement for the
historical published block-engine experiment.

All 27 Python modules pass strict Mypy; all 154 local regression tests
pass, 206 documented named functions have 3,312 distinct Deal contracts
and minimum 15, maintained Deal lint and its exact negative control
pass, annotated BasedPyright retains precisely the three deliberate
fixture findings, and full inventory Pyflakes and Flake8 are clean.
All 15 shell scripts pass ShellCheck and the unchanged library and
eight book-template gates pass. The added test fixture has one
Vulture false-positive unused-function diagnostic because pytest
resolves its named fixture indirectly; no code is excluded. Raw
upstream BasedPyright increases by 104 diagnostics alongside the
additional fully contracted test boundaries. It is a separately
reported regression, not evidence of a decrease in the annotated
count. The structural docstring conflicts (D203 228 and D213 200)
still account for 428 raw Prospector findings. The raw/coherent
diagnostic multiset equality is verified. The audited Ruff S603 and
Bandit findings remain rather than being hidden.

The [R121 machine-readable audit](lint-r121.json) records both series.
All eight books were regenerated with the current IQ source listing
and the revised citation; the [document-only rebuild record](../reporting/benchmarks/r121-lint-document-rebuild.json)
retains every artifact and executed-source provenance distinction.
Native R82 validation is pending; no new baseline is accepted yet.

## R122: native R82 validation, contract policy normalization, and test boundaries

Native R82 validated R121 with all 154 tests and mandatory gates passing
in 495.21 seconds. Its complete LaTeX scans found no ChkTeX or LaCheck
diagnostics. The local Python candidate produces the following counts.

| Analyzer | Native R82 | Local R122 | Required maximum | Reduction |
|---|---:|---:|---:|---:|
| Maintained Flake8 | 0 | 0 | 0 | already clean |
| Complete Flake8 | 0 | 0 | 0 | already clean |
| Ruff | 1 | 1 | 0 | 0% |
| Raw Prospector | 504 | 483 | 252 | 4.17% |
| Pylint | 168 | 151 | 84 | 10.12% |
| Coherent Prospector | 76 | 67 | supplemental | 11.84% |
| Bandit | 3 | 3 | supplemental | 0% |
| Vulture | 124 | 124 | supplemental | 0% |
| Raw upstream BasedPyright | 3,054 | 3,135 | supplemental | −2.65% |
| Annotated BasedPyright | 3 | 3 | 1 | 0% |

Two of five primary metrics remain at zero; the requested 50% objective
is **not met**. The raw Prospector report retains 416 contradictory
docstring observations (D203: 216, D213: 200), exceeding the current
target of 252 by themselves. No source or rule is excluded; the
approved coherent profile remains supplemental, and its diagnostic
multiset exactly equals the raw report minus those two rule codes.
Pylint unnecessary-lambda falls from 21 to 14, too-many-locals from 19
to 15; remaining findings are reported rather than suppressed.

Use direct bound predicates for applicable closed Path conditions,
immutable typed records for related test guards, and AST pattern
matching to simplify policy normalization without weakening the auditor.
The frozen R121 inventory produces byte-identical serialized audit rows
under the old and new auditors. Split independent moment, worker,
corruption, report-publication and sequential-boundary regression
obligations into focused tests, preserving the original negative
controls and test assertions. Redundant identical closed predicate
definitions are shared, without reducing the distinct per-function
contract floor. The 27 Python files now contain 212 documented named
functions and 3,403 distinct contracts, with no missing or duplicate
contracts and a minimum of 15. All 160 tests pass. Deal lint accepts all
26 positive sources and retains the exact DEL012 negative fixture;
annotated BasedPyright retains precisely its three deliberate findings.
Mypy, Pyflakes, full Flake8, ShellCheck for all 15 scripts, and the
library and eight report-template gates pass locally. Raw upstream
BasedPyright increases by 81 diagnostics; this is explicitly a
regression, not a measured reduction.

Refactor the sequential finite-law table renderer to share the mean and
standard-deviation column construction. Given the same 24 pooled and
192 replicate records, the old and new renderer produce all 17 output
files byte-identically. All 52 retained numerical/provenance inputs and
eight published PDFs match the R121 hashes; there were no new production
random draws. No report or source-listing input to a published book
changed. Native R83 is required to establish the new baseline; the
[R122 machine-readable audit](lint-r122.json) records the actual counts,
hashes, and validation limitations.

## R123: native R83 and shared immutable contract policies

Native R83 fully validated R122 (commit `0775549`) in 494.70 seconds,
with 160 passing tests and every mandatory gate accepted. The observed
native Python counts match the R122 local measurements. Both native
LaTeX analyzers remain clean.

| Analyzer | Native R83 | Local R123 | Required maximum | Reduction |
|---|---:|---:|---:|---:|
| Maintained Flake8 | 0 | 0 | 0 | already clean |
| Complete Flake8 | 0 | 0 | 0 | already clean |
| Ruff | 1 | 1 | 0 | 0% |
| Raw Prospector | 483 | 467 | 241 | 3.31% |
| Pylint | 151 | 134 | 75 | 11.26% |
| Coherent Prospector | 67 | 62 | supplemental | 7.46% |
| Bandit | 3 | 3 | supplemental | 0% |
| Vulture | 124 | 124 | supplemental | 0% |
| Raw upstream BasedPyright | 3,135 | 3,135 | supplemental | 0% |
| Annotated BasedPyright | 3 | 3 | 1 | 0% |

The requested 50% per-category objective is **not met**. Both Flake8
metrics remain zero. Pylint unnecessary-lambda falls from 14 to one
(92.86%); duplicate-code falls from 36 to 32. The other Pylint codes
remain unchanged. Raw Prospector still reports 405 incompatible
docstring-style observations (D203: 205; D213: 200), already exceeding
the required raw maximum of 241. The coherent profile is supplemental;
the exact raw/coherent diagnostic multiset check passes. The audited Ruff
S603 and three annotated type-checker control diagnostics remain.
Neither the user-approved raw command nor any coverage denominator,
rule configuration, or negative-control source has changed.

In 15 Python files, replace 30 closed path forwarding predicates with
direct bound methods and nine exact forwarding predicates with their
existing callable identities. Fixed path and callable bindings do not
capture file contents or Boolean results; each precondition/postcondition
performs its original check at evaluation. The one remaining
unnecessary-lambda wraps a precondition whose exposed parameter name
differs from the underlying helper; retain its keyword binding.

Consolidate nine groups of disjoint policies protecting the same
callable boundaries into typed immutable NamedTuple records with
descriptive field names and explicitly contextualized argument tuples.
The number of DealPolicy classes falls from 140 to 129. Centralize 17
fixed test infrastructure paths in conftest; independent numerical
oracles are unchanged. Preserve all lambda expressions, annotation
types, decorator order, and function bodies by inverse structural
comparison. All 211 top-level function bodies (including any nested
definitions inside them) are AST-identical; no executable numerical
algorithm changes. The 27 Python files contain 212 documented named
functions, 3,403 distinct contracts, minimum 15 and no audit violations.

Local verification: all 160 regression tests, mandatory Deal lint and
exact DEL012 negative control, strict Mypy (24 core files and three
separate entry points), upstream and corrected Deal Mypy for the core
and changed entry point, corrected defaulted type controls, full
Flake8, Pyflakes, all 15 ShellCheck checks, and library/template checks
pass. All reported local analyzer scans cover the original 27 files.
The remaining three annotated BasedPyright diagnostics are precisely
the deliberately unannotated failing fixture.

Independent parent/candidate numeric regression uses the first catalog
root 279356035, 2,000 synthetic trials, chunk 500 and a single-threaded
scheduler. Both the block and array engines separately produce
byte-identical 37-row JSON comparisons. Regenerate the three studies'
41 CSV/TeX/JSON output files from 37 directly retained pooled records
and 296 replicate records in disposable directories; all bytes agree.
The 52 retained inputs, catalog, executed-source manifest, full seed
campaign evidence and eight published PDFs remain unchanged. The
two source files used in the books' syntax-highlighted listings are
unchanged. No production experiment or report build was rerun.

See the [R123 machine-readable audit](lint-r123.json), which records
exact source and comparison hashes. Native R84 is pending; this is not
yet a newly accepted full native baseline.

## Complete AI disclosure

The source integration, version selection and staged enforcement policy were AI-assisted at the request of Anders Hellström. The analyzers provide overlapping, imperfect static evidence; no program-correctness, security, or empirical model certification follows from their results. Runtime and independent Rocq verification remain separate.

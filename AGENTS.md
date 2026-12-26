# Maintained Python/Dask/Deal development policy

**Researcher/requester:** Anders Hellström.

The maintained numerical workflow is **Python 3.13, Dask, NumPy/SciPy and Deal**. Do not restore retired native simulation, compiler-specific source or legacy proof campaigns as active implementations. Past snapshots and results are accessible through Git history, not as present-day checks.

Every named Python function, including Python/Dask entry points, test helpers, and fixtures, should carry **at least fifteen (>=15)** syntactically distinct, nonredundant, meaningful Deal decorators. For functions not yet at fifteen, **at least five (>=5)** distinct, meaningful contracts are the mandatory fallback floor. Retain existing meaningful contracts, including all those already at fifteen or more; the fallback is not permission to remove contracts or reduce coverage. The 15-contract target and the existing core-interface regression checks are retained. There is no exact quota or upper bound. Cover relevant input domains, return values, exception types, effects, frames, numerical assumptions and data integrity; more than fifteen are encouraged when justified. Do not add tautological or duplicate contracts to inflate counts. Entry points explicitly enable Deal at runtime. The static contract inventory verifies declarations, not universal validity.

Every maintained `.py` file must begin with a substantive module docstring explaining its purpose, including tests, fixtures, package entry points and import facades. Every named Python function, including nested helpers and Dask tasks, must have function-specific documentation describing its behavior, domain assumptions, side effects and failure cases where relevant. The AST-based CI gate requires a purpose header and at least six words of function documentation as an objective minimum; reviewers must still check substance, accuracy and the adequacy of explanatory comments. Do not insert filler to satisfy the syntax check.

Every Deal decorator must have an immediately preceding explanatory
`# Contract:` comment describing its actual purpose at the callable boundary,
including when a named policy predicate is used (e.g. `@deal.pre(_DEAL_POLICY_01.pre_01)`).
Explain the input restriction, return property, input/output relationship,
permitted exception, or allowed effect, including relevant bounds, fields,
and tolerances. Do not merely restate the numbered identifier. Use
`#   ` continuation lines for longer explanations. The native analysis suite
checks presence and nonempty substance at every recognized decorator;
semantic accuracy remains a reviewer responsibility.

All tracked shell scripts must pass `shellcheck --severity=warning` **before** they are run. Maintain this ordering in GitHub Actions and local tooling; an unchecked script must not be executed.

Use existing maintained standard-library, NumPy/SciPy and Dask functions rather than implementing parallel summation, random sampling, probability or matrix libraries. Keep Dask random seeds, chunk sizes, scheduler configuration, model parameters and exact source/data revisions explicit. Do not claim that random draws are independent merely because the generator takes separate seeds. Preserve reproducible numerical tables and distinguish analytical formulas, empirical data and Monte Carlo estimates.

From R83 onward, batch static-analysis remediation by root cause rather than one or two findings at a time. Target a measured net reduction of at least 50% of the last fully validated annotated BasedPyright error count per full validation cycle, rounded down for the allowed remaining count (for baseline B > 0, the next count must be at most floor(B / 2); zero must stay zero). This replaces the earlier absolute 1,000-error-per-cycle target. A new baseline is accepted only after the full mandatory validation succeeds with unchanged analyzer rules, environment, source inventory and negative controls. Track the raw upstream count separately; do not count overlapping diagnostics from other analyzers as independent errors. From R99 onward, independently target at least a 50% net reduction (round down the allowed remaining count) in each of these five reported metrics per full validation cycle: maintained-code Flake8, complete-inventory Flake8, Ruff, Prospector, and Pylint. Report actual per-analyzer counts rather than adding overlapping diagnostics or substituting one analyzer for another. For the complete Flake8 metric, incidental formatting of the two control fixtures is authorized only when the exact location-independent Python AST, all negative-control behavior, and mandatory positive/negative gates are retained. Do not delete or change the deliberate failures. A partial result that misses any of the five targets must be identified as such; it does not satisfy the complete reduction objective. Record actual reductions, missed targets and regressions; never meet a target by excluding sources, suppressing diagnostic rules, inserting unchecked casts, weakening contracts or changing the analyzer denominator. For a closed precondition that genuinely uses no call arguments, use Deal's documented short signature (an unused sole `_` parameter) for a nonzero-argument callable, or an ordinary zero-argument lambda for a zero-argument callable. Preserve full explicit signatures for argument-dependent predicates; Deal's Mypy plugin does not contextualize its short form, so do not migrate input-dependent validators to that form. Input-independent normal-return integrity checks may use `deal.post` provided lint and runtime checks continue to pass. Keep all distinct obligations and the per-function floor. Estimate removed redundant parameters separately from measured diagnostic reduction.


With the requester's explicit R105 approval, type-sensitive test assertions
may be changed to explicit conditional AssertionError guards, preserving the
exact predicate and explicit message, giving the same failure boundary even
under Python -O. Keep the existing Flake8 complexity limit and retain guards
as assertions where a safe migration would exceed it. Do not reuse production
predicates in independent regression oracles merely to quiet a checker.

The R105 supplemental Prospector coherent profile is authorized only as a
separate measured series. Retain the original raw Prospector command, strictness,
source inventory and raw counts unchanged. Apply no blank line before class
docstrings (D211) and first-line multiline summaries (D212); the separate
profile excludes only their contradictory peers D203/D213. Verify diagnostic
multiset equality after removing exactly those two pydocstyle codes from the
same-revision raw report. A mismatch fails the supplemental verification.
A retrospective filtered number is not a native measurement; the first
validated native coherent run establishes the separate baseline. Never count
the profile difference as a raw-error reduction.

Maintain the focused Deal 4.24.6 partial type stub under `typings/deal-stubs/` only for its callable-validator interface. Recheck it on upgrades. Keep the unmodified upstream BasedPyright scan alongside the annotated scan, using the same strict rules and source inventory. The added positive, negative and unresolved-input controls are mandatory. A variadic callback annotation does not establish the individual validator parameter types or prove contract correctness. Do not expand the stub by using `Any`, adding catch-all attributes or weakening unrelated APIs.

Reuse repeated closed predicates as module-local `Final[Callable[[object], bool]]` values where the full expression is independent of inputs, or checks a result that can be any object. Preserve the runtime evaluation and Deal short signature; never assign `object` to an argument-dependent numerical validator merely to eliminate unknown-type findings. The contract coverage auditor normalizes supported direct top-level Final lambda references before comparing identities, with a duplicate-control test. Retain actual Deal lint negative coverage for named predicates.

Before treating a large source transformation as a candidate reduction, parse every tracked Python source with the maintained interpreter. A BasedPyright count from malformed source is provisional and is never a validated improvement. For automated decorator extraction use Python's AST and complete source spans, not indentation-based guesses at the end of a multiline expression. Compare extracted expressions, argument binding, decorator order and function bodies against the original before accepting the batch. Keep the existing full contract and lint gates mandatory.

Run `make check`, including Python/Rocq ownership checks, Deal contract coverage, static lint with its deliberate negative control, Python/Dask tests, and the ten-analyzer static-analysis suite, including strict BasedPyright and Mypy scans. See `verification/PYTHON_STATIC_ANALYSIS.md` for the initial baseline policy and strict target. Never suppress findings wholesale to obtain a green result; resolve findings or document specific reviewed exceptions. Execution failures are errors, not clean findings. Maintain precise type annotations and typed data schemas; do not hide type defects with blanket missing-import exemptions, unreviewed casts, Any, or ignore comments. Keep both type-checker controls mandatory and resolve the recorded type baseline toward zero findings. Run the pinned Rocq 9.2 proof workflow for changes to formal proofs. No discontinued alternate-engine, retired compiler proof or native campaign steps are part of the active CI.

All Rocq source files need explanatory module headers and extensive comments for definitions, lemmas, theorems and hypotheses. Refactor proof code continuously and reuse previously checked definitions and Stdlib lemmas. No admitted proof placeholders, extra axioms or unverifiable theorem-count inflation.

Run ChkTeX and LaCheck through `make latex-analysis` as part of
`make check`. Preserve separate raw source diagnostics, tool exit
codes, positive and deliberate negative controls and the canonical
book inventory. Do not suppress warnings or mix LaTeX counts into
the existing Python static-analysis measurements; use
`make latex-analysis-strict` for the zero-finding target.
An unavailable analyzer or failed control is an execution failure.
LaTeX lint is not a substitute for a complete XeLaTeX build or proof.

All eight reports use XeLaTeX and KOMA-Script `scrbook`, narrow margins, tables of contents and explicit early AI disclosures plus full AI disclosure appendices. Include `fontspec`, `unicode-math`, `tcolorbox`, `tabularray`, `hyperref`, `bookmark`, `mathtools`, `microtype`, `scrlayer-scrpage`, `cleveref`, `amsthm`, `booktabs`, `graphicx`, `float`, `enumitem`, `scrhack`, `listings`, `natbib` and `xurl` as required. Use TikZ/PGF only when appropriate for figures. Build, inspect and regenerate all eight PDFs after report-source revisions; never claim a stale checked-in PDF contains the latest text.

Keep simulation output provenance honest. A document-only rebuild does not rerun the Dask experiment; an earlier implementation's evidence is not proof of present Python source. Publish exact Git commits, verification status and unproved statistical/model assumptions.

> **AI disclosure:** This instruction and migration were prepared with assistance from OpenAI ChatGPT/Codex. Automated checks alone are not independent human validation.

## Actionable reduction gate and computer5 runner (2026-12-22)

The requester explicitly approved applying the 50% reduction requirement
to independently measured **actionable** findings, retaining all original
raw reports, source inventories, negative controls and analyzer commands.
Use the fixed reviewed exceptions documented in
`verification/COMPUTER5_RUNNER.md` and the fail-closed comparator
`scripts/compare_lint_cycles.sh`. Do not add new exceptions without
requester approval. Do not claim a completed reduction cycle if any
actionable metric misses floor(baseline/2). Raw counts remain reported, and
a failed candidate must not automatically become a new baseline.

The requested official Actions runner is on computer5 in an isolated
Linux guest. The refactor branch's three Python workflow jobs use only
the dedicated `computer5-iq` custom label, with no PR triggers, Actions
artifact uploads, cache actions or hosted fallback. Other workflow
jobs are manual-only and use a separate specialized label, not installed
on the lint VM. No workflow should require sudo, host credentials or
privileged access for routine lint work. Never register the runner on
the hardened host itself. See the setup and public-repository risk notes
in `verification/COMPUTER5_RUNNER.md`.

## Additive module splits (requester approval 2026-12-23)

Additive, fully contracted module splits are permitted for the actionable
reduction gate. Compare both reported Python inventories with their recorded
Git commit trees; retain every original Python path and analyze every added
path. Report additions explicitly and reject absent, duplicate, or removed
paths. Do not exclude any module, change analyzer rules, or normalize the
counts by the number of files. All existing negative controls, dependency
inventories, and mandatory checks remain required.

## Individual source-bound lint review (requester approval 2026-12-23)

Only individually verified exact-runtime-type diagnostics and interface-only
Protocol/argparse Namespace diagnostics may be separately tracked after
review. Apply the same register to the accepted baseline and candidate,
with no credit for reclassification itself. The register at
`verification/reviewed-lint-findings.json` binds each approved diagnostic to
its exact Git blob, source path, native tool, rule, line and column, with a
human-readable source anchor and reason. Any changed source blob or new
diagnostic remains actionable unless individually reviewed again under the
same approved policy. Raw analyzer logs, negative controls and flags are
unchanged.

## Formal proof source ownership (2026-12-24)

All maintained formal proof sources are located under `proofs/` in
language-specific subdirectories. `proofs/rocq/` contains the canonical
shared mathematical library (`library/`), report-specific modules
(`analyses/`), the ordered manifest and the specialized FormalML,
MathComp and QBS Rocq developments. Keep theorem reuse and the canonical
dependency order intact. `proofs/lean/` and `proofs/isabelle/` are
reserved locations; they do not change the requirement for Rocq-checked
formal results or reactivate retired toolchains. The Python and XeLaTeX
shared libraries remain under `library/`. Preserve historical proof and
numerical evidence; use the relocation map for earlier source paths.


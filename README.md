# Composite IQ: Checked Claims

**Author/researcher:** Anders Hellström.

> **AI DISCLOSURE:** OpenAI ChatGPT/Codex and collaborating AI systems have substantially assisted with the mathematical analyses, program development, formalization, simulation reporting, editing, and repository maintenance. Automated checks do not constitute independent human review.

This repository examines composite IQ scores, multiple-test admissions, sequential conditional means, and IQ score discrepancies under explicitly stated statistical models. **The maintained computational stack is Python, Dask, NumPy/SciPy, and Deal. Rocq is used for separately scoped mathematical proofs.** The former discontinued alternate-engine simulation and verification implementation has been removed from the current tree; its historical revisions remain accessible through Git history. No retired proof run is evidence that current Python is formally verified.

## Formal proof sources

All formal sources and proof registers are organized in
[`proofs/`](proofs/README.md). [Rocq](proofs/rocq/README.md) contains the
canonical shared library, the four report-specific module collections,
and the FormalML, MathComp and QBS Rocq developments. The
[Lean](proofs/lean/README.md) and [Isabelle](proofs/isabelle/README.md)
directories are reserved; neither is used as evidence of formal verification.
The [R88 baseline](verification/R88_ACCEPTED_BASELINE.md) is independently
validated; the source relocation preserves proof bytes and does not claim a
fresh kernel replay.

## Eight reports

The fourth analysis has an executed new-seed production Dask campaign (400 million synthetic rows). Historical computer10 validation passed Deal contract coverage, static lint, 122 tests, and the [45-module Rocq 9.3.0 verification](proofs/rocq/README.md#computer10-canonical-kernel-verification--november-26-2026). This does not assert complete continuous-probability formalization or verification of future source revisions.

| Analysis | Mathematical report | Simulation methods and results |
|---|---|---|
| Hoeflin/Ferguson: combining IQ scores | [PDF](analyses/hoeflin-ferguson/output/pdf/composite_iq_analysis.pdf) / [XeLaTeX](analyses/hoeflin-ferguson/composite_iq_analysis.tex) | [PDF](analyses/hoeflin-ferguson/output/pdf/hoeflin_simulations.pdf) / [XeLaTeX](analyses/hoeflin-ferguson/hoeflin_simulations.tex) |
| Towers: multiple-test admissions | [PDF](analyses/towers-multiple-test-admissions/output/pdf/towers_admissions_analysis.pdf) / [XeLaTeX](analyses/towers-multiple-test-admissions/towers_admissions_analysis.tex) | [PDF](analyses/towers-multiple-test-admissions/output/pdf/towers_simulations.pdf) / [XeLaTeX](analyses/towers-multiple-test-admissions/towers_simulations.tex) |
| Sequential conditional means | [PDF](analyses/sequential-conditional-means/output/pdf/sequential_conditional_means.pdf) / [XeLaTeX](analyses/sequential-conditional-means/sequential_conditional_means.tex) | [PDF](analyses/sequential-conditional-means/output/pdf/sequential_simulations.pdf) / [XeLaTeX](analyses/sequential-conditional-means/sequential_simulations.tex) |
| IQ test differences: independent people and correlated tests | [PDF](analyses/iq-test-differences/output/pdf/iq_test_differences.pdf) / [XeLaTeX](analyses/iq-test-differences/iq_test_differences.tex) | [PDF](analyses/iq-test-differences/output/pdf/iq_difference_simulations.pdf) / [XeLaTeX](analyses/iq-test-differences/iq_difference_simulations.tex) |

**Publication status (December 21, 2026):** At R117 all eight books were rebuilt from newly executed numerical campaigns. The [campaign record](reporting/benchmarks/reseed-20261221.json) links the actual simulation manifests, generated inputs and original PDF hashes. R118 regenerated the four simulation books for the updated source listings without resampling or changing any recorded numerical input; see the [document-only rebuild record](reporting/benchmarks/r118-lint-document-rebuild.json) and [lint audit](verification/lint-r118.json).

## Python/Dask/Deal workflow

**Executed new-seed campaign (December 21, 2026):** The first eight catalog roots generated **40 million synthetic observations per case** across 37 cases in the three-study campaign (3,303 Dask tasks), and 40 million rows per scenario across ten IQ-difference scenarios. All implementation diagnostics passed. See [the main run manifest](reporting/run.json), [the separate IQ manifest](analyses/iq-test-differences/simulation-data/summary.json), and [execution and build evidence](reporting/benchmarks/reseed-20261221.json). The original November campaign remains archived separately. These are model-dependent simulations, not empirical psychometric validation.

The shared engine [`reporting/simulate.py`](reporting/simulate.py) constructs seeded, chunked Dask task graphs for all three studies. The optimized [`reporting/block_simulations.py`](reporting/block_simulations.py) aggregates centered moments and event counts within Dask worker-local blocks to reduce task scheduling and memory transfer. Its default is **8 × 5 million samples per case**, compared with the previous **4 × 1 million** baseline. The executed experiment and any associated PDFs are identified by the committed `reporting/run.json`; a change of default alone is not evidence of a newly completed run. See the [scaled-run instructions](reporting/README.md) and run `python -m reporting.simulate --plan` before allocating memory. [`reporting/assets.py`](reporting/assets.py) writes numerical tables, scalar plotting data and structured summaries; [`reporting/provenance.py`](reporting/provenance.py) records content hashes. [`library/python/`](library/python/) owns shared numerical/statistical helpers. Independent model calculations use established NumPy/SciPy operations rather than bespoke probability integrations. The simulation-data directories retain the actual recorded Python/Dask results. The original numerical campaign is not silently rerun by documentation edits.

**Random seed policy (December 19, 2026):** Both simulation entry points now use the ordered 100 roots supplied by Anders Hellström in [`random_seeds.txt`](random_seeds.txt). The default remains eight replicates, selecting the first eight file entries; `--replicates 100` opts into all roots (500 million samples per case at the default per-replicate budget). Each new run records the selected roots, seed-file SHA-256, and deterministic substream derivation. The December 21 production campaign uses the first eight roots and replaces the active JSON, CSV, TeX tables and PDFs together. Historical manifests are retained byte-for-byte in the benchmark archive and original data remain in Git history.

Using Python 3.13 and the requirements file. For Debian 13, install the
additional source-review tools first: `sudo apt install shellcheck chktex lacheck`.
The full check now also runs both LaTeX analyzers, retaining their findings
separately from the Python baseline. See the
[LaTeX static-analysis policy](verification/LATEX_STATIC_ANALYSIS.md).

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
make check PYTHON=.venv/bin/python
make simulations PYTHON=.venv/bin/python
make report-books PYTHON=.venv/bin/python
```

The simulation command executes a **new** Monte Carlo campaign and rewrites its recorded assets; document-only builds reuse already recorded Dask data. XeLaTeX/KOMA-Script and Poppler are required for document production. See [the reporting guide](reporting/README.md) and each analysis README for details.

## Contracts, proofs and scope

Every maintained Python file starts with a purpose-explaining module docstring and every named function (including nested helpers, tests and Dask tasks) must have meaningful function-specific documentation. The AST coverage audit rejects missing or trivially short docstrings. All tracked shell scripts are ShellChecked before execution. Every maintained named Python function, including Python/Dask implementations, tests and fixtures, targets **at least 15 distinct, meaningful Deal decorators**. Functions not yet at 15 must have **at least 5**; existing meaningful contracts are retained, and the selected core interfaces continue to require 15. The contract-coverage checker enforces the five-contract floor separately for every named function and reports progress toward the 15-contract target. Every Deal decorator must also have an explanatory preceding `# Contract:` comment. Deal checks, static lint and property tests verify selected code properties, not the statistical validity of the underlying model or the numerical correctness of unverified external libraries. The [Rocq corpus](proofs/rocq/README.md) checks explicitly stated finite and algebraic theorems under their premises, not a general Gaussian sampling law, numerical error certificate, or empirically observed human IQ distribution.

The mathematical reports distinguish deductions from model assumptions and observed simulation results. In particular, simulations do not prove a one-in-a-million empirical tail probability, admissions fractions in a real organization, independent test administrations, or a real-world latent-ability model.

## Provenance and disclosure

Historical discontinued alternate-engine files, old verification campaigns and experimental comparisons were removed from the **active tree** as part of the Python/Dask transition. Git history preserves the earlier source revisions and their methodological context; those outputs must not be attributed to the current Python/Dask implementation. New numerical results require a fresh explicit Dask run with recorded configuration and model assumptions. No participant data were collected for the model simulations.

**Full AI disclosure:** The requesting researcher Anders Hellström defined the questions and priorities. OpenAI ChatGPT/Codex and AI-assisted workflows contributed textual and mathematical drafts, Python/Dask source, Deal contracts, Rocq proof scripts, report structure, verification procedures, documentation and repository edits. Automated mathematics and CI apply only to their exact statements and checked revisions. Independent human peer review, empirical psychometric validation, guaranteed PRNG independence and complete per-line human/AI authorship are not claimed. The report PDFs contain their own AI disclosure appendices. Repository licensing applies to original materials subject to third-party rights.

The intended GitHub **About** description and revised repository topics are specified in [the repository profile target](.github/REPOSITORY_PROFILE.md). GitHub's live sidebar metadata must be updated through a repository administration interface; editing a tracked file does not change those settings.

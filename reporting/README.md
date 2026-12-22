# Python/Dask simulation and XeLaTeX report pipeline

**Author/researcher:** Anders Hellström.

> **AI disclosure:** This numerical/reporting code and the accompanying source and documentation received substantial AI assistance. Results are model-based computations, not independent empirical psychometric validation.

The active pipeline is Python/Dask/NumPy/SciPy with Deal contracts. All four analysis projects have a mathematical report and a separate Python/Dask simulation-methods/results report. The former native simulation path is no longer shipped. Older proof, runtime and publication snapshots remain recoverable in Git history but are not current-source evidence.

- `simulate.py`: one shared Dask graph for reference calculations, block tasks, seeded replicates, pooling, output generation and optional PDFs. The default is the block-summary engine; `--engine arrays` retains the older Dask Array implementation as a cross-check for up to one million samples per replicate.
- `block_simulations.py`: vectorized, worker-local NumPy normal draws inside Dask delayed blocks. Every block evaluates all coupled rules/counts, transmits only small sufficient statistics, and combines centered variances with the parallel Chan merge. This avoids shipping full sample matrices across worker boundaries.
- `assets.py`: reproducible numerical tables and CSV/TeX plot data. Report displays round values; the underlying records retain numerical precision.
- `provenance.py`: SHA-256 and JSON source/output manifests.
- `rebuild_proofs.py`: document-only XeLaTeX/KOMA-Script rebuild for eight books from current recorded Dask assets, without generating fresh random draws.
- `../library/latex/report_style.tex` and `../library/latex/simulation_style.tex`: canonical shared book typography and title pages. The `reporting/*_style.tex` files and `reporting/ai_disclosure.tex` are compatibility aliases only. The canonical full AI-use disclosure lives in `library/latex/ai_disclosure.tex` and is included once per report through `\ProjectReportAIAppendix`. Shared mathematical proof inputs remain here.

## Ordered random.org seed catalog

Both Dask engines use the first requested number of root values from the
repository's [`random_seeds.txt`](../random_seeds.txt) in row-major, file order.
The canonical parser in `library/python/numeric.py` rejects a malformed
header, wrong count, duplicates, nondecimal values and values incompatible
with the largest uint32 model offset. It captures the SHA-256 of exactly
the bytes parsed; there is no runtime request to random.org. The supplied
file contains 100 distinct roots. The default is still eight replicates,
40 million samples per case at five million per replicate. The shared CLI
accepts 1–100 replicas; the full pool is opt-in:

```bash
python -m reporting.simulate --plan --replicates 100
```

At the default trial count this plans 500 million samples per case
(12.5 times the default campaign). Review graph size and available resources
before execution; only remove `--plan` when ready to replace generated
simulation assets. The same root prefix is used for both graph engines.
Existing model-specific offsets (Towers +1000, Sequential +2000+100*r)
and block-index/SeedSequence tags are retained; changing the catalog
changes the realized samples, not the analytical laws. Distinct roots
and derived seeds do not establish statistical independence.

New plans and manifests expose `config.seeds`, `config.seed_source` and
`config.seed_derivation`. The final source inventory includes the seed
file hash and checks it against the initial snapshot. The December 21 production run now binds the active
`reporting/run.json`, generated tables and PDFs to the new catalog.
The November manifest remains byte-identical in the
[historical archive](benchmarks/historical-20261116/run.json).

## Scaled runs and memory model

The prior baseline run used four seeds × 1,000,000 samples per seed (4,000,000 per case), 50,000-row chunks, and 31,254 tasks. The optimized **default configuration** specifies **eight seeds × 5,000,000 samples per seed = 40,000,000 per case** with 500,000-row blocks; its no-execution task graph has **3,303 tasks**. This is 10× the baseline sample budget with about 89% fewer Dask scheduling tasks. The active executed sample count, engine, seed set and output hashes are recorded in **`reporting/run.json`**, and its six PDFs must be read alongside that manifest and the document-build evidence. The fourth study has a specialized campaign and separate evidence. A source default alone does not certify that samples were drawn.

### Measured campaign with new seeds (December 21, 2026)

The two production campaigns executed with Python 3.13.5, NumPy 2.5.4,
SciPy 1.18.1, Dask 2026.8.0 and Deal 4.24.6. The ordered root prefix
was 279356035, 238969418, 591556508, 956554283, 276455876, 941625465,
287950918, and 669225339. All 37 shared-study cases passed their
implementation diagnostics; all ten IQ-difference scenarios also passed.
The shared-study graph executed 1.48 billion case observations with two
Dask processes; the IQ graph executed 400 million scenario rows with four
threads. These are not 1.88 billion independent experiments because
shared draws couple many cases. All eight XeLaTeX books were rebuilt
from these newly generated assets, without changing the statistical
models or selecting roots based on results. Execution times, source and
artifact hashes are recorded in [the campaign evidence](benchmarks/reseed-20261221.json). The later
[R120 document-only rebuild](benchmarks/r120-lint-document-rebuild.json)
records the current PDF hashes and one reversible typesetting-only text
change; the executed campaign evidence and its source digests remain
historical, not a claim that the refactored Python was rerun. The subsequent
[R121 document-only rebuild](benchmarks/r121-lint-document-rebuild.json)
retains those numerical assets and records the refreshed current IQ
source listing, citation typesetting, and small exact-output regression.

### Historical measured 40-million-sample run (November 16, 2026)

The November scaled campaign was **executed**, not merely planned: the
[archived original run manifest](benchmarks/historical-20261116/run.json) records eight seeds, five million observations per seed, 500,000-row blocks, the Dask delayed block engine and **3,303 graph tasks**. Each of the 37 coupled reported cases has **40 million pooled simulated observations**. The workflow completed successfully; the three model-specific generated CSVs and all replicate summaries were checked before committing the replacement assets.

GNU `/usr/bin/time -v` measured **35.51 seconds wall time** and **192% CPU utilization** on the GitHub runner with two Dask multiprocessing workers, with 59.90 user CPU seconds, 8.51 system CPU seconds, and maximum reported resident set size **241,104 KiB (about 235.5 MiB)**. The RSS measurement is not a sum of simultaneous worker peaks, nor is this a controlled speedup benchmark against the earlier Dask Array graph. Measured logs and the execution plan are preserved at [`reporting/benchmarks/40m-resource-usage.txt`](benchmarks/40m-resource-usage.txt) and [`reporting/benchmarks/40m-plan.json`](benchmarks/40m-plan.json). The previous graph used 31,254 tasks for four million pooled samples per case; this refactor executes ten times the samples with about **89.4% fewer scheduler tasks**.

The default block engine performs random generation and per-case vectorized calculations *inside* independent Dask delayed tasks. It keeps finite score matrices local to individual workers (especially the sequential study), then sends only means, centered sums of squares, tail counts, and MSE sums to reduction tasks. The centered parallel-variance identity preserves between-block and between-replicate variation. All cases for a block reuse shared random draws, so cross-case comparisons remain dependent. Block-indexed NumPy SeedSequence streams make the result independent of worker completion order; **changing the block size, worker engine, or NumPy version changes the seeded realization**, and the resulting output is not identical to older Dask Array runs.

The largest sequential block at default settings creates roughly **96 MB of raw Gaussian inputs** (the 13-column population matrix, 10-column future matrix, and one latent column), plus working arrays and Python/Dask overhead. This is **not a peak-memory bound**: plan memory for multiple concurrent blocks, Dask worker processes, intermediate arrays, and report generation. The `distributed` scheduler supports per-worker memory limits, spill-to-disk, a dashboard and performance-report capture. For large runs on shared hardware, measure peak RSS, wall time and spill behavior before increasing workers or block size.

```sh
python -m pip install -r requirements-dev.txt
make check
# Construct the actual lazy DAG; display task count and memory inputs without execution.
python -m reporting.simulate --plan
# Actual scaled default: 40 million observations per case (8 × 5 million).
python -m reporting.simulate --workers 4 --pdf
# Higher-precision example: 160 million per case; requires sufficient RAM/time.
python -m reporting.simulate --trials 20000000 --chunk 500000 \
    --replicates 8 --workers 4 --scheduler distributed \
    --memory-limit 2GiB --dashboard-address :8787 \
    --performance-report dask-performance.html --pdf
# Rebuild documents from recorded numerical assets, WITHOUT drawing new samples.
python -m reporting.rebuild_proofs
```

For a one-in-a-million event, 40 million Bernoulli trials have **40 expected exceedances** and about **16% Poisson relative standard deviation**; 160 million have 160 expected exceedances, approximately **8%**. The draws remain pseudorandom, and larger counts do not validate the assumed model. Reported tail probabilities still need uncertainty intervals.

A new simulation command **reruns** Monte Carlo experiments and **overwrites** generated assets and the provenance manifest. The document-only rebuild does not. Treat the committed manifest as the authoritative record of the most recent published numerical campaign, not the source defaults; ensure data and report PDFs are reviewed and committed together. The CLI enforces at most 1,024 blocks per replicate and bounds individual worker chunks, preventing silent million-task graphs. The `--plan` switch is suitable for inspecting large hypothetical configurations without allocating their sample arrays.

Reproducibility depends on `requirements-dev.txt`, hypotheses, seeds, block layout, NumPy/Scipy/Dask versions, scheduler selection and `reporting/run.json`. Dask's guidance is to use blocks large enough to amortize per-task scheduling overhead, while retaining multiple blocks per worker and respecting RAM capacity: https://docs.dask.org/en/stable/array-chunks.html and https://docs.dask.org/en/stable/best-practices.html.

The six books explain their Gaussian assumptions, confidence-interval interpretation, finite-sample dependence, numerical method boundaries and limitations of using synthetic simulation to infer human IQ-test statistics. Deal checks and Rocq proofs establish separate, specifically scoped properties; neither constitutes a proof of numerical library internals, random generator independence or psychometric model validity.

**Derived-report correction (2026-11-30):** The Hoeflin pooled rare-count range was corrected from 0–0 to 40–49 using unchanged retained CSV and JSON evidence. See [correction and historical provenance](../analyses/hoeflin-ferguson/RARE_COUNT_CORRECTION_20261130.md). The [archived original execution manifest](benchmarks/historical-20261116/run.json) remains unchanged; the document-only revision manifest identified corrected derived inputs and rebuilt PDFs. No new random draws are implied.

**Formatting-only derivation (R115, 2026-12-21):** At Anders Hellström's
request, all 19 retained longtable fragments from the original three-study
Dask campaign explicitly terminate the three standalone header/footer controls
with TeX endline comments. The 57 inserted percent signs are the only changes
to those retained fragments. Every original fragment's SHA-256 agrees with the
[archived original manifest](benchmarks/historical-20261116/run.json). The [reversible derivation record](formatting-derivation-r115.json)
identifies the original and revised byte counts and hashes and the precise
insertions. The shared `write_table` producer now emits the same format.
The archived run manifest remains byte-identical and authoritative for the original
execution; the derived fragment hashes identify the later document-only
formatting. No experiment, input seed, recorded cell, CSV or JSON numerical
summary was changed or rerun. The December 21 fresh run hashes its newly generated files rather than update
this historical derivation record.

**Full AI disclosure:** AI systems contributed formulas, algorithms, source design, Deal contract specifications, Rocq proofs, mathematical prose, numerical presentation and document revisions. Recorded CI is automated rather than independent human review. No experimental participants or empirical IQ-validation study were involved, and no retired compiler proof campaign is attributed to the current Python code.

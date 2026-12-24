# IQ test differences: fourth analysis

**Author/researcher/requester:** Anders Hellström.

**AI disclosure:** This work was drafted using ChatGPT (GPT-6.2). No human participant data or independent peer review is claimed. The new-seed Dask/Deal campaign passed on December 21, 2026; historical computer10 campaigns also passed at the source revisions identified below; all 45 canonical algebraic Rocq modules compiled successfully on computer10; the separate continuous-probability proof obligations remain open. The common report disclosure also describes the broader project; its historical tool and execution statements do not constitute evidence for this new analysis.

- [Mathematical report (XeLaTeX)](iq_test_differences.tex) / [PDF](output/pdf/iq_test_differences.pdf)
- [Simulation report (XeLaTeX)](iq_difference_simulations.tex) / [PDF](output/pdf/iq_difference_simulations.pdf)
- [Dask/Deal block experiment](simulate.py)
- [Rocq proof register](../../proofs/rocq/analyses/iq-test-differences/README.md)

Source revisions: [IQ-test-differences](https://github.com/AndersH3/IQ-test-differences/tree/a5590de96de6c6e66e9eaa278e44b33e2e2d14c5) and [Simulation2](https://github.com/AndersH3/Simulation2/tree/6577b79297b4e6be2577732a2d97138c86678a95). The first supplies joint-normal order statistics, mixtures and conditioning; the second distinguishes independent-person and correlated-test absolute discrepancies. No original repository is modified.

From the repository root install the shared requirements. Run the canonical contract audit, then from this directory run `make smoke`, `make data`, and `make pdf` in that order. The full design is 40 million rows per scenario, ten scenarios (400 million rows overall); the smoke run now writes to output/smoke rather than overwriting production results. JSON retains replicate means and versions. Do not publish smoke output as a full run. Both PDFs were rebuilt for the December 21 new-seed campaign. Historical computer10 results were committed at b051165 and fc52239. The initial report is narrower than the upstream 38-page book: unequal scales, selection, quantiles and range second moments now have written derivations; detailed psychometric literature and additional numerical experiments still need expansion. The current Rocq proof file contains 18 kernel-accepted algebraic scripts, including reuse of existing finite-sum and pooled-variance lemmas. Continuous probability obligations remain open.

The eight-book workflow now executes the full discrepancy campaign for the new simulation book, stages its three generated assets with the PDF, and publishes them together on successful branch builds. The Python workflow independently executes a smaller smoke run. No GitHub Actions success is asserted; the December 21 production evidence comes from a direct execution using the repository-pinned runtime.

### Random seed configuration (December 19, 2026)

New executions take the first requested roots from
[`random_seeds.txt`](../../random_seeds.txt). The eight-replicate default is unchanged;
`--replicates` accepts 2–100. The former single date-derived root is replaced by
a separate catalog root per replicate. Each worker's PCG64 seed is the first
uint64 state word from NumPy `SeedSequence((root, 1004, scenario_index, block_index))`
with zero-based scenario and block indices. Thus changing replicate count
does not renumber previously selected streams. New `summary.json` records the
ordered `seeds` list, catalog path/digest, seed derivation and parser digest.
The December 21 full campaign generated 40 million rows per scenario with the
first eight roots, passed all ten diagnostics, and updated the
[active summary](simulation-data/summary.json) and simulation PDF together.
The original single-root summary is [archived](../../reporting/benchmarks/historical-iq-20261126-summary.json). Use an isolated output directory for a smoke run:

```bash
PYTHONPATH=../.. python simulate.py --rows-per-replicate 100000 \
  --replicates 2 --block 50000 --workers 2 --output-dir output/seed-smoke
```

The historical [offline-validation summary](offline-validation/summary.json) records an actual 400-million-observation numerical-kernel run of the centered-moment implementation. All ten scenario diagnostics passed, 1,600 block predicates were evaluated successfully, and ten deliberately invalid inputs were rejected by preconditions. This is a standard-library thread-pool run of extracted function bodies, not execution of Dask or Deal. The two shared reducer bodies match the repository source. The actual Dask campaign still writes to its own `simulation-data` directory. The numerical evidence is revision-bound by hashes.

### Computer10 validation, November 26, 2026

The uploaded terminal transcript for `f8733eb827e91756696312fcb4bdbf61cfce32e1` records a successful full Dask/Deal run (10/10 scenarios, 400 million rows, wall clock 25.06 s), 122 passing tests, all 139 named functions meeting the minimum 15-contract floor (2,217 declarations), successful source/template/documentation audits, and both PDF builds. The static linter reported two DEL021 diagnostics for division by positive constants; Rocq 9.3.0 stopped at the square-integrand application in `iq_range_pair_square_bound`. The subsequent patch uses NumPy division and explicitly instantiates the library lemma. The repeat run below confirms the Python fixes and the explicit finite-sum proof application. The small smoke-run datasets for the other three analyses were restored to their pre-smoke versions. No historical production evidence was intentionally discarded.

The repeat validation at `6f167731968e9eca8c9c755dbf18eb0a7dd21629` passed the repository contract floor (139/139 functions, 2,217 contracts), static Deal lint (zero unexpected diagnostics and the expected negative-control failure), all 122 tests, and the full 400-million-row Dask campaign (25.49 s wall clock, 24.622 s recorded campaign time). All ten scenarios reproduced their earlier numerical results. The [production summary](simulation-data/summary.json) at `b0511656a43f9af1f195dea73800b39a8869b030` binds these results to the corrected Python source SHA-256 `acf0c7ca7e760717c189e43793de97806b2d95953ab1031bd6297355e55ed17e`. Rocq accepted the finite-sum proof and stopped at the heterogeneous-variance square positivity tactic; the subsequent run below confirms the proof corrections.

At `799af85da583075b6ed94179a5483e2180267739`, the third computer10 run passed ShellCheck, the documentation audit and all 45 canonical Rocq modules, including all 16 IQ algebra proofs. Both Python source hashes matched the full production summary. The simulation PDF was rebuilt and pushed at `fc5223975ce1e50048773a8cd91c52cd36445bd1`. Dedicated continuous-probability modules are not included in that compile script. No simulation rerun is needed for this documentation-only update. Rebuild the two books to incorporate the verified algebraic milestone.

### Follow-up probability and numerical refactoring

The published verified baseline is `8d2f76afb5fbbae250eb4d21c893d5e2cc4bda8d`. New candidate MathComp proofs cover centered normal density translation, the prior/likelihood residual factorization, and the normalized observation marginal by convolution. FormalML gains an almost-sure transfer theorem and corrects positional applications against the pinned upstream library. Two weighted-mixture Jensen certificates are appended to the canonical IQ algebra module. All new proof scripts require compilation; density factorization alone is not yet a proof of independence. The simulation reuses the shared provenance helpers, isolates smoke output, accepts the rounded lower equicorrelation endpoint, and guards the near-zero conditional scale. The old production JSON and PDFs remain unchanged until the new source is executed and the reports rebuilt. Do not attribute their recorded hashes to the modified implementation.

### Follow-up computer10 verification

At `0b22b3f64c6429d04071b5c5f56028e86a3b8301`, all 45 canonical Rocq modules and both new weighted-mixture certificates passed (18 IQ algebra scripts, 3,699 registered scripts overall). Deal coverage remained 139/139 functions with 2,217 decorators; static lint and 122 tests passed. The isolated smoke run did not alter production assets; the full refactored Dask campaign exited zero in 25.76 s wall clock, 379% CPU and 421,100 KiB maximum RSS. Both books rebuilt locally. Exact new campaign hashes and generated assets await publication; the separate probability-library proofs have not been compiled in this environment. See the [validation record](../../proofs/rocq/CONTINUATION_20261126.md) and [isolated library environment](../../proofs/rocq/PROBABILITY_LIBRARY_VALIDATION.md).

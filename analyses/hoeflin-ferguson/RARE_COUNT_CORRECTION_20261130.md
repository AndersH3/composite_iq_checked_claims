## Hoeflin derived-report correction (2026-11-30)

**AI disclosure:** AI-assisted audit and source correction, requested by Anders Hellström. Execution and PDF layout validation are separate.

The retained pooled `count_rare` values in `moments.csv` and `summary.json` agree: n=1: 40; n=2: 42; n=3: 41; n=4: 42; n=5: 43; n=10: 48; n=100: 49; n=1000: 43. Their minimum and maximum are 40 and 49. The prior writer left the Hoeflin extrema at their initialization of zero; this incorrectly affected the discussion and two display macros. The generator now computes the range across the pooled sizes. The two derived TeX files are corrected directly from the unchanged retained evidence; no Monte Carlo draws were rerun. The original campaign manifest (now archived at [the November run manifest](../../reporting/benchmarks/historical-20261116/run.json)) remains unchanged and records the original execution and original generated-output hashes, including the erroneous historical TeX files. Those two historical output hashes intentionally differ from the corrected files. A document-only rebuild records the current input/output hashes without relabeling the campaign. Historical pre-correction source revision: `1f14ac0d9c5799070575abb48f90f6f371a6d1e9`.

| Original campaign path | SHA-256 recorded by campaign |
| --- | --- |
| `analyses/hoeflin-ferguson/simulation-data/macros.tex` | `741c606bbb6aa15fef14de6996e3374ff108505464a4390ee6440fc6f0e7f489` |
| `analyses/hoeflin-ferguson/simulation-data/moments.csv` | `51356e3542bd9bf45b78fdf0b3293dc5e2bfcbf3f91b353f01fd1501f8bbb3ef` |
| `analyses/hoeflin-ferguson/simulation-data/results-discussion.tex` | `98693563fe01f95208290fceda459a8cf8f2a8400891e2cd1ec7f3ebff28b044` |
| `analyses/hoeflin-ferguson/simulation-data/summary.json` | `837ca47ee98b2f5e9c00e1745c17794b5c586eaec89f26a72165bd772b4aa0c0` |

The new regression rebuilds the affected files from retained JSON in an isolated temporary directory and independently checks the CSV counts. This describes only the November correction. The December 21 fresh run supersedes its numerical values; the active generated discussion and PDF now reflect that new campaign. No claim of empirical psychometric validation or independent human review.

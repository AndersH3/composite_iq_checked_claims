# LaTeX static-analysis policy

**Researcher/requester:** Anders Hellström.

> **AI disclosure:** OpenAI ChatGPT/Codex assisted with the validation
> design, source integration, test construction, and documentation.

## Commands and source inventory

Install the native Debian 13 packages, without changing the Python or
Rocq environments:

```sh
sudo apt update
sudo apt install shellcheck chktex lacheck
make latex-analysis
make latex-analysis-strict
```

Both Make targets first ShellCheck the tracked shell scripts and audit
the eight-book shared template. The baseline target is also part of
`make check`, and the computer10 revision-validation archive contains
the separate `latex-analysis-rREVISION/` directory. The independent
GitHub Actions workflow uploads native reports without rebuilding or
publishing PDFs or rerunning simulations.

- **ChkTeX** enumerates every Git-tracked `.tex`, `.sty`, and `.cls`
  file, including shared templates, compatibility aliases, and recorded
  numerical-table fragments. Analyze each source once, without input
  recursion, including the preamble. Keep the tool's native global
  rules, disable per-line suppressions, and isolate personal rc settings.
  The initial inventory is 58 files.
- **LaCheck** checks the eight root documents listed in
  `library/latex/books.txt`, each from its actual analysis directory
  so relative input paths resolve as in the book build. It follows
  recognized inputs and can repeat diagnostics in a shared input for
  different books. The number is the raw observation count, not a
  deduplicated error count. LaCheck cannot reliably expand every modern
  macro or verbatim-like environment; ChkTeX's standalone source
  inventory complements this limitation.
- Neither analyzer is a compiler or a proof checker. Keep the existing
  XeLaTeX/KOMA structural, build, reference, and Rocq verification gates.

Each invocation has a 60-second timeout and separately preserved stdout
and stderr. The harness records the exact revision and dirty status,
source inventory, tool paths and hashes, package versions when
available, a status table, and a summary. All raw output is kept under a
fresh `run-XXXXXXXX/` directory in `.latex-analysis-results/` (override
with `LATEX_ANALYSIS_OUTPUT`). The text file `latest-run.txt` identifies
the most recent directory. Counts are location-bearing ChkTeX v0 and
LaCheck records; include traces, tool banners, and negative controls
are not included in the source totals.

Each tool must accept the clean control and report at least one
location-bearing diagnostic on the deliberately incorrect ellipsis/
reference control. The controls are generated only in the diagnostic
directory. This also detects a broken output parser or a tool that
returns success without examining text. ChkTeX exits 2 or 3 for
warnings/errors on recent versions. LaCheck may return zero despite
diagnostics, so exit status alone is insufficient. The version,
exit codes, and unfiltered raw lines remain visible.

Baseline mode records existing findings; strict mode exits 1 if any
source finding remains. Both exit nonzero for unavailable executables,
operational errors, or unexpected control results. A missing LaCheck
input reported with a file and line is retained as a diagnostic; review
whether this is a missing dependency or a limitation of its macro
parser. A failed invocation, including timeout, is never a clean run.
Warnings are not silently excluded because they occur in generated
sources, shared files, or sophisticated macros. Do not edit recorded
numerical values merely to reduce diagnostic counts; use the producing
code for genuine generation defects.

## Initial measurement

R112 adds the independent measurement to the R74-confirmed Python
baseline. Native ChkTeX/LaCheck binaries were not available in the local
AI execution environment and Debian package retrieval failed; no
native LaTeX diagnostic totals are claimed for R112. Establish the
first native measurement on computer10 in R75, preserve the raw
archive, and only then compare future ChkTeX and LaCheck counts.
Continue to report the original Python series independently.

Local harness verification used exact Git-blob copies of all 58
tracked TeX sources and the eight-book manifest. Native ShellCheck
0.12.0 accepted all 15 tracked shell scripts, including the new
harness. The template structure audit accepted all eight books.
Separate disposable mock executables tested both clean and
finding-bearing baseline/strict runs, ChkTeX operational failures
(including a nonzero finding status with no diagnostic), LaCheck
zero-status stderr failures, a negative-control miss, and missing
executables. All expected exit codes and 58/8 source invocation
counts held. These are orchestration tests, not native LaTeX lint
measurements. The existing retired-source audit's early grep exit
was replaced with find's own first-match termination, avoiding a
ShellCheck 0.12 pipefail race without weakening the rejection gate.

## R75 native measurement and R113 typography batch

Computer10 R75 validated clean source commit
`94472be2468e16217c45243349024865ac4dfec5` with exit status zero.
The archive `python-analysis-r75.tar.gz` has SHA-256
`d57020176aa5a44f5a15381effcfaf3fb59ef8305e7842fba6d44bb93e1dd938`.
The full check elapsed 491.90 seconds, peak RSS 902928 KiB, no swaps.

| Native tool (Debian package) | Source invocations | Raw findings | Execution errors | Next 50% maximum |
| --- | ---: | ---: | ---: | ---: |
| ChkTeX 1.7.9-1 | 58 | 692 | 0 | 346 |
| LaCheck 1.26-17.1 | 8 | 158 | 0 | 79 |

Clean control: zero for both tools. Deliberate negative control:
four ChkTeX and two LaCheck diagnostics. Native inventory, rules,
raw streams and status tables are retained in the R75 archive.

R113 targets the following R75 ChkTeX locations across 24 exact
Git-tracked source files, using ordinary TeX typography rather than
analyzer suppressions:

| ChkTeX code | R75 observations | Locations targeted |
| --- | ---: | ---: |
| 2 (nonbreaking reference spaces) | 224 | 205 |
| 24 (label adjacency) | 123 | 123 |
| 1 (control-word whitespace) | 103 | 46 |
| 13 (sentence spacing) | 11 | 7 |
| All other codes | 231 | 0 |
| Total | 692 | 381 |

Nonbreaking spaces are placed before actual in-sentence references
and citations; sentence, cell and display starts are excluded.
Attach labels to their preceding caption, heading, theorem or label
without intervening newline. Explicitly terminate standalone control
words with TeX endline comments where appropriate. Restore standard
sentence spacing after uppercase abbreviations with `\@`.
The inverse edit manifest reconstructs all original source bytes and
the reference, label and citation key sequence is unchanged.
Recorded simulation data, mathematical expressions, proof and Python
sources, analyzer configuration and source inventory are unmodified.

The 381 targeted locations represent 55.06% of the R75 ChkTeX total.
The corresponding residual of 311 is a projection, not a native
measurement. In the raw LaCheck report, 115 of 121 reference-space
observations are on the targeted locations/lines; the potential
reference-space reduction alone would exceed half of the original
158 findings if all are resolved without new findings. This is a
diagnostic-driven estimate, not an independent LaCheck run. Native
executables remain unavailable locally. R76 must measure both tools
with their original rules, inventory and controls. Generated data
and warnings requiring further semantic review are left intact.

### Rebuilt eight books

Both the original and revised sources, together with their exact
Git-verified build dependencies, were compiled locally using XeLaTeX
and latexmk with the shared KOMA-Script templates. The template audit
accepted all eight revised books. The 218 pages retained their
individual book page counts and exact auxiliary label records.
No undefined references/citations, overfull boxes or out-of-page
extracted text blocks were found. All extracted text matched after
whitespace and discretionary line-end hyphen normalization; the only
non-whitespace differences were three line-end hyphens. All 218
page rasters were compared, with 18 pages changed, and the changed
pages were visually reviewed. This tests document preservation,
not the correctness of mathematical claims.

| Book stem | Pages | Raster pages changed | SHA-256 of locally rebuilt PDF |
| --- | ---: | ---: | --- |
| `composite_iq_analysis` | 27 | 2 | `c621ff6214a87257f80f8061d202009e5765031c7d228560d14b205efca9b13c` |
| `hoeflin_simulations` | 28 | 3 | `c88aab466abc1e6387b4cf071ea283fa46d840101f3685753267a14bb3a35e0e` |
| `iq_difference_simulations` | 27 | 0 | `e5a170766bd6e9a103d0ec0c99defb0fa2e316218da04b0729b1b38c77a6e6e5` |
| `iq_test_differences` | 12 | 0 | `f1363634c22db318da7a3c92c90d1b83ca95a4ba0158800f873019e28a4c9785` |
| `sequential_conditional_means` | 41 | 5 | `0731eeb22e6a4ae690e26b3973fddd592ebc271a2c08ea6015136399cb6630f2` |
| `sequential_simulations` | 28 | 4 | `985d3d7af7926105dd503bc3931a9110b15466f80c4ea5d4e42c400b707bf1fb` |
| `towers_admissions_analysis` | 27 | 1 | `9b5c86193316124183407f6cff8affbb0e68c264f8a6d7553caa5bed70997dca` |
| `towers_simulations` | 28 | 3 | `d63bf590ac2db29920e283a874615133aed98250b4b9ad826761ee85bf8d860c` |

The eight locally rebuilt PDFs are published alongside their revised
sources. No experiment was rerun. The report workflow now reuses
retained experiment evidence for ordinary pushes and pull requests,
requires the three nonempty IQ discrepancy evidence files, and
permits a fresh IQ discrepancy campaign only through an explicit
manual workflow dispatch with `regenerate_iq_data` enabled. Manual
campaign artifacts are staged for review rather than automatically
published as new historical evidence. Automatic branch publication
continues to verify the source revision and commit only rebuilt PDFs.
This workflow change was locally parsed and its new evidence guard
passed ShellCheck and execution on retained data; hosted Actions
execution has not yet been verified.

## Complete AI disclosure

Anders Hellström requested that both LaTeX analyzers be used alongside
the existing validation system. AI assistance designed and implemented
the harness, reviewed the tools' documented output formats, and
prepared the CI and validation instructions. Neither the existence of
a checker nor a clean result constitutes independent human review,
mathematical proof, empirical model validation, or confirmation that
all eight PDFs were rebuilt.

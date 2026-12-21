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

## Complete AI disclosure

Anders Hellström requested that both LaTeX analyzers be used alongside
the existing validation system. AI assistance designed and implemented
the harness, reviewed the tools' documented output formats, and
prepared the CI and validation instructions. Neither the existence of
a checker nor a clean result constitutes independent human review,
mathematical proof, empirical model validation, or confirmation that
all eight PDFs were rebuilt.

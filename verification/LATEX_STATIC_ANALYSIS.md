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

## R76 measured validation and R114 structured typesetting

Computer10 validated clean source commit `5ec3381d48f8b2cdedb8303e7746954186d4525b`.
Archive `python-analysis-r76.tar.gz` SHA-256:
`6453600208b728f4b51107025643c43541db03007f8d02a54bc0cb80c68c9d23`.
The full mandatory check passed in 491.17 seconds, peak RSS 916660 KiB,
no swaps, exit status zero. The native packages, 58 source/8 book
inventory, original rules, clean controls (0/0) and negative controls
(4/2) were unchanged.

| Analyzer | R75 measured | R76 measured | Net reduction | Next 50% maximum |
| --- | ---: | ---: | ---: | ---: |
| ChkTeX 1.7.9-1 | 692 | 311 | 55.06% | 155 |
| LaCheck 1.26-17.1 | 158 | 43 | 72.78% | 21 |

Both native tools reported zero execution errors. Both 50% reduction
targets are met. The earlier diagnostic-driven projections of 311
and 43 match these actual native results. R76 ChkTeX's remaining
codes are 3:109, 44:57, 1:57, 25:39, 2:19, 8:14, 9:4, 13:4,
12:2, 17:2, 36:2, 38:1 and 31:1. LaCheck has 24 title-template
internal-macro observations, 13 reference-space observations,
five possible unwanted-space observations and one sentence-spacing
observation.

R114 applies the following substantive source-format changes without
analyzer exclusions or generated-evidence edits:

| R76 ChkTeX code | Observations | Targeted |
| --- | ---: | ---: |
| 3: scripting a delimited base | 109 | 109 |
| 25: unbraced adjacent script | 39 | 39 |
| 44: legacy horizontal table rules | 57 | 50 |
| Other codes | 106 | 0 |
| Total | 311 | 198 |

The math source explicitly groups complete exponent/index bases
(including matched sized delimiters and reviewed function values) and
braces single-token scripts adjacent to another symbol. Inverse
insertion checks reconstructed the original sources exactly before
table and metadata edits. Legacy numerical tables use existing
booktabs top/middle/bottom rules and grouped row boundaries. The
multi-page claim map uses repeated booktabs headers/footers and
small explicit inter-row spacing rather than repetitive horizontal
rules; its entire header, cell and row token sequence is preserved.
All exact certificate numbers are unchanged. Nested mathematical
brackets that are not optional arguments, recognized analyzer
limitations, and generated evidence are left for separate review.

The shared title page now uses project-owned title, subtitle and
date accessors populated by a single three-argument
`\ProjectReportMetadata` command for each book. The setter
forwards exactly those same values and the existing project author
to the public KOMA-Script/LaTeX commands. This removes the three
direct accesses to private class title internals, repeated across
eight LaCheck book contexts. The structural audit now requires the
single shared metadata call and rejects obsolete independent
metadata assignments. All eight actual title-page rasters are
unchanged.

The potential ChkTeX reduction is 198/311 (63.67%), projected residual
113. The potential LaCheck reduction from removing the shared title
internals alone is 24/43 (55.81%), projected residual 19. Native
executables were still unavailable in the local execution environment,
so these are targeted locations and projections, not measured R114
findings. R77 must rerun both original analyzers and controls.

### Local build and preservation

All 58 input TeX/style/class sources were verified against the R113
Git tree. All eight revised XeLaTeX/latexmk books compiled and
maintained their page counts (218 total). There were zero undefined
citations/references, overfull boxes or out-of-page text blocks.
The normalized extracted PDF text matches all eight original books.
All public label names, numbers, page references and hyperlink
targets are preserved. The only auxiliary label-record difference is
the internal cleveref page-prefix metadata for
`eq:conditional-variance@cref` (8 to 9; printed page remains 9).
All 218 page rasters were compared; the 75 changed pages were
visually reviewed in contact sheets, with the revised numerical
tables and two-page claim map additionally inspected at higher
resolution. The revised template audit passed and its script passed
native ShellCheck and Bash syntax checks before execution.

| Book stem | Pages | Changed page rasters | Rebuilt PDF SHA-256 |
| --- | ---: | ---: | --- |
| `composite_iq_analysis` | 27 | 10 | `f8cb15a11e592beff55c5839545f545c0daa3d871a1d302d58d868d5d2956387` |
| `hoeflin_simulations` | 28 | 11 | `2d38f24337bc666e076e841eefa229e5f49ad5a4c6256d659d7a10b534f72c14` |
| `iq_difference_simulations` | 27 | 1 | `b1e6dd3b04f35b1914228e4a3ccd529e69f8f4144ad495f41d5d9ac2e6200711` |
| `iq_test_differences` | 12 | 3 | `40396c347af0b07da4fd308544eb9ce042137bb3073a3124b5776d4c4a61b6fa` |
| `sequential_conditional_means` | 41 | 23 | `c94d850118934885c75e8a76bb569adfb694411146b8e80d157403bcaaea58b3` |
| `sequential_simulations` | 28 | 10 | `57c23aa1741238a24e9af333240ca8de13a2c35b9e48a84291fadad07d99112f` |
| `towers_admissions_analysis` | 27 | 8 | `d597f3edad3430fc45032fc2870620065cd59289ff4548212e0ea17fb1a962df` |
| `towers_simulations` | 28 | 9 | `2baa25efdfaac4c9c32add8829ef6b0a8398286619f734d75e50bbf62302ae9c` |

Publish the eight local PDFs alongside the revised sources. No
simulation was rerun; no recorded numerical artifact, Python
source, Rocq statement/proof, or analyzer configuration was changed.
These checks demonstrate source and document preservation, not
independent proof of every mathematical or empirical claim.

## R77 measured validation and R115 reversible formatting

Computer10 R77 validated clean source commit
`0ae43ae38ae2b8dbc3da4c8e2d789c8f415bcca2` with exit status zero.
Archive `python-analysis-r77.tar.gz` SHA-256:
`05111e2487dcfdec7be35bfff5da3a61c430eac594b2b4ce7d7d586efd846c0a`.
Full `make check` elapsed 492.39 seconds, peak RSS 926616 KiB,
zero swaps. The original native analyzer inventory (58 TeX sources
and eight books), package versions, and rules were unchanged.
Both clean controls reported zero and both deliberate negative
controls reported the expected 4/2 findings. No execution errors.

| Native analyzer | R76 measured | R77 measured | Net reduction | Next 50% maximum |
| --- | ---: | ---: | ---: | ---: |
| ChkTeX 1.7.9-1 | 311 | 111 | 64.31% | 55 |
| LaCheck 1.26-17.1 | 43 | 19 | 55.81% | 9 |

R77 meets both LaTeX reduction targets. R115 builds on the recorded
native diagnostics, not on an assumed clean result. At Anders
Hellström's explicit approval, change exactly three standalone
longtable control-word terminators in each of 19 generated fragments
by inserting TeX endline comments after `\endfirsthead`, `\endhead`
and `\endfoot`. The 19 before-hashes match the original campaign
manifest, and the three insertions per fragment are fully reversible.
The [derivation manifest](../reporting/formatting-derivation-r115.json)
records the exact original and revised SHA-256 digests, byte counts,
line numbers and generator hashes. `reporting/run.json` remains
byte-identical (SHA-256
`01ef1af81a2c67c370775d1d9083ef4bda748fd3ef754e64cc6c0c29e263b2dd`).
The shared renderer emits the same format; the existing contracted
small-run regression checks all three terminators. No recorded values,
CSV records, seed list, simulation summary or Rocq proofs changed.
No new Dask campaign was executed.

In the Hoeflin and sequential simulation claim maps, use typed public
`\Cref` instead of a sentence-start bare reference. In the IQ
analysis proof table use grouped `\cref` references. This is an
ordinary reader-facing improvement, rather than inserting gratuitous
spaces at the start of table cells. The shared style uses the existing
`aliascnt` package with separate proposition, lemma and corollary
counter aliases to retain their actual reference types while sharing
the original theorem numbering sequence. It corrects 160 auxiliary
reference types across the eight books. The theorem and result
statements, reference targets, label keys, printed numbers and pages
remain unchanged. Add an explicit 8 mm footer skip to the shared
16 mm body-margin geometry: the old page-number text bounding boxes
extended just past the lower paper edge; the new footer is fully
inside the page without reducing the body text area.

| Targeted R77 observations | ChkTeX | LaCheck |
| --- | ---: | ---: |
| Generated longtable control-word whitespace | 57 | 0 |
| Bare references in the two claim maps and IQ proof register | 13 | 13 |
| Total targeted | 70 | 13 |
| Projected residual, absent new diagnostics | 41 | 6 |

The projected decreases are 63.06% and 68.42%, respectively.
There is no analyzer suppression or inventory change. Remaining
ambiguous bracket and spacing diagnostics are not treated as resolved.
Local native ChkTeX, LaCheck and ShellCheck binaries and the pinned
Python 3.13/Deal environment were unavailable. No unchecked repository
shell script was executed. R78 must run the original native analyzers,
mandatory gates and their controls on computer10. The table above is
not a measured R115 pass.

### Local rebuild and preservation audit

Verified all original build inputs used against the exact R114 Git
blobs. Compiled all eight original and revised books with XeLaTeX and
latexmk. The 218 pages retain their individual book page counts,
all public label keys, printed number and page records. The reference-
only change altered 15 body page rasters; these pages were visually
reviewed. After the footer correction all 210 non-title pages have
updated footer positions; comparative raster testing confirms the
entire body region (through 800 PDF points) is pixel-identical to the
reviewed reference-only build. All eight title pages remain unchanged.
Zero overfull boxes, undefined citations/references, duplicate
reference destinations, or extracted out-of-page text blocks were
found in the final builds. All PDF fonts are embedded, the metadata
author is Anders Hellström, and all 1,345 internal named hyperlink
destinations resolve to valid pages. Local XeTeX emitted warnings about
missing unused `pdftex.map`/`kanjix.map` files; all final PDF font
embedding checks passed. The full AI appendices and early notices
remain present through the shared template. Local build inspection
is not a substitute for the mandatory R78 native validation.

| Book stem | Pages | Changed body pages | Corrected label types | Final PDF SHA-256 |
| --- | ---: | ---: | ---: | --- |
| `composite_iq_analysis` | 27 | 7 | 25 | `bddf9e352ff2aac93977c796e48b0317fd657844f9ae5656bbcc37b713bf14f3` |
| `hoeflin_simulations` | 28 | 1 | 25 | `92b40979729f94e6ea52a633b5f2bcd22c27f180cf2629f412aad96fd8c85741` |
| `iq_difference_simulations` | 27 | 0 | 0 | `c1ea148670d7100347dff0e0b610adaf415ce4003ca2d7dc2d1fbebcc14439d5` |
| `iq_test_differences` | 12 | 5 | 15 | `3593780b3e1f1777a7a346845d57a9fa068c0956729676df7bb33e3cdbcf9693` |
| `sequential_conditional_means` | 41 | 0 | 21 | `d75313c6fcea11fb9bc624abb448fe02ccf491ea4142170a80b5f69543d7a8f4` |
| `sequential_simulations` | 28 | 2 | 20 | `bd4cbd023abe5061f1fd7de5ba87f8451b093e92b9e5c6619d7b4137a0939245` |
| `towers_admissions_analysis` | 27 | 0 | 27 | `3bec66162e2f9e94835dae6b2bda2fed98da63f3bdaf28749ca890fba577d734` |
| `towers_simulations` | 28 | 0 | 27 | `c7ae2feb876d67b20de5f3abc5e1ab236ae893d921602708ba85d643cd3aadfd` |

Publish these eight locally rebuilt PDFs together with the source
changes and formatting-derivation record, without rerunning any
experiment or altering historical execution manifests.

## Computer10 R78 measured validation and R116 explicit notation

Computer10 R78 validated clean source commit
`fe70c3a983dffe256d23140f2aad324f47c28b71`. Archive
`python-analysis-r78.tar.gz` SHA-256:
`9bd91dc61d0a936abd3862f25238779bba0328e363b6dd073dc301a538c8ad82`.
Full `make check` passed (492.02 seconds, peak RSS 915396 KiB, no
swaps, exit status zero). The original tools, rules, source inventory,
and deliberate controls were unchanged. Clean controls again returned
0/0 findings and deliberate negative controls 4/2. Both native tools
had zero execution errors.

| Native analyzer | R77 measured | R78 measured | Net reduction | Next 50% maximum |
| --- | ---: | ---: | ---: | ---: |
| ChkTeX 1.7.9-1 | 111 | 40 | 63.96% | 20 |
| LaCheck 1.26-17.1 | 19 | 6 | 68.42% | 3 |

Both R78 LaTeX reduction targets were met. The observed 40/6 counts
are slightly better than the earlier 41/6 projection. Since the first
native measurement R75 (692/158), the actual reductions are 94.22%
and 96.20%, respectively. There are no remaining diagnostics at any
of the 57 approved R115 generated-table control-word positions.

R116 addresses the actual remaining observations without altering the
analyzer rules or generated evidence:

| R78 diagnostic roots | ChkTeX observations targeted | LaCheck observations targeted |
| --- | ---: | ---: |
| Explicit Unicode en dashes in paired mathematical names/terms (code 8) | 14 | 0 |
| Public typed equation reference/range wording and moved inequality citation (code 2) | 6 | 0 |
| Native mathematical square-bracket delimiters in nested expectations (44) | 3 | 0 |
| Native mathematical delimiters for four half-open intervals (9/44) | 6 | 0 |
| Explicit endline termination inside five multiline arguments | 0 | 5 |
| Total targeted | 29 | 5 |
| Conservative projected residual | 11 | 1 |

The conservative projected reductions are 72.50% and 83.33%.
Two aggregate bracket-count observations (17) might also resolve;
they are not included in the projection. ChkTeX/LaCheck are unavailable
in the local environment, so these are source-targeted projections,
not a new native measurement. A current native run might introduce
new diagnostics. No meaningful requirement is satisfied by making the
linter blind to a real issue. Correct US-English punctuation before a
closing quotation mark, literal code-call syntax, intentional interplot
spacing and abbreviations are not changed merely to remove a heuristic
observation. The single generated prose sentence-spacing finding
remains outside the previously approved 19-fragment formatting scope;
its original bytes and campaign hash are retained. No shell script was
run without the required ShellCheck verification.

Native `\lbrack`, `\rbrack` and `\rparen` explicitly distinguish
mathematical delimiter tokens from optional macro arguments. Inverse
substitution reconstructs the original nested expectation expressions
and every affected half-open interval exactly. The paired names use
literal U+2013 in XeLaTeX, retaining the rendered en dash. A reference
in a claim register now names the equation or inclusive range rather
than starting with a bare number. The Chebyshev inequality citation
is attached directly to the named inequality before its display,
retaining exactly the cited theorem and the following conclusion.
The five argument-opening endline comments remove unwanted leading
space without changing metadata, table settings or the boxed formula.
The full campaign manifest, all numerical assets, Python and Rocq
sources, as well as the R115 derivation hashes, remain byte-identical.

### Local rebuild and preservation audit

All original build input blobs were checked against the exact R115
Git tree. All eight books were rebuilt with XeLaTeX/latexmk; there
are 218 pages in both revisions, all 391 public label keys retain
their number and page, and all 1,345 internal named link destinations
resolve to valid pages. All page rasters were compared. Three pages
changed, wholly due to the reviewed citation placement, display
sentence punctuation and typed equation-reference wording. The
remaining 215 pages are pixel-identical, including the pages with
explicit math delimiters and en dashes. Extracted text differences
are limited to the expected citation position and equation-reference
wording. The three changed pages were visually reviewed, and no
out-of-page text blocks, overfull boxes, undefined references or
citations, or duplicate destination warnings were found. All fonts
are embedded and the metadata author is Anders Hellström. All eight
short AI notices and final disclosures remain present. This document
inspection does not establish mathematical or empirical correctness.

| Book stem | Pages | Changed page rasters | PDF SHA-256 |
| --- | ---: | ---: | --- |
| `composite_iq_analysis` | 27 | 0 | `78570a311cf02e1593f8d59c3c67eea92b7ea5dc24fe9842072ad9cbe5db958c` |
| `hoeflin_simulations` | 28 | 0 | `d9b7c104aa106e9e1b213fc64c58b36dce2beaf7a6de70e804311d2b8f138525` |
| `towers_admissions_analysis` | 27 | 1 | `0d2e553f451ec50068c0b992e2f59afc46f009cce428828a8e2fd11dd81e653c` |
| `towers_simulations` | 28 | 0 | `e7ed74c2c6c67fdd305ea22cadd07410be26929eb7e8de7d7ca00926af515d52` |
| `sequential_conditional_means` | 41 | 2 | `a47d498ea91de429a50ebea9949ec35ffe4807ffbfb1f00fa86d6703cf19c687` |
| `sequential_simulations` | 28 | 0 | `410537d6b3ae31f8be240b3cd72d5153c0a07a99f3eb711ca7fdc3fb48dac1da` |
| `iq_test_differences` | 12 | 0 | `9a0aa1c0c26eabc0af8ecac11604c89a8651eda1cc205d0b24b2a4164a00c695` |
| `iq_difference_simulations` | 27 | 0 | `062e0ac4dd5630af94bb376f28146e2872a325efc6f4ef847d407deb8920c62d` |

Publish the eight rebuilt PDFs with their source changes. Computer10
R79 must run the full mandatory native suite with its unmodified
controls to establish the next actual counts. No experiment was rerun.

## R120: remediation of the native R80 document diagnostics

The complete native R80 validation of R119 commit
`4c6696028bf8458c498b9b544c2a08be06ed6316` succeeded with 9 ChkTeX
diagnostics, 1 LaCheck diagnostic, zero analyzer execution errors, and
passing clean/negative controls. The R120 changes address every reported
location: explicit sentence spacing following acronyms, interword
spacing after a citation, literal code examples marked as verbatim,
quotation punctuation, and TikZ picture termination at a line break.
The sequential generated prose fragment now uses `IQ\@.`; its
shared generator emits the same format. Inverting the single replacement
reproduces the original fragment byte for byte. All numeric observations,
root seeds and original manifest hashes are preserved.

All eight books were rebuilt using XeLaTeX and latexmk. Their 221 pages
retain the original page counts and metadata author Anders Hellström;
all eight book template gates pass, including initial AI disclosures
and complete final appendices. All four simulation PDFs contain the
eight executed catalog roots. The raster inspection compared all pages:
210 are pixel-identical; 11 changed pages were reviewed (eight covers
with the title spacing change and three body pages). No extracted text
blocks are outside the page. The [R120 document-only rebuild record](../reporting/benchmarks/r120-lint-document-rebuild.json)
contains the eight before/after PDF hashes, the retained input hashes,
and the exact reversible formatting derivation. No simulation was
rerun during this lint-only cycle.

Target: zero ChkTeX and zero LaCheck findings. Those analyzers are absent
in the local environment, so the candidate count is unverified, not
zero. Native R81 must recheck all original sources and controls.

## R121: the remaining native R81 citation diagnostic

Native R81 validated R120 with one ChkTeX interword-spacing finding
at line 304 of the Hoeflin analysis and no LaCheck findings. Both
positive and negative analyzer controls passed; no analyzer execution
failed. Rephrase the sentence so the unchanged author-year citation
terminates it, rather than forcing an interword space immediately
after the citation command. The scientific claim remains unchanged.
The IQ difference simulation book includes the current R121 source
listing, with the R117 executed implementation explicitly distinguished.

All eight books were rebuilt with XeLaTeX/latexmk. Total pages remain
221; 212 page rasters are identical to R120 and nine changed pages
were visually reviewed (one Hoeflin body page and eight IQ code-listing
pages). No extracted text block is outside the page. The author
metadata, required book templates, beginning and final AI disclosures,
and all eight executed catalog roots in each of the four simulation
books are retained. The prior formatting-only derivative and all
numerical assets remain byte-identical to R120. See the
[R121 document-only rebuild record](../reporting/benchmarks/r121-lint-document-rebuild.json).

The expected strict target is zero ChkTeX and zero LaCheck diagnostics.
Neither analyzer is available locally: the new ChkTeX count is
unverified and must be measured by native R82, not assumed clean.

## R122: native R82 reaches zero diagnostics

Native R82 validated R121 on computer10: 58 ChkTeX invocations and
eight LaCheck invocations, zero diagnostics and zero execution errors.
The original positive/negative controls and mandatory gates passed.
The R122 Python-only refactoring preserves all TeX and eight published
PDFs, including the current executed-seed disclosures. No new report
build or production simulation was performed. Both analyzers must
still run in native R83; their R82 results are measured, not a claim
that the R122 native pipeline has already been executed. See the
[R122 machine-readable audit](lint-r122.json).

## R123: native R83 retains zero LaTeX findings

Native R83 validated R122 with 58 ChkTeX invocations and eight LaCheck
invocations, zero findings and zero analyzer execution errors. All
mandatory controls and gates passed. R123 changes only Python contract
representations and test infrastructure; all TeX, source-listing inputs,
52 retained data/provenance inputs, and eight published PDFs are
byte-identical. All 41 generated assets from the three-study retained
records also match in a disposable parent/candidate regeneration.
No production simulation or XeLaTeX build was rerun in this lint-only
cycle. The full native R84 LaTeX scans remain pending; the zero count
is measured on native R83, not a claim of a completed R84 execution.
See [lint-r123.json](lint-r123.json).

## Complete AI disclosure

Anders Hellström requested that both LaTeX analyzers be used alongside
the existing validation system. AI assistance designed and implemented
the harness, reviewed the tools' documented output formats, and
prepared the CI and validation instructions. Neither the existence of
a checker nor a clean result constitutes independent human review,
mathematical proof, empirical model validation, or confirmation that
all eight PDFs were rebuilt.

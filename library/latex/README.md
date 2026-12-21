# Shared XeLaTeX report templates

**Researcher/requester:** Anders Hellström.

> **AI disclosure:** The common templates and their refactoring have been produced with AI assistance. A successful XeLaTeX build verifies typesetting, not the correctness of the mathematics or any psychometric assumption.

## Canonical library files

- `report_style.tex`: canonical XeLaTeX/KOMA-Script `scrbook` format, A4 narrow margins, Latin Modern fonts, colors, navigation, native math environments and listings, a title page with one short AI notice, and the final AI-appendix command.
- `simulation_style.tex`: the same style plus PGFPlots support for scientific simulation graphics.
- `ai_disclosure.tex`: the only maintained full AI-use disclosure body. Every book includes it once through the shared `\ProjectReportAIAppendix` macro.

The old `reporting/book_style.tex`, `reporting/simulation_style.tex` and `reporting/ai_disclosure.tex` paths remain compatibility aliases with no independent formatting or prose. Do not edit those aliases to change the report presentation.

## Book structure

Each report calls the canonical three-argument `\ProjectReportMetadata{title}{subtitle}{date}` exactly once before `\begin{document}` and sets its unique `\ProjectReportHighlights`. The metadata setter forwards the title, subtitle, project author and date to the public KOMA-Script/LaTeX metadata commands while storing the same values for the shared title page. Do not access the class's internal `@` macros or repeat metadata assignments in individual books. Mathematical reports set `\ProjectReportRunningTitle` and `\ProjectReportRunningSubtitle` rather than assigning page headers directly. Simulation books inherit shared running heads. Each book follows this order:

1. `\frontmatter` and exactly one `\ProjectReportTitlePage` (the prominent short AI disclosure appears here).
2. Exactly one `abstract` overview, then the existing proof/evidence convention and table of contents. No second AI disclosure follows the abstract.
3. `\mainmatter` with all original derivations, data, citations, results and numerical limitations.
4. `\appendix` with proofs/claim maps, bibliography as appropriate, then exactly one `\ProjectReportAIAppendix` as the final chapter.

The complete AI disclosure is deliberate and distinct from the short title-page notice. It must not be copied into individual book sources, and the layout should not contain a second initial notice. The overview and key-findings box have different purposes and must remain substantively distinct.

## Numbering and running footer

The theorem, proposition, lemma and corollary environments share the original
chapter-reset theorem numbering sequence. The `aliascnt` package gives each
non-theorem environment a distinct counter alias, so `cleveref` reports its
actual type without altering the public numbers. Prefer public `\cref` and
`\Cref` commands for typed references; explicit `\ref` remains available
when the text supplies the type. The shared geometry reserves a 16 mm body
margin and sets an 8 mm `footskip` so page numbers remain within the paper.

## Mathematical notation in the XeLaTeX sources

Use an explicit Unicode en dash for paired names (for example,
Cauchy–Schwarz and Radon–Nikodym); it is not a hyphen or a minus sign.
For nested square brackets and half-open mathematical intervals, use
native `\lbrack`, `\rbrack`, and `\rparen` delimiter commands where
needed to distinguish math delimiters from optional macro arguments.
The original mathematical relation, interval endpoints, and inclusion
conventions must remain unchanged. Prefer `\cref`/`\crefrange` when
an equation reference stands alone in a claim table. A reference to a
named inequality can carry its citation before the display. Explicit
endline comments at multiline argument starts avoid unintended leading
space. Do not change US-English punctuation, code samples, or correct
mathematical syntax solely to silence a heuristic warning.

## Verification

Run `make report-template` (which first runs ShellCheck) for structural checks. The eight-book workflow runs the structural audit and then builds all eight PDFs, checking unresolved citations and references. The four local analysis Makefiles reuse `book_targets.mk` for XeLaTeX targets while retaining specialized data commands. The workflow watches changes to `library/latex/**` and the audit script.

Build one book from the individual analysis directory:

```sh
cd analyses/hoeflin-ferguson
latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=output/pdf composite_iq_analysis.tex
```

All documents follow the reference supplied as `iq_test_differences_report.tex`, while retaining mathematical conventions and bibliographic compatibility from the original six books.

The canonical eight-book inventory is `books.txt` (project, source stem, template style). The template audit, Dask document builder, and CI build matrix consume it directly. The audit requires eight unique books across four projects, with one analytical and one simulation style in each project.

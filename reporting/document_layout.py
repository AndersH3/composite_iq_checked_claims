"""Validate actual XeLaTeX compiler, geometry and final appendix evidence.

Keep document-only inspection independent from Dask task construction and
Poppler rendering. No report sources or retained data are changed here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple

import deal

from library.python.numeric import exact_python_int
from reporting.provenance import (
    CalledProcessError,
    SubprocessError,
    TimeoutExpired,
    report_pdf_text,
)

REQUIRED_PACKAGES = (
    'fontspec',
    'unicode-math',
    'tcolorbox',
    'tabularray',
    'hyperref',
    'bookmark',
    'mathtools',
    'microtype',
    'scrlayer-scrpage',
    'cleveref',
    'amsthm',
    'booktabs',
    'graphicx',
    'float',
    'enumitem',
    'scrhack',
    'listings',
    'natbib',
    'xurl',
)

type _LayoutInput = Callable[[Path, str], bool]
type _LayoutOutput = Callable[[list[float]], bool]
type _LayoutRelation = Callable[[Path, str, list[float]], bool]


class DealPolicyInspectLayout(NamedTuple):
    """Contract compiler evidence and margins returned to the task."""

    directory: Callable[[object, str], bool]
    stem: Callable[[Path, object], bool]
    relative_stem: _LayoutInput
    package_inventory: _LayoutInput
    list_result: Callable[[object], bool]
    margin_count: _LayoutOutput
    finite: _LayoutOutput
    positive: _LayoutOutput
    required_margin: _LayoutOutput
    xetex: _LayoutRelation
    scrbook: _LayoutRelation
    final_appendix: _LayoutRelation
    required_packages: _LayoutRelation


_DEAL_ARGS_LAYOUT: Final[
    tuple[
        Callable[[object, str], bool],
        Callable[[Path, object], bool],
        _LayoutInput,
        _LayoutInput,
        Callable[[object], bool],
        _LayoutOutput,
        _LayoutOutput,
        _LayoutOutput,
        _LayoutOutput,
        _LayoutRelation,
        _LayoutRelation,
        _LayoutRelation,
        _LayoutRelation,
    ]
] = (
    # directory
    lambda directory, stem: (
        isinstance(directory, Path)
    ),
    # stem
    lambda directory, stem: (
        isinstance(stem, str) and bool(stem)
    ),
    # relative_stem
    lambda directory, stem: (
        Path(stem).name == stem
    ),
    # package_inventory
    lambda directory, stem: (
        len(set(REQUIRED_PACKAGES)) == len(REQUIRED_PACKAGES)
    ),
    # list_result
    lambda result: isinstance(
        result, list,
    ),
    # margin_count
    lambda result: len(result) == 4,
    # finite
    lambda result: all(
        math.isfinite(value) for value in result
    ),
    # positive
    lambda result: all(value > 0 for value in result),
    # required_margin
    lambda result: all(
        abs(value - 45.5244) < 0.001 for value in result
    ),
    # xetex
    lambda directory, stem, result: (
        'This is XeTeX' in directory.joinpath(stem + '.log').read_text(
            encoding='utf-8',
        )
    ),
    # scrbook
    lambda directory, stem, result: any(
        line.startswith('INPUT ') and Path(line[6:]).name == 'scrbook.cls'
        for line in directory.joinpath(stem + '.fls').read_text(
            encoding='utf-8',
        ).splitlines()
    ),
    # final_appendix
    lambda directory, stem, result: (
        bool(chapters := [
            line for line in directory.joinpath(stem + '.toc').read_text(
                encoding='utf-8',
            ).splitlines() if '\\contentsline {chapter}' in line
        ]) and 'AI disclosure' in chapters[-1] and 'appendix.' in chapters[-1]
    ),
    # required_packages
    lambda directory, stem, result: (
        {name + '.sty' for name in REQUIRED_PACKAGES}
        <= {
            Path(line[6:]).name
            for line in directory.joinpath(stem + '.fls').read_text(
                encoding='utf-8',
            ).splitlines()
            if line.startswith('INPUT ')
        }
    ),
)


_DEAL_POLICY_LAYOUT: Final[DealPolicyInspectLayout] = (
    DealPolicyInspectLayout(*_DEAL_ARGS_LAYOUT)
)


# Contract: The compiler evidence is addressed using a Path.
@deal.pre(_DEAL_POLICY_LAYOUT.directory)
# Contract: The book has a nonempty filename stem.
@deal.pre(_DEAL_POLICY_LAYOUT.stem)
# Contract: The stem does not introduce path traversal.
@deal.pre(_DEAL_POLICY_LAYOUT.relative_stem)
# Contract: Every required package denotes a distinct dependency.
@deal.pre(_DEAL_POLICY_LAYOUT.package_inventory)
# Contract: Return the ordered margins as a Python list.
@deal.post(_DEAL_POLICY_LAYOUT.list_result)
# Contract: All four outer margins are represented.
@deal.post(_DEAL_POLICY_LAYOUT.margin_count)
# Contract: The margin values must be finite.
@deal.post(_DEAL_POLICY_LAYOUT.finite)
# Contract: The margins must be strictly positive.
@deal.post(_DEAL_POLICY_LAYOUT.positive)
# Contract: Every margin is within the tolerance of exactly 16 mm.
@deal.post(_DEAL_POLICY_LAYOUT.required_margin)
# Contract: The actual compiler log identifies XeTeX.
@deal.ensure(_DEAL_POLICY_LAYOUT.xetex)
# Contract: The recorded input files contain KOMA-Script scrbook.
@deal.ensure(_DEAL_POLICY_LAYOUT.scrbook)
# Contract: The final chapter of the recorded contents is the AI appendix.
@deal.ensure(_DEAL_POLICY_LAYOUT.final_appendix)
# Contract: The recorded compiler input includes every required package.
@deal.ensure(_DEAL_POLICY_LAYOUT.required_packages)
# Contract: Missing, malformed or unreadable compiler evidence fails closed.
@deal.raises(OSError, ValueError, TypeError, UnicodeDecodeError)
# Contract: Inspection reads compiler evidence and permits worker transport.
@deal.has('network', 'read')
def inspect_layout(directory: Path, stem: str) -> list[float]:
    """Check actual final compiler evidence before PDF metadata inspection.

    Preserve the former check order and messages. Return the four measured
    outer margins in left/right/top/bottom order; failed layout evidence or
    a missing final AI appendix is never reported as a successful build.
    """
    log = directory.joinpath(stem + '.log').read_text(
        encoding='utf-8',
    )
    # Validate actual compiler inputs rather than trusting a comment or README.
    inputs = directory.joinpath(stem + '.fls').read_text(
        encoding='utf-8',
    )
    loaded = {
        Path(line[6:]).name
        for line in inputs.splitlines()
        if line.startswith('INPUT ')
    }
    if 'scrbook.cls' not in loaded or 'This is XeTeX' not in log:
        raise ValueError(
            'Report did not use XeLaTeX and KOMA-Script scrbook: ' + stem,
        )
    missing = [
        name for name in REQUIRED_PACKAGES if name + '.sty' not in loaded
    ]
    if missing:
        raise ValueError('Missing required report packages: ' + repr(missing))
    # Geometry reports the actual four outer margins in TeX points. Sixteen
    # millimetres is 45.5244 pt to the log's precision; check both dimensions.
    horizontal = re.search(
        r'\* h-part:\(L,W,R\)=\(([\d.]+)pt, [\d.]+pt, ([\d.]+)pt\)', log,
    )
    vertical = re.search(
        r'\* v-part:\(T,H,B\)=\(([\d.]+)pt, [\d.]+pt, ([\d.]+)pt\)', log,
    )
    if horizontal is None or vertical is None:
        raise ValueError('Missing actual geometry margin record: ' + stem)
    margins = [
        float(value) for value in horizontal.groups() + vertical.groups()
    ]
    if not all(abs(value - 45.5244) < 0.001 for value in margins):
        raise ValueError('Report does not have four 16 mm margins: ' + stem)
    toc = directory.joinpath(stem + '.toc').read_text(
        encoding='utf-8',
    )
    chapters = [
        line for line in toc.splitlines() if '\\contentsline {chapter}' in line
    ]
    if (
        not chapters
        or 'AI disclosure' not in chapters[-1]
        or 'appendix.' not in chapters[-1]
    ):
        raise ValueError(
            'Full AI disclosure is not the final appendix chapter: ' + stem,
        )
    # Only the final XeLaTeX log is checked: intermediate passes legitimately
    # have unresolved references before BibTeX/latexmk resolve dependencies.
    diagnostics = re.findall(
        r'(?:Overfull|Underfull) \\[hv]box[^\n]*'
        r'|Missing character:[^\n]*'
        r'|[^\n]*(?:undefined references|undefined citations|multiply defined'
        r'|Citation[^\n]*undefined|Reference[^\n]*undefined)[^\n]*',
        log,
    )
    if diagnostics:
        raise ValueError(
            'Unresolved typesetting diagnostics for '
            + stem
            + ': '
            + repr(diagnostics),
        )
    return margins


type _AuthorInputs = Callable[[Path, str, Path, str, Path], bool]
type _AuthorRelation = Callable[[Path, str, Path, str, Path, str], bool]


class DealPolicyInspectAuthor(NamedTuple):
    """Protect book identity across PDF and centralized TeX sources."""

    directory: Callable[[object, str, Path, str, Path], bool]
    pdf: Callable[[Path, str, object, str, Path], bool]
    template: Callable[[Path, str, Path, str, object], bool]
    stem: _AuthorInputs
    book: _AuthorInputs
    metadata: Callable[[Path, str, Path, object, Path], bool]
    style_source: _AuthorInputs
    text_result: Callable[[object], bool]
    author: Callable[[str], bool]
    pdf_author: _AuthorRelation
    author_declaration: _AuthorRelation
    book_metadata: _AuthorRelation
    no_local_author: _AuthorRelation


_DEAL_ARGS_AUTHOR: Final[
    tuple[
        Callable[[object, str, Path, str, Path], bool],
        Callable[[Path, str, object, str, Path], bool],
        Callable[[Path, str, Path, str, object], bool],
        _AuthorInputs,
        _AuthorInputs,
        Callable[[Path, str, Path, object, Path], bool],
        _AuthorInputs,
        Callable[[object], bool],
        Callable[[str], bool],
        _AuthorRelation,
        _AuthorRelation,
        _AuthorRelation,
        _AuthorRelation,
    ]
] = (
    # directory
    (
        lambda directory, stem, pdf, info, template_path: isinstance(
            directory, Path,
        )
    ),
    # pdf
    (
        lambda directory, stem, pdf, info, template_path: isinstance(pdf, Path)
    ),
    # template
    (
        lambda directory, stem, pdf, info, template_path: isinstance(
            template_path, Path,
        )
    ),
    # stem
    lambda directory, stem, pdf, info, template_path: (
        bool(stem) and Path(stem).name == stem
    ),
    # book
    lambda directory, stem, pdf, info, template_path: (
        pdf == directory.joinpath('output', 'pdf', stem + '.pdf')
    ),
    # metadata
    (
        lambda directory, stem, pdf, info, template_path: isinstance(info, str)
    ),
    # style_source
    (
        lambda directory, stem, pdf, info, template_path: (
            template_path.name == 'report_style.tex'
        )
    ),
    # text_result
    lambda result: isinstance(
        result, str,
    ),
    # author
    lambda result: result == 'Anders Hellström',
    # pdf_author
    (
        lambda directory, stem, pdf, info, template_path, result: any(
            line.startswith('Author:')
            and line.split(':', 1)[1].strip() == result
            for line in info.splitlines()
        )
    ),
    # author_declaration
    (
        lambda directory, stem, pdf, info, template_path, result: (
            re.findall(r'\\author\{([^\n]*)\}', template_path.read_text(
                encoding='utf-8',
            )) == [r'\ProjectAuthor']
        )
    ),
    # book_metadata
    (
        lambda directory, stem, pdf, info, template_path, result: (
            directory.joinpath(stem + '.tex').read_text(
                encoding='utf-8',
            ).count(r'\ProjectReportMetadata{') == 1
        )
    ),
    # no_local_author
    (
        lambda directory, stem, pdf, info, template_path, result: re.search(
            r'\\author\s*\{', directory.joinpath(stem + '.tex').read_text(
                encoding='utf-8',
            ),
        ) is None
    ),
)


_DEAL_POLICY_AUTHOR: Final[DealPolicyInspectAuthor] = (
    DealPolicyInspectAuthor(*_DEAL_ARGS_AUTHOR)
)


# Contract: The book directory is a Path.
@deal.pre(_DEAL_POLICY_AUTHOR.directory)
# Contract: The rendered PDF is addressed by a Path.
@deal.pre(_DEAL_POLICY_AUTHOR.pdf)
# Contract: The shared template is addressed by a Path.
@deal.pre(_DEAL_POLICY_AUTHOR.template)
# Contract: The book stem is a nonempty local filename.
@deal.pre(_DEAL_POLICY_AUTHOR.stem)
# Contract: Inspect the PDF for the named book, not an unrelated artifact.
@deal.pre(_DEAL_POLICY_AUTHOR.book)
# Contract: Poppler metadata is decoded text.
@deal.pre(_DEAL_POLICY_AUTHOR.metadata)
# Contract: Author ownership is checked against the shared report style.
@deal.pre(_DEAL_POLICY_AUTHOR.style_source)
# Contract: The validated author is text.
@deal.post(_DEAL_POLICY_AUTHOR.text_result)
# Contract: Return the required researcher name alone.
@deal.post(_DEAL_POLICY_AUTHOR.author)
# Contract: The author returned was present in the actual PDF metadata.
@deal.ensure(_DEAL_POLICY_AUTHOR.pdf_author)
# Contract: The template owns the sole shared author declaration.
@deal.ensure(_DEAL_POLICY_AUTHOR.author_declaration)
# Contract: The book has exactly one call to shared report metadata.
@deal.ensure(_DEAL_POLICY_AUTHOR.book_metadata)
# Contract: The book does not override the shared author declaration.
@deal.ensure(_DEAL_POLICY_AUTHOR.no_local_author)
# Contract: Invalid source, PDF metadata or Poppler failure may escape.
@deal.raises(
    OSError, ValueError, TypeError, SubprocessError, CalledProcessError,
    TimeoutExpired, UnicodeDecodeError,
)
# Contract: Read sources and invoke Poppler without modifying the artifacts.
@deal.has('network', 'read', 'syscall')
def inspect_author(
    directory: Path, stem: str, pdf: Path, info: str, template_path: Path,
) -> str:
    """Validate the exact author from PDF metadata, title and TeX sources.

    Inspect the first page only after accepting the metadata author. Check
    the centralized template and the calling book in their original order.
    No metadata is rewritten or inferred from a manuscript filename.
    """
    author = next(
        (
            line.split(':', 1)[1].strip()
            for line in info.splitlines()
            if line.startswith('Author:')
        ),
        '',
    )
    if author != 'Anders Hellström':
        raise ValueError('Incorrect PDF author metadata: ' + stem)
    title = report_pdf_text(pdf, first_page=True).stdout
    # The centralized metadata command is the sole author declaration.
    # Check both the calling book and the shared template rather than require
    # books to duplicate the author declaration removed during refactoring.
    source = directory.joinpath(stem + '.tex').read_text(encoding='utf-8')
    template = template_path.read_text(encoding='utf-8')
    declarations = re.findall(r'\\author\{([^\n]*)\}', template)
    title_lines = [line.strip() for line in title.splitlines() if line.strip()]
    if (
        declarations != [r'\ProjectAuthor']
        or source.count(r'\ProjectReportMetadata{') != 1
        or re.search(r'\\author\s*\{', source) is not None
        or title_lines.count('Anders Hellström') != 1
    ):
        raise ValueError(
            'Author must be the name alone in source and title page: ' + stem,
        )
    return author


# Poppler emits a single positive decimal page-count field in pdfinfo.
# Both callers already obtain the metadata with report_pdf_text.
type _PageInfoInput = Callable[[Path, str], bool]
type _PageInfoRelation = Callable[[Path, str, int], bool]


class DealPolicyPageCount(NamedTuple):
    """Keep the PDF source intact and parse its exact page-count field."""

    path_type: Callable[[object, str], bool]
    absolute_path: _PageInfoInput
    pdf_suffix: _PageInfoInput
    existing_file: _PageInfoInput
    nonempty_file: _PageInfoInput
    metadata_type: Callable[[Path, object], bool]
    nonempty_metadata: _PageInfoInput
    normalized_lines: _PageInfoInput
    no_nul: _PageInfoInput
    one_page_field: _PageInfoInput
    decimal_field: _PageInfoInput
    positive: Callable[[int], bool]
    matches_metadata: _PageInfoRelation
    preserved: _PageInfoRelation


_DEAL_ARGS_PAGE_COUNT: Final[
    tuple[
        Callable[[object, str], bool],
        _PageInfoInput,
        _PageInfoInput,
        _PageInfoInput,
        _PageInfoInput,
        Callable[[Path, object], bool],
        _PageInfoInput,
        _PageInfoInput,
        _PageInfoInput,
        _PageInfoInput,
        _PageInfoInput,
        Callable[[int], bool],
        _PageInfoRelation,
        _PageInfoRelation,
    ]
] = (
    # path_type
    (
        lambda pdf, info: (
            isinstance(pdf, Path)
        )
    ),
    # absolute_path
    (
        lambda pdf, info: pdf.is_absolute()
    ),
    # pdf_suffix
    (
        lambda pdf, info: pdf.suffix == '.pdf'
    ),
    # existing_file
    (
        lambda pdf, info: pdf.is_file()
    ),
    # nonempty_file
    (
        lambda pdf, info: pdf.stat().st_size > 0
    ),
    # metadata_type
    (
        lambda pdf, info: (
            isinstance(info, str)
        )
    ),
    # nonempty_metadata
    (
        lambda pdf, info: bool(info.strip())
    ),
    # normalized_lines
    (
        lambda pdf, info: '\r' not in info
    ),
    # no_nul
    (
        lambda pdf, info: '\x00' not in info
    ),
    # one_page_field
    (
        lambda pdf, info: sum(
            line.startswith('Pages:') for line in info.splitlines()
        ) == 1
    ),
    # decimal_field
    (
        lambda pdf, info: all(
            line.partition(':')[2].strip().isdecimal()
            for line in info.splitlines() if line.startswith('Pages:')
        )
    ),
    # positive
    (
        lambda result: result > 0
    ),
    # matches_metadata
    (
        lambda pdf, info, result: all(
            int(line.partition(':')[2]) == result
            for line in info.splitlines() if line.startswith('Pages:')
        )
    ),
    # preserved
    (
        lambda pdf, info, result: pdf.is_file()
    ),
)


_DEAL_POLICY_PAGE_COUNT: Final[DealPolicyPageCount] = (
    DealPolicyPageCount(*_DEAL_ARGS_PAGE_COUNT)
)


# Contract: Before call: the PDF path is a Path instance.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.path_type)
# Contract: Before call: the PDF path is absolute.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.absolute_path)
# Contract: Before call: the path has the PDF filename suffix.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.pdf_suffix)
# Contract: Before call: the referenced PDF file exists.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.existing_file)
# Contract: Before call: the source PDF contains bytes.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.nonempty_file)
# Contract: Before call: captured Poppler metadata is textual.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.metadata_type)
# Contract: Before call: metadata has a nonwhitespace character.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.nonempty_metadata)
# Contract: Before call: Poppler metadata uses normalized line endings.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.normalized_lines)
# Contract: Before call: no literal NUL appears in metadata.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.no_nul)
# Contract: Before call: exactly one line names the page count.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.one_page_field)
# Contract: Before call: the page-count field consists of decimal digits.
@deal.pre(_DEAL_POLICY_PAGE_COUNT.decimal_field)
# Contract: On return: the count has the exact Python integer type.
@deal.post(exact_python_int)
# Contract: On return: the PDF page count is positive.
@deal.post(_DEAL_POLICY_PAGE_COUNT.positive)
# Contract: Input/output relation: the value equals the metadata field.
@deal.ensure(_DEAL_POLICY_PAGE_COUNT.matches_metadata)
# Contract: Input/output relation: the inspected PDF still exists.
@deal.ensure(_DEAL_POLICY_PAGE_COUNT.preserved)
# Contract: Permit filesystem or malformed metadata errors to escape.
@deal.raises(OSError, ValueError)
# Contract: Read source metadata, permitting Dask worker transport.
@deal.has('read', 'network')
def pdf_pages_from_info(pdf: Path, info: str) -> int:
    """Return the exact page count from already captured Poppler metadata.

    Callers avoid a second pdfinfo subprocess. Reject a disappeared PDF
    rather than recording metadata for a nonexistent source artifact.
    """
    if not pdf.is_file():
        raise FileNotFoundError(pdf)
    page_line = next(
        (line for line in info.splitlines() if line.startswith('Pages:')),
        None,
    )
    if page_line is None:
        raise ValueError(f'Poppler omitted the page count for {pdf}')
    return int(page_line.partition(':')[2])

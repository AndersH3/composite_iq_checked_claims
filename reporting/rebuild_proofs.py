#!/usr/bin/env python3
"""Rebuild selected proof-complete KOMA-Script books in one Dask graph.

The active, versioned Dask numerical assets are inputs to a document-only
revision. This tool never reruns the random experiment; it typesets the eight
KOMA-Script books and records a fresh hash manifest of source and outputs.
XeLaTeX/BibTeX and Poppler perform rendering and Dask schedules tasks.
"""
from typing import Final
import argparse
import csv
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from importlib import import_module
from importlib.metadata import version
import json
from json import JSONDecodeError
import os
from pathlib import Path
from typing import Literal, TypedDict, cast
import re
import subprocess
from subprocess import CalledProcessError, TimeoutExpired

import dask.base as dask_base
from dask.highlevelgraph import HighLevelGraph
from dask.delayed import Delayed
from dask.multiprocessing import RemoteException
import deal

from reporting.provenance import InputDigest as InputDigest, digest, dump

# Keep Dask's public compute function; its inferred variadic interface
# is incomplete in the pinned release. Resolve the real results only at
# the checked tuple/schema boundary, never by asserting their contents.
compute: Final[Callable[..., object]] = cast(
    Callable[..., object], dask_base.compute,
)

# Access the canonical module rather than its identically named package
# attribute: dask.delayed is both a submodule and the public curry object.
# The pinned factory wraps supplied functions in callable Delayed leaves.
# Keep the exact factory identity and arguments; the Python call checks
# the returned wrapper's callability and each graph checks its actual
# resulting task. No result schema or concrete task type is asserted here.
_raw_delayed_factory: object = cast(
    object, getattr(import_module('dask.delayed'), 'delayed'),
)
if not callable(_raw_delayed_factory):
    raise TypeError('Dask delayed factory must be callable')
delayed: Final[Callable[..., Callable[..., object]]] = cast(
    Callable[..., Callable[..., object]], _raw_delayed_factory,
)
ROOT = Path(__file__).resolve().parents[1]
BOOK_MANIFEST = ROOT.joinpath('library', 'latex', 'books.txt')
# The structural audit validates both book types per project; this consumer
# preserves manifest order and refuses an incomplete or duplicate inventory.
BOOK_ROWS = tuple(
    tuple(line.split())
    for line in BOOK_MANIFEST.read_text(encoding='utf-8').splitlines()
)
if (
    len(BOOK_ROWS) != 8
    or any(len(row) != 3 for row in BOOK_ROWS)
    or len({(row[0], row[1]) for row in BOOK_ROWS}) != 8
    or len({(row[0], row[2]) for row in BOOK_ROWS}) != 8
    or len({row[0] for row in BOOK_ROWS}) != 4
    or any(
        row[2] not in ('report_style', 'simulation_style') for row in BOOK_ROWS
    )
):
    raise ValueError('Expected eight unique books, two styles per project')
DOCUMENTS = tuple((project, stem) for project, stem, _ in BOOK_ROWS)
RECORD = ROOT.joinpath('reporting', 'build-records', 'revision.json')
CAMPAIGN = ROOT.joinpath('reporting', 'run.json')


class _RebuildArguments(argparse.Namespace):
    """Options populated by the document-only CLI's argument parser."""

    workers: int
    simulations_only: bool


class RetainedData(TypedDict):
    """Evidence of a checked numerical-input inventory for document rebuilds.

    The manifest describes the retained simulation files, not a newly
    executed simulation or a proof of the underlying statistical model.
    """

    verified: bool
    campaign_sha256: str
    run_schema: Literal['dask-simulation-reports-v1']
    inputs: list[InputDigest]


class ReportBuild(TypedDict):
    """Evidence returned by one document-only XeLaTeX task.

    The digest identifies the PDF bytes, while page count, actual margins,
    loaded packages, and layout diagnostics describe the inspected build.
    These fields do not certify the mathematical claims in the document.
    """

    project: str
    stem: str
    pdf: str
    sha256: str
    pages: int
    xelatex: bool
    layout_diagnostics: list[str]
    document_class: Literal['scrbook']
    required_packages: list[str]
    toc: bool
    final_ai_appendix: bool
    margin_mm: int
    actual_margins_pt: list[float]
    author: str
    name_only_author: bool


class RevisionRecord(TypedDict):
    """Content-addressed evidence for a document-only revision.

    Keep report outputs, source hashes, and retained numerical-input hashes
    distinct. The record must not represent retained simulation data as a
    newly executed random experiment.
    """

    schema: Literal['dask-python-report-build-v1']
    date: str
    scheduler: Literal['processes']
    dask_version: str
    graph_tasks: int
    reports: list[ReportBuild]
    simulation_rerun: bool
    matplotlib_used: bool
    retained_dask_data: RetainedData
    sources: list[InputDigest]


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


# Typed predicates for retained_data; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
_CHECK_RETAINED_DATA_POST_03: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
    and cast(Mapping[object, object], result)['verified'] is True
)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_CHECK_RETAINED_DATA_POST_04: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: isinstance(cast(object, result['inputs']), list)
    and len(result['inputs']) >= 20
)

_CHECK_RETAINED_DATA_POST_05: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(
        '/simulation-data/' in row['path'] for row in result['inputs']
    )
)

_CHECK_RETAINED_DATA_POST_06: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(len(row['sha256']) == 64 for row in result['inputs'])
)

_CHECK_RETAINED_DATA_POST_07: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: len({row['path'] for row in result['inputs']})
    == len(result['inputs'])
)

_CHECK_RETAINED_DATA_POST_08: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: result['run_schema'] == 'dask-simulation-reports-v1'
)

_CHECK_RETAINED_DATA_ENSURE_09: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: result['campaign_sha256'] == digest(CAMPAIGN)
)

_CHECK_RETAINED_DATA_POST_12: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(
        row['path'].startswith('analyses/') for row in result['inputs']
    )
)

_CHECK_RETAINED_DATA_POST_13: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(
        row['path'].endswith(('.csv', '.tex', '.json'))
        for row in result['inputs']
    )
)

_CHECK_RETAINED_DATA_POST_14: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(
        set(row) == {'path', 'sha256'} for row in result['inputs']
    )
)

_CHECK_RETAINED_DATA_POST_15: Final[Callable[[RetainedData], bool | str]] = (
    lambda result: all(
        all(character in '0123456789abcdef' for character in row['sha256'])
        for row in result['inputs']
    )
)


@deal.pre(lambda: CAMPAIGN.is_file())
@deal.pre(lambda: ROOT.is_dir() and ROOT.joinpath('analyses').is_dir())
@deal.post(_CHECK_RETAINED_DATA_POST_03)
@deal.post(_CHECK_RETAINED_DATA_POST_04)
@deal.post(_CHECK_RETAINED_DATA_POST_05)
@deal.post(_CHECK_RETAINED_DATA_POST_06)
@deal.post(_CHECK_RETAINED_DATA_POST_07)
@deal.post(_CHECK_RETAINED_DATA_POST_08)
@deal.ensure(_CHECK_RETAINED_DATA_ENSURE_09)
@deal.raises(OSError, ValueError, TypeError, KeyError, JSONDecodeError)
@deal.has('network', 'read')
@deal.post(_CHECK_RETAINED_DATA_POST_12)
@deal.post(_CHECK_RETAINED_DATA_POST_13)
@deal.post(_CHECK_RETAINED_DATA_POST_14)
@deal.post(_CHECK_RETAINED_DATA_POST_15)
def retained_data() -> RetainedData:
    """Snapshot current Python/Dask data without calling a native simulator.

    Input contents are version-controlled and hashed at build time. This
    function checks that the source manifest describes a Dask experiment;
    it does not assert unchanged bytes from an earlier removed campaign.
    """
    # The retained file is decoded data, not a typed manifest until
    # checked. Only its schema discriminator is consumed here.
    raw_run: object = cast(
        object, json.loads(CAMPAIGN.read_text(encoding='utf-8')),
    )
    if not isinstance(raw_run, dict):
        raise ValueError('Expected a JSON object for the simulation manifest')
    run = cast(dict[object, object], raw_run)
    if run['schema'] != 'dask-simulation-reports-v1':
        raise ValueError('Expected the Python/Dask simulation source manifest')
    paths: list[Path] = []
    for project in sorted({row[0] for row in DOCUMENTS}):
        folder = ROOT.joinpath('analyses', project, 'simulation-data')
        # A draft may legitimately have no new numerical assets yet.
        if project == 'iq-test-differences' and not folder.exists():
            continue
        paths.extend(
            path
            for path in folder.iterdir()
            if path.is_file()
            and path.suffix in {'.csv', '.tex', '.json'}
            and not path.name.startswith('historical')
        )
    if len(paths) < 20:
        raise ValueError('Missing active Dask simulation assets')
    inputs: list[InputDigest] = [
        {'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(path)}
        for path in sorted(set(paths))
    ]
    return {
        'verified': True,
        'campaign_sha256': digest(CAMPAIGN),
        'run_schema': 'dask-simulation-reports-v1',
        'inputs': inputs,
    }


# Typed predicates for build_document; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
_CHECK_BUILD_DOCUMENT_PRE_01: Final[
    Callable[[tuple[str, str], RetainedData], bool | str]
] = (lambda document, retained: document in DOCUMENTS)

_CHECK_BUILD_DOCUMENT_PRE_02: Final[
    Callable[[tuple[str, str], object], bool | str]
] = (
    lambda document, retained: isinstance(retained, dict)
    and cast(Mapping[object, object], retained)['verified'] is True
)

_CHECK_BUILD_DOCUMENT_PRE_03: Final[
    Callable[[tuple[str, str], RetainedData], bool | str]
] = lambda document, retained: ROOT.joinpath(
    'analyses', document[0], document[1] + '.tex',
).is_file()

_CHECK_BUILD_DOCUMENT_POST_04: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
    and cast(Mapping[object, object], result)['xelatex'] is True
)

_CHECK_BUILD_DOCUMENT_POST_05: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: type(result['pages']) is int and 0 < result['pages'] < 200
)

_CHECK_BUILD_DOCUMENT_POST_06: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: len(result['sha256']) == 64
)

_CHECK_BUILD_DOCUMENT_POST_07: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: result['layout_diagnostics'] == []
)

_CHECK_BUILD_DOCUMENT_POST_08: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: result['document_class'] == 'scrbook'
    and result['toc']
    and result['final_ai_appendix']
)

_CHECK_BUILD_DOCUMENT_POST_09: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: result['author'] == 'Anders Hellström'
    and result['name_only_author'] is True
)

_CHECK_BUILD_DOCUMENT_ENSURE_10: Final[
    Callable[[tuple[str, str], RetainedData, ReportBuild], bool | str]
] = (
    lambda document, retained, result: result['project'] == document[0]
    and result['stem'] == document[1]
)

_CHECK_BUILD_DOCUMENT_POST_13: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: result['margin_mm'] == 16
)

_CHECK_BUILD_DOCUMENT_POST_14: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: len(result['actual_margins_pt']) == 4
)

_CHECK_BUILD_DOCUMENT_POST_15: Final[Callable[[ReportBuild], bool | str]] = (
    lambda result: result['required_packages'] == list(REQUIRED_PACKAGES)
)


@deal.pre(_CHECK_BUILD_DOCUMENT_PRE_01)
@deal.pre(_CHECK_BUILD_DOCUMENT_PRE_02)
@deal.pre(_CHECK_BUILD_DOCUMENT_PRE_03)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_04)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_05)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_06)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_07)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_08)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_09)
@deal.ensure(_CHECK_BUILD_DOCUMENT_ENSURE_10)
@deal.raises(
    OSError,
    ValueError,
    TypeError,
    StopIteration,
    subprocess.SubprocessError,
    CalledProcessError,
    TimeoutExpired,
)
@deal.has('network', 'read', 'write', 'syscall')
@deal.post(_CHECK_BUILD_DOCUMENT_POST_13)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_14)
@deal.post(_CHECK_BUILD_DOCUMENT_POST_15)
def build_document(
    document: tuple[str, str], retained: RetainedData,
) -> ReportBuild:
    """Typeset, check the final engine log, and render every page in a task.

    Each report has separate output/intermediate paths. Shared appendices are
    read-only inputs, so parallel builds cannot race on a generated asset.
    Build stdout is new revision evidence; the Dask simulation data is
    never overwritten by this document-only task. TeX diagnostics fail
    closed before an artifact is
    described as successfully rebuilt.
    """
    project, stem = document
    directory = ROOT.joinpath('analyses', project)
    evidence = RECORD.parent
    evidence.mkdir(parents=True, exist_ok=True)
    with evidence.joinpath(stem + '.build.txt').open(
        'w', encoding='utf-8',
    ) as stream:
        subprocess.run(
            [
                'latexmk',
                '-g',
                '-xelatex',
                '-outdir=output/pdf',
                '-interaction=nonstopmode',
                '-halt-on-error',
                stem + '.tex',
            ],
            cwd=directory,
            env={
                **os.environ,
                'BIBINPUTS': str(ROOT.joinpath('reporting'))
                + os.pathsep
                + str(directory)
                + os.pathsep,
            },
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=240,
        )
    log = directory.joinpath('output', 'pdf', stem + '.log').read_text(
        encoding='utf-8',
    )
    # Validate actual compiler inputs rather than trusting a comment or README.
    inputs = directory.joinpath('output', 'pdf', stem + '.fls').read_text(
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
    toc = directory.joinpath('output', 'pdf', stem + '.toc').read_text(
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
    pdf = directory.joinpath('output', 'pdf', stem + '.pdf')
    info = subprocess.run(
        ['pdfinfo', str(pdf)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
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
    title = subprocess.run(
        ['pdftotext', '-f', '1', '-l', '1', str(pdf), '-'],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
    # Check the author declaration as well as extracted text: a prefixed name
    # or a second role line is not an acceptable replacement for the author.
    source = directory.joinpath(stem + '.tex').read_text(encoding='utf-8')
    declarations = re.findall(r'\\author\{([^\n]*)\}', source)
    title_lines = [line.strip() for line in title.splitlines() if line.strip()]
    if (
        declarations != [r'\ProjectAuthor']
        or title_lines.count('Anders Hellström') != 1
    ):
        raise ValueError(
            'Author must be the name alone in source and title page: ' + stem,
        )
    pages = int(
        next(
            line.split(':', 1)[1]
            for line in info.splitlines()
            if line.startswith('Pages:')
        ),
    )
    render = directory.joinpath('tmp', 'pdfs', 'contextual-attribution', stem)
    render.mkdir(parents=True, exist_ok=True)
    # A shorter revised PDF must not leave a stale final page in visual QA.
    # Only this report's temporary, reproducible page images are removed.
    for stale in render.glob('page-*.png'):
        stale.unlink()
    subprocess.run(
        [
            'pdftoppm',
            '-scale-to',
            '1200',
            '-png',
            str(pdf),
            str(render.joinpath('page')),
        ],
        capture_output=True,
        check=True,
        timeout=180,
    )
    return {
        'project': project,
        'stem': stem,
        'pdf': pdf.relative_to(ROOT).as_posix(),
        'sha256': digest(pdf),
        'pages': pages,
        'xelatex': True,
        'layout_diagnostics': [],
        'document_class': 'scrbook',
        'required_packages': list(REQUIRED_PACKAGES),
        'toc': True,
        'final_ai_appendix': True,
        'margin_mm': 16,
        'actual_margins_pt': margins,
        'author': author,
        'name_only_author': True,
    }


# Typed predicates for record_revision; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
_CHECK_RECORD_REVISION_PRE_01: Final[
    Callable[[object, RetainedData, int], bool | str]
] = lambda results, retained, graph_tasks: isinstance(
    results, list,
) and 0 < len(
    cast(Sequence[object], results),
) <= len(
    DOCUMENTS,
)

_CHECK_RECORD_REVISION_PRE_02: Final[
    Callable[[list[ReportBuild], RetainedData, int], bool | str]
] = lambda results, retained, graph_tasks: all(
    (r['project'], r['stem']) in DOCUMENTS for r in results
)

_CHECK_RECORD_REVISION_PRE_03: Final[
    Callable[[list[ReportBuild], RetainedData, int], bool | str]
] = lambda results, retained, graph_tasks: len(
    {(r['project'], r['stem']) for r in results},
) == len(
    results,
)

_CHECK_RECORD_REVISION_PRE_04: Final[
    Callable[[list[ReportBuild], RetainedData, int], bool | str]
] = (
    lambda results, retained, graph_tasks: type(graph_tasks) is int
    and graph_tasks >= len(results) + 1
)

_CHECK_RECORD_REVISION_PRE_05: Final[
    Callable[[list[ReportBuild], RetainedData, int], bool | str]
] = (lambda results, retained, graph_tasks: retained['verified'] is True)

_CHECK_RECORD_REVISION_POST_06: Final[
    Callable[[RevisionRecord], bool | str]
] = (lambda result: result['schema'] == 'dask-python-report-build-v1')

_CHECK_RECORD_REVISION_POST_07: Final[
    Callable[[RevisionRecord], bool | str]
] = (lambda result: result['simulation_rerun'] is False)

_CHECK_RECORD_REVISION_POST_08: Final[
    Callable[[RevisionRecord], bool | str]
] = lambda result: bool(result['reports']) and all(
    len(r['sha256']) == 64 for r in result['reports']
)

_CHECK_RECORD_REVISION_ENSURE_09: Final[
    Callable[
        [list[ReportBuild], RetainedData, int, RevisionRecord], bool | str,
    ]
] = (
    lambda results, retained, graph_tasks, result: result['reports'] == results
    and result['graph_tasks'] == graph_tasks
)

_CHECK_RECORD_REVISION_ENSURE_10: Final[
    Callable[
        [list[ReportBuild], RetainedData, int, RevisionRecord], bool | str,
    ]
] = (
    lambda results, retained, graph_tasks, result: result['retained_dask_data']
    == retained
)

_CHECK_RECORD_REVISION_POST_13: Final[
    Callable[[RevisionRecord], bool | str]
] = (lambda result: result['scheduler'] == 'processes')

_CHECK_RECORD_REVISION_POST_14: Final[
    Callable[[RevisionRecord], bool | str]
] = (lambda result: result['matplotlib_used'] is False)

_CHECK_RECORD_REVISION_ENSURE_15: Final[
    Callable[
        [list[ReportBuild], RetainedData, int, RevisionRecord], bool | str,
    ]
] = lambda results, retained, graph_tasks, result: result[
    'dask_version'
] == version(
    'dask',
)


@deal.pre(_CHECK_RECORD_REVISION_PRE_01)
@deal.pre(_CHECK_RECORD_REVISION_PRE_02)
@deal.pre(_CHECK_RECORD_REVISION_PRE_03)
@deal.pre(_CHECK_RECORD_REVISION_PRE_04)
@deal.pre(_CHECK_RECORD_REVISION_PRE_05)
@deal.post(_CHECK_RECORD_REVISION_POST_06)
@deal.post(_CHECK_RECORD_REVISION_POST_07)
@deal.post(_CHECK_RECORD_REVISION_POST_08)
@deal.ensure(_CHECK_RECORD_REVISION_ENSURE_09)
@deal.ensure(_CHECK_RECORD_REVISION_ENSURE_10)
@deal.raises(OSError, ValueError, TypeError, KeyError, JSONDecodeError)
@deal.has('network', 'read', 'write')
@deal.post(_CHECK_RECORD_REVISION_POST_13)
@deal.post(_CHECK_RECORD_REVISION_POST_14)
@deal.ensure(_CHECK_RECORD_REVISION_ENSURE_15)
def record_revision(
    results: list[ReportBuild],
    retained: RetainedData,
    graph_tasks: int,
) -> RevisionRecord:
    """Hash document sources/outputs without relabeling old numerical draws."""
    if retained_data() != retained:
        raise ValueError('Dask numerical assets changed during document build')
    sources = list(ROOT.joinpath('reporting').glob('*.tex')) + list(
        ROOT.joinpath('reporting').glob('*.bib'),
    )
    # Hash the canonical templates as well as compatibility wrappers;
    # the wrappers alone cannot identify the actual typesetting inputs.
    sources += [BOOK_MANIFEST]
    sources += list(ROOT.joinpath('library', 'latex').glob('*.tex'))
    # The IQ discrepancy report also uses separately labeled offline evidence.
    sources += list(
        ROOT.joinpath(
            'analyses', 'iq-test-differences', 'offline-validation',
        ).glob('*.tex'),
    )
    sources += list(
        ROOT.joinpath(
            'analyses', 'iq-test-differences', 'offline-validation',
        ).glob('*.json'),
    )
    sources += [
        Path(__file__).resolve(),
        ROOT.joinpath('reporting', 'provenance.py'),
        ROOT.joinpath('library', 'python', 'statistics.py'),
        ROOT.joinpath('AGENTS.md'),
        ROOT.joinpath('requirements-dev.txt'),
    ]
    for project in sorted({item[0] for item in DOCUMENTS}):
        folder = ROOT.joinpath('analyses', project)
        sources += list(folder.glob('*.tex')) + list(folder.glob('*.bib'))
    record: RevisionRecord = {
        'schema': 'dask-python-report-build-v1',
        'date': '2026-11-16',
        'scheduler': 'processes',
        'dask_version': version('dask'),
        'graph_tasks': graph_tasks,
        'reports': results,
        'simulation_rerun': False,
        'matplotlib_used': False,
        'retained_dask_data': retained,
        'sources': [
            {'path': item.relative_to(ROOT).as_posix(), 'sha256': digest(item)}
            for item in sorted(set(sources))
        ],
    }
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    dump(RECORD, record)
    return record


# Typed predicates for main; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_R72_CHECK_MAIN_POST_06: Final[Callable[[int], bool | str]] = (
    lambda result: result != 0 or RECORD.is_file()
)

_R72_CHECK_MAIN_POST_07: Final[Callable[[int], bool | str]] = (
    lambda result: result == 0
)


# Typed predicates for main; input and result types mirror its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_main_pre(TypedDict):
    """Exact bound pre argument record for main."""

    argv: list[str] | None


_R75_CHECK_MAIN_PRE_01: Final[Callable[[_R75Bound_main_pre], bool | str]] = (
    lambda _: (
        _['argv'] is None
        or isinstance(cast(object, _['argv']), list)
        and all(
            isinstance(cast(object, arg), str) and '\x00' not in arg
            for arg in _['argv']
        )
    )
)

# Closed CLI frame checks remain independent of the supplied argument list.
_R77_MAIN_FRAME_01: Final[Callable[[object], bool]] = lambda _: ROOT.is_dir()
_R77_MAIN_FRAME_02: Final[Callable[[object], bool]] = (
    lambda _: CAMPAIGN.is_file()
)
_R77_MAIN_FRAME_03: Final[Callable[[object], bool]] = (
    lambda _: bool(DOCUMENTS) and len(DOCUMENTS) == 8
)
_R77_MAIN_FRAME_04: Final[Callable[[object], bool]] = (
    lambda _: RECORD.suffix == '.json'
)
_R77_MAIN_FRAME_05: Final[Callable[[object], bool]] = lambda _: all(
    isinstance(cast(object, document), tuple) and len(document) == 2
    for document in DOCUMENTS
)
_R77_MAIN_FRAME_06: Final[Callable[[object], bool]] = lambda _: all(
    ROOT.joinpath('analyses', project).is_dir() for project, _ in DOCUMENTS
)
_R77_MAIN_FRAME_07: Final[Callable[[object], bool]] = lambda _: ROOT.joinpath(
    'reporting', 'provenance.py',
).is_file()
_R77_MAIN_FRAME_08: Final[Callable[[object], bool]] = (
    lambda _: isinstance(cast(object, REQUIRED_PACKAGES), tuple)
    and len(REQUIRED_PACKAGES) >= 18
)
_R77_MAIN_FRAME_09: Final[Callable[[object], bool]] = lambda _: all(
    isinstance(cast(object, package), str) and bool(package)
    for package in REQUIRED_PACKAGES
)
_R77_MAIN_FRAME_10: Final[Callable[[object], bool]] = lambda _: all(
    ' ' not in package for package in REQUIRED_PACKAGES
)


@deal.pre(_R75_CHECK_MAIN_PRE_01)
@deal.pre(_R77_MAIN_FRAME_01)
@deal.pre(_R77_MAIN_FRAME_02)
@deal.pre(_R77_MAIN_FRAME_03)
@deal.pre(_R77_MAIN_FRAME_04)
# This output-side file obligation does not depend on the optional argv.
@deal.post(_R72_CHECK_MAIN_POST_06)
@deal.post(_R72_CHECK_MAIN_POST_07)
@deal.raises(
    OSError,
    ValueError,
    TypeError,
    KeyError,
    JSONDecodeError,
    StopIteration,
    IndexError,
    OverflowError,
    csv.Error,
    subprocess.SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    RuntimeError,
    SystemExit,
)
@deal.has('network', 'read', 'write', 'syscall', 'import', 'stdout', 'stderr')
@deal.pre(_R77_MAIN_FRAME_05)
@deal.pre(_R77_MAIN_FRAME_06)
@deal.pre(_R77_MAIN_FRAME_07)
@deal.pre(_R77_MAIN_FRAME_08)
@deal.pre(_R77_MAIN_FRAME_09)
@deal.pre(_R77_MAIN_FRAME_10)
def main(argv: list[str] | None = None) -> int:
    """Schedule the chosen documents from existing versioned Dask data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=2)
    parser.add_argument(
        '--simulations-only',
        action='store_true',
        help=(
            'Build the four simulation books; leave analytical PDFs '
            'untouched'
        ),
    )
    args = _RebuildArguments()
    parser.parse_args(argv, namespace=args)
    # Select simulation books by their canonical declared style, not filenames.
    documents = tuple(
        (project, stem)
        for project, stem, style in BOOK_ROWS
        if not args.simulations_only or style == 'simulation_style'
    )
    raw_retained: object = delayed(retained_data)()
    if not isinstance(raw_retained, Delayed):
        raise TypeError('Dask retained-data task must be Delayed')
    retained = raw_retained
    raw_builds: list[object] = [
        delayed(build_document)(document, retained) for document in documents
    ]
    if not all(isinstance(item, Delayed) for item in raw_builds):
        raise TypeError('Dask document graph must contain Delayed nodes')
    builds = cast(list[Delayed], raw_builds)
    # Retain the actual graph objects and the public variadic merge.
    # Validate high-level and low-level mapping graphs before combining
    # them. No graph is copied, flattened, or executed to count tasks.
    graph_parts = tuple(cast(object, item.dask) for item in builds)
    if not all(
        isinstance(graph, (HighLevelGraph, Mapping)) for graph in graph_parts
    ):
        raise TypeError('Dask document task graphs must be mappings')
    merge_graphs = cast(Callable[..., object], HighLevelGraph.merge)
    merged_graph = merge_graphs(*graph_parts)
    if not isinstance(merged_graph, HighLevelGraph):
        raise TypeError('Dask graph merge must return a HighLevelGraph')
    graph_tasks = len(merged_graph) + 1
    raw_terminal: object = delayed(record_revision)(
        builds, retained, graph_tasks,
    )
    if not isinstance(raw_terminal, Delayed):
        raise TypeError('Dask revision task must be Delayed')
    terminal = raw_terminal
    # Dask's external compute function lacks annotations in the pinned
    # version. Bind the actual scheduler and expose only the one-input,
    # tuple-result calling convention needed by this terminal task.
    execute = cast(
        Callable[[Delayed], object],
        partial(compute, scheduler='processes', num_workers=args.workers),
    )
    try:
        raw_record = execute(terminal)
        if not isinstance(raw_record, tuple):
            raise RuntimeError('Dask document revision must resolve a tuple')
        (record,) = cast(tuple[object, ...], raw_record)
    except RemoteException as error:
        raise RuntimeError(
            'Dask report build failed; inspect reporting/build-records '
            'build logs',
        ) from error
    if (
        not isinstance(record, dict)
        or cast(Mapping[object, object], record).get('schema')
        != 'dask-python-report-build-v1'
    ):
        raise RuntimeError(
            'Dask did not return the completed document revision manifest',
        )
    print(json.dumps(record, indent=2))
    return 0


if __name__ == '__main__':
    deal.enable(warn=False)
    raise SystemExit(main())

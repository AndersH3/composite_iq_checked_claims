"""Build simulation assets and XeLaTeX reports; hash completed campaigns.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Final,
    NamedTuple,
    cast,
)

import deal
from scipy import stats

from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
)
from library.python.statistics import pool_rows
from reporting.assets import (
    AssetBuild,
    AssetData,
    count_fields,
    numeric_fields,
    write_assets,
)
from reporting.block_simulations import ReferenceData
from reporting.document_layout import pdf_pages_from_info
from reporting.provenance import (
    CalledProcessError,
    InputDigest,
    SubprocessError,
    TimeoutExpired,
    digest,
    dump,
    render_report_pages,
    report_pdf_text,
    typeset_report,
)
from reporting.simulation_model import (
    PROJECTS,
    ROOT,
    SimulationConfig,
    SimulationPDF,
    SimulationRun,
)
from reporting.simulation_reference import _PolicyValidator5

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    'analyze_and_write',
    'build_report',
    'finalize_run',
]

# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator20 = (
    Callable[
        [str, list[dict[str, object]], ReferenceData, SimulationConfig],
        bool | str,
    ]
)
type _PolicyValidator21 = (
    Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
)


# Typed predicates for analyze_and_write; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyAnalyzeAndWrite(NamedTuple):
    """Immutable named validators for analyze and write."""

    pre_01: _PolicyValidator20 = lambda project, rows, reference, config: (
        project in PROJECTS
    )
    pre_02: Callable[
        [str, object, ReferenceData, SimulationConfig],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(rows, list) and bool(cast(Sequence[object], rows))
    )
    pre_03: Callable[
        [str, list[dict[str, object]], object, SimulationConfig],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(reference, dict)
        and cast(Mapping[object, object], reference)['project'] == project
    )
    ensure_04: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            result['project'] == project
        )
    )
    post_05: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and bool(cast(Mapping[object, object], result)['files'])
    )
    pre_08: Callable[
        [str, list[dict[str, object]], ReferenceData, object],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    )
    pre_10: _PolicyValidator20 = lambda project, rows, reference, config: (
        bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    )
    ensure_11: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: result['n_rows'] > 0
    )
    ensure_12: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            result['n_replicates'] == len(rows)
        )
    )
    ensure_13: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            len(result['files']) >= 3
        )
    )
    ensure_15: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            Path(
                result['directory'],
            ).name
            == 'simulation-data'
        )
    )


_DEAL_POLICY_15: Final[DealPolicyAnalyzeAndWrite] = DealPolicyAnalyzeAndWrite()


@dataclass(frozen=True, slots=True)
class DealPolicyAnalyzeAndWriteCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_09: _PolicyValidator20
    ensure_14: _PolicyValidator21


_DEAL_POLICY_15_COLLECTION: Final[
    DealPolicyAnalyzeAndWriteCollectionChecks
] = DealPolicyAnalyzeAndWriteCollectionChecks(
    pre_09=(
        lambda project, rows, reference, config: all(
            (
                isinstance(cast(object, row), dict)
                and row['project'] == project
                for row in rows
            ),
        )
    ),
    ensure_14=(
        lambda project, rows, reference, config, result: all(
            (Path(path).is_file() for path in result['files']),
        )
    ),
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_15.pre_01)
# Contract: Before call: (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_15.pre_02)
# Contract: Before call: (reference is an instance of dict; and
#   cast(Mapping[object, object], reference)['project'] equals project).
@deal.pre(_DEAL_POLICY_15.pre_03)
# Contract: Input/output relation: result['project'] equals project.
@deal.ensure(_DEAL_POLICY_15.ensure_04)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['files'] is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_15.post_05)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, OverflowError, csv.Error.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, OverflowError, csv.Error,
)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_15.pre_08)
# Contract: Before call: for every row in rows, (row is an instance of dict;
#   and row['project'] equals project).
@deal.pre(_DEAL_POLICY_15_COLLECTION.pre_09)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_15.pre_10)
# Contract: Input/output relation: result['n_rows'] is greater than 0.
@deal.ensure(_DEAL_POLICY_15.ensure_11)
# Contract: Input/output relation: result['n_replicates'] equals the number of
#   items in rows.
@deal.ensure(_DEAL_POLICY_15.ensure_12)
# Contract: Input/output relation: the number of items in result['files'] is at
#   least 3.
@deal.ensure(_DEAL_POLICY_15.ensure_13)
# Contract: Input/output relation: for every path in result['files'],
#   Path(path) is an existing file.
@deal.ensure(_DEAL_POLICY_15_COLLECTION.ensure_14)
# Contract: Input/output relation: Path(result['directory']).name equals
#   'simulation-data'.
@deal.ensure(_DEAL_POLICY_15.ensure_15)
def analyze_and_write(
    project: str,
    rows: list[dict[str, object]],
    reference: ReferenceData,
    config: SimulationConfig,
) -> AssetBuild:
    """Pool equal-design replicates and serialize assets as a terminal task."""
    pooled = pool_rows(project, rows)
    # Fail on gross implementation discrepancies, separately from the 95%
    # descriptive intervals printed in the reports. No seed is rerolled.
    for row in pooled:
        # Reuse the same checked projections as the report writers. The
        # pooled record is heterogeneous; numerical diagnostics must not
        # treat arbitrary JSON metadata as a mathematical operand.
        n = count_fields(row, ('n_samples',))['n_samples']
        if 'variance' in row:
            values = numeric_fields(
                row, ('mean_error_se', 'theory_variance', 'variance'),
            )
            if values['mean_error_se'] > float(stats.norm.isf(5e-11)):
                raise ValueError(
                    'Mean differs from its model beyond the fixed diagnostic',
                )
            v = values['theory_variance']
            pivot = (n - 1) * values['variance'] / v if v else 0
            if v and not float(stats.chi2.ppf(5e-11, n - 1)) <= pivot <= float(
                stats.chi2.isf(5e-11, n - 1),
            ):
                raise ValueError(
                    'Variance differs from the fixed chi-square diagnostic',
                )
        else:
            cells = count_fields(row, ('both', 'union_count'))
            probabilities = numeric_fields(
                row, ('theory_joint', 'theory_union'),
            )
            for count, probability in (
                (cells['both'], probabilities['theory_joint']),
                (cells['union_count'], probabilities['theory_union']),
            ):
                if (
                    float(stats.binomtest(count, n, probability).pvalue)
                    < 1e-10
                ):
                    raise ValueError(
                        'Event count differs from its fixed binomial '
                        'diagnostic',
                    )
    # Keep the full rows and configuration in the JSON evidence record;
    # the writer separately validates its public numeric projection.
    data: AssetData = {
        'pooled': pooled,
        'replicates': rows,
        'config': config,
        'sources': reference['sources'],
        'diagnostics_passed': True,
        'diagnostic_tail': 1e-10,
    }
    return write_assets(project, data)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator22 = Callable[[SimulationPDF], bool | str]


# Typed predicates for build_report; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyBuildReport(NamedTuple):
    """Immutable named validators for build report."""

    pre_01: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['project'] in PROJECTS
    )
    post_02: _PolicyValidator22 = lambda result: (
        isinstance(cast(object, result), dict) and result['pdf_pages'] > 0
    )
    post_03: _PolicyValidator22 = lambda result: (
        len(result['pdf_sha256']) == 64
    )
    post_04: _PolicyValidator22 = lambda result: result['xelatex'] is True
    post_07: _PolicyValidator22 = lambda result: result['project'] in PROJECTS
    post_08: _PolicyValidator22 = lambda result: result['pdf'].endswith('.pdf')
    post_09: _PolicyValidator22 = lambda result: result['pdf'].startswith(
        'analyses/',
    )
    post_10: _PolicyValidator22 = lambda result: result['pdf_sha256'].isascii()
    post_12: _PolicyValidator22 = lambda result: exact_python_int(
        result['pdf_pages'],
    )
    post_13: _PolicyValidator22 = lambda result: Path(
        ROOT.joinpath(result['pdf']),
    ).is_file()
    post_14: _PolicyValidator22 = lambda result: (
        set(result) == {'project', 'xelatex', 'pdf_pages', 'pdf_sha256', 'pdf'}
    )
    post_15: _PolicyValidator22 = lambda result: result['pdf_pages'] < 200


_DEAL_POLICY_16: Final[DealPolicyBuildReport] = DealPolicyBuildReport()


@dataclass(frozen=True, slots=True)
class DealPolicyBuildReportCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_11: _PolicyValidator22


_DEAL_POLICY_16_COLLECTION: Final[DealPolicyBuildReportCollectionChecks] = (
    DealPolicyBuildReportCollectionChecks(
        post_11=(
            lambda result: all(
                (
                    character in '0123456789abcdef'
                    for character in result['pdf_sha256']
                ),
            )
        ),
    )
)


# Contract: Before call: (result is an instance of dict; and
#   cast(Mapping[object, object], result)['project'] belongs to PROJECTS).
@deal.pre(_DEAL_POLICY_16.pre_01)
# Contract: On return: (result is an instance of dict; and result['pdf_pages']
#   is greater than 0).
@deal.post(_DEAL_POLICY_16.post_02)
# Contract: On return: the number of items in result['pdf_sha256'] equals 64.
@deal.post(_DEAL_POLICY_16.post_03)
# Contract: On return: result['xelatex'] is identical to True.
@deal.post(_DEAL_POLICY_16.post_04)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, TypeError, ValueError, SubprocessError,
#   CalledProcessError, TimeoutExpired, PermissionError, UnicodeDecodeError.
@deal.raises(
    OSError,
    FileNotFoundError,
    TypeError,
    ValueError,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    PermissionError,
    UnicodeDecodeError,
)
# Contract: Allow only these declared Deal effects: network, read, write,
#   syscall.
@deal.has('network', 'read', 'write', 'syscall')
# Contract: On return: result['project'] belongs to PROJECTS.
@deal.post(_DEAL_POLICY_16.post_07)
# Contract: On return: result['pdf'] ends with '.pdf'.
@deal.post(_DEAL_POLICY_16.post_08)
# Contract: On return: result['pdf'] starts with 'analyses/'.
@deal.post(_DEAL_POLICY_16.post_09)
# Contract: On return: result['pdf_sha256'] contains only ASCII characters.
@deal.post(_DEAL_POLICY_16.post_10)
# Contract: On return: for every character in result['pdf_sha256'], character
#   belongs to '0123456789abcdef'.
@deal.post(_DEAL_POLICY_16_COLLECTION.post_11)
# Contract: On return: result['pdf_pages'] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_16.post_12)
# Contract: On return: Path(ROOT.joinpath(result['pdf'])) is an existing file.
@deal.post(_DEAL_POLICY_16.post_13)
# Contract: On return: the set of result equals {'project', 'xelatex',
#   'pdf_pages', 'pdf_sha256', 'pdf'}.
@deal.post(_DEAL_POLICY_16.post_14)
# Contract: On return: result['pdf_pages'] is less than 200.
@deal.post(_DEAL_POLICY_16.post_15)
def build_report(result: AssetBuild) -> SimulationPDF:
    """Run XeLaTeX, BibTeX and Poppler after Dask writes assets."""
    project = result['project']
    stem = {
        PROJECTS[0]: 'hoeflin_simulations',
        PROJECTS[1]: 'towers_simulations',
        PROJECTS[2]: 'sequential_simulations',
    }[project]
    directory = ROOT.joinpath('analyses', project)
    log_directory = directory.joinpath('simulation-data')
    typeset_report(
        directory, ROOT.joinpath('reporting'), stem,
        log_directory.joinpath('build.log'), force=False,
    )
    pdf = directory.joinpath('output/pdf', stem + '.pdf')
    info = report_pdf_text(pdf, first_page=False).stdout
    pages = pdf_pages_from_info(pdf, info)
    render = directory.joinpath('tmp', 'pdfs', stem)
    render_report_pages(pdf, render, clean_stale=False)
    return {
        'project': project,
        'xelatex': True,
        'pdf_pages': pages,
        'pdf_sha256': digest(pdf),
        'pdf': str(pdf.relative_to(ROOT)),
    }


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator23 = Callable[[SimulationRun], bool | str]
type _PolicyValidator24 = (
    Callable[
        [
            list[AssetBuild | SimulationPDF],
            SimulationConfig,
            int,
            SimulationRun,
        ],
        bool | str,
    ]
)


# Typed predicates for finalize_run; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyFinalizeRun(NamedTuple):
    """Immutable named validators for finalize run."""

    pre_01: Callable[[object, SimulationConfig, int], bool | str] = (
        lambda results, config, task_count: (
            isinstance(results, list)
            and len(cast(Sequence[object], results)) == 3
        )
    )
    pre_02: Callable[
        [list[AssetBuild | SimulationPDF], object, int],
        bool | str,
    ] = lambda results, config, task_count: (
        isinstance(config, dict)
        and exact_python_int(task_count)
        and (task_count > 0)
    )
    post_03: _PolicyValidator23 = lambda result: (
        result['schema'] == 'dask-simulation-reports-v1'
    )
    post_04: _PolicyValidator23 = lambda result: (
        len(result['results']) == 3 and bool(result['outputs'])
    )
    ensure_05: _PolicyValidator24 = (
        lambda results, config, task_count, result: (
            result['config'] == config and result['results'] == results
        )
    )
    ensure_06: _PolicyValidator24 = (
        lambda results, config, task_count, result: (
            result['graph_tasks'] == task_count
        )
    )
    post_10: _PolicyValidator23 = lambda result: (
        result['matplotlib_used'] is False
    )
    post_11: _PolicyValidator23 = lambda result: len(result['sources']) > 0
    post_12: _PolicyValidator23 = lambda result: len(result['outputs']) > 0
    post_14: _PolicyValidator23 = lambda result: result['graph_tasks'] > 0


_DEAL_POLICY_17: Final[DealPolicyFinalizeRun] = DealPolicyFinalizeRun()


@dataclass(frozen=True, slots=True)
class DealPolicyFinalizeRunCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_07: _PolicyValidator23
    post_13: _PolicyValidator23
    post_15: _PolicyValidator23


_DEAL_POLICY_17_COLLECTION: Final[DealPolicyFinalizeRunCollectionChecks] = (
    DealPolicyFinalizeRunCollectionChecks(
        post_07=(
            lambda result: all(
                (
                    len(entry['sha256']) == 64
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
        post_13=(
            lambda result: all(
                (
                    entry['path'] and (not entry['path'].startswith('/'))
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
        post_15=(
            lambda result: all(
                (
                    set(entry) == {'path', 'sha256'}
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
    )
)


# Contract: Before call: (results is an instance of list; and the number of
#   items in results equals 3).
@deal.pre(_DEAL_POLICY_17.pre_01)
# Contract: Before call: (config is an instance of dict; and task_count has the
#   exact built-in integer type; and task_count is greater than 0).
@deal.pre(_DEAL_POLICY_17.pre_02)
# Contract: On return: result['schema'] equals 'dask-simulation-reports-v1'.
@deal.post(_DEAL_POLICY_17.post_03)
# Contract: On return: (the number of items in result['results'] equals 3; and
#   result['outputs'] is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_17.post_04)
# Contract: Input/output relation: (result['config'] equals config; and
#   result['results'] equals results).
@deal.ensure(_DEAL_POLICY_17.ensure_05)
# Contract: Input/output relation: result['graph_tasks'] equals task_count.
@deal.ensure(_DEAL_POLICY_17.ensure_06)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], the number of items in entry['sha256'] equals 64.
@deal.post(_DEAL_POLICY_17_COLLECTION.post_07)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError.
@deal.raises(OSError, ValueError, TypeError)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Contract: On return: result['matplotlib_used'] is identical to False.
@deal.post(_DEAL_POLICY_17.post_10)
# Contract: On return: the number of items in result['sources'] is greater than
#   0.
@deal.post(_DEAL_POLICY_17.post_11)
# Contract: On return: the number of items in result['outputs'] is greater than
#   0.
@deal.post(_DEAL_POLICY_17.post_12)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], (entry['path'] is truthy; and it is not the case that
#   entry['path'] starts with '/').
@deal.post(_DEAL_POLICY_17_COLLECTION.post_13)
# Contract: On return: result['graph_tasks'] is greater than 0.
@deal.post(_DEAL_POLICY_17.post_14)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], the set of entry equals {'path', 'sha256'}.
@deal.post(_DEAL_POLICY_17_COLLECTION.post_15)
def finalize_run(
    results: list[AssetBuild | SimulationPDF],
    config: SimulationConfig,
    task_count: int,
) -> SimulationRun:
    """Hash the actual source/data/PDF artifacts in the final Dask task.

    This manifest is excluded from its own output list to avoid a circular
    self-hash. Python source, configuration and Dask data are hashed directly.
    Fresh figures are TeX/PGFPlots output; no plotting runtime is imported.
    """
    source_paths = (
        list(ROOT.joinpath('reporting').glob('*.py'))
        + list(ROOT.joinpath('reporting').glob('*.tex'))
        + list(ROOT.joinpath('reporting').glob('*.bib'))
    )
    # Include the implementations behind the shared reporting imports.
    source_paths += list(ROOT.joinpath('library', 'python').glob('*.py'))
    source_paths += list(ROOT.joinpath('library', 'latex').glob('*.tex'))
    source_paths += [ROOT.joinpath('requirements-dev.txt')]
    # The run configuration identifies the byte snapshot used to select
    # roots. Reject an edited catalog rather than hash a different one as
    # though its values had generated these draws.
    seed_source: InputDigest = {
        'path': RANDOM_SEED_PATH.relative_to(ROOT).as_posix(),
        'sha256': digest(RANDOM_SEED_PATH),
    }
    if seed_source != config['seed_source']:
        raise ValueError('Random seed catalog changed during simulation')
    output_paths: list[Path] = []
    for project in PROJECTS:
        directory = ROOT.joinpath('analyses', project)
        source_paths += list(directory.glob('*simulations.tex'))
        output_paths += [
            path
            for path in directory.joinpath('simulation-data').iterdir()
            if path.is_file()
        ]
    for result in results:
        if 'pdf' in result:
            # TypedDict union membership alone need not narrow the value.
            # Reject an invalid resolved PDF path rather than coerce it.
            pdf_path = cast(Mapping[str, object], result).get('pdf')
            if not isinstance(pdf_path, str):
                raise TypeError('Resolved PDF path must be a string')
            output_paths.append(ROOT.joinpath(pdf_path))
    # Contextualize the digest records individually before appending the
    # already typed seed entry. A mixed dict/TypedDict list expression
    # loses the InputDigest schema in strict Mypy.
    source_digests: list[InputDigest] = [
        {'path': str(path.relative_to(ROOT)), 'sha256': digest(path)}
        for path in sorted(set(source_paths))
    ]
    source_digests.append(seed_source)
    record: SimulationRun = {
        'schema': 'dask-simulation-reports-v1',
        'config': config,
        'graph_tasks': task_count,
        'results': results,
        'matplotlib_used': False,
        'sources': source_digests,
        'outputs': [
            {'path': str(path.relative_to(ROOT)), 'sha256': digest(path)}
            for path in sorted(set(output_paths))
        ],
    }
    dump(ROOT.joinpath('reporting', 'run.json'), record)
    return record

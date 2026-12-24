"""Publish Dask simulation records through contracted common table writers.

Preserve every numerical value and the original output schemas and
publication boundaries. No simulation or nested Dask compute occurs here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import exact_python_int, finite_real
from reporting.asset_discussion import (
    NarrativeInputs,
    append_seed_provenance,
    hoeflin_discussion,
    sequential_discussion,
    towers_discussion,
)
from reporting.asset_event_tables import (
    write_towers_tables,
)
from reporting.asset_formatting import (
    PROJECTS,
    AssetBuild,
    AssetData,
    ObjectValidator,
    ScalarCell,
    ScalarRow,
    count_fields,
    format_number,
    numeric_fields,
    public_scalar_rows,
    write_csv,
    write_table,
)
from reporting.asset_moment_tables import (
    write_hoeflin_tables,
    write_sequential_tables,
)

__all__ = [
    'AssetData',
    'AssetBuild',
    'ScalarRow',
    'ScalarCell',
    'PROJECTS',
    'format_number',
    'write_csv',
    'write_table',
    'public_scalar_rows',
    'numeric_fields',
    'count_fields',
    'write_hoeflin_tables',
    'write_towers_tables',
    'write_sequential_tables',
    'write_assets',
]


ROOT = Path(__file__).resolve().parents[1]


class _AssetDiagnostics(NamedTuple):
    """Validated diagnostics for report macros, in historical field order."""

    max_mean: float
    max_event: float
    sd_ratios: list[float]
    variance_ratios: list[float]


# Validate only the public scalar projection and diagnostic domain here.
# The containing writer independently checks the original report configuration.
_DiagnosticPre = Callable[[list[ScalarRow], list[ScalarRow]], bool | str]
_DiagnosticEnsure = Callable[
    [list[ScalarRow], list[ScalarRow], _AssetDiagnostics], bool | str,
]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator13 = Callable[[_AssetDiagnostics], bool | str]


class DealPolicyAssetDiagnostics(NamedTuple):
    """Immutable named validators for asset diagnostics."""

    pooled: _DiagnosticPre = lambda pooled, replicas: bool(pooled)
    replicas: _DiagnosticPre = lambda pooled, replicas: bool(replicas)
    type: ObjectValidator = lambda result: isinstance(
        result, _AssetDiagnostics,
    )
    mean: _PolicyValidator13 = lambda result: (
        finite_real(result.max_mean) and result.max_mean >= 0
    )
    event: _PolicyValidator13 = lambda result: (
        finite_real(result.max_event) and result.max_event >= result.max_mean
    )


_DEAL_POLICY_12: Final[DealPolicyAssetDiagnostics] = (
    DealPolicyAssetDiagnostics()
)


@dataclass(frozen=True, slots=True)
class DealPolicyAssetDiagnosticsInputAndRatioDomain:
    """Typed input and ratio domain predicates."""

    pooled_keys: _DiagnosticPre
    replica_keys: _DiagnosticPre
    sd: _PolicyValidator13
    variance: _PolicyValidator13
    sd_count: _DiagnosticEnsure
    variance_count: _DiagnosticEnsure


_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN: Final[
    DealPolicyAssetDiagnosticsInputAndRatioDomain
] = DealPolicyAssetDiagnosticsInputAndRatioDomain(
    pooled_keys=(
        lambda pooled, replicas: all(
            (not key.startswith('_') for row in pooled for key in row),
        )
    ),
    replica_keys=(
        lambda pooled, replicas: all(
            (not key.startswith('_') for row in replicas for key in row),
        )
    ),
    sd=(lambda result: all(value >= 0 for value in result.sd_ratios)),
    variance=(
        lambda result: all(
            (value >= 0 for value in result.variance_ratios),
        )
    ),
    sd_count=(
        lambda pooled, replicas, result: (
            len(result.sd_ratios)
            == sum(
                (
                    finite_real(value) and value > 0
                    for value in (row.get('theory_sd_iq', 0) for row in pooled)
                ),
            )
        )
    ),
    variance_count=(
        lambda pooled, replicas, result: (
            len(result.variance_ratios)
            == sum(
                (
                    finite_real(value) and value > 0
                    for value in (
                        row.get('theory_variance', 1)
                        for row in pooled
                        if 'variance' in row
                    )
                ),
            )
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyAssetDiagnosticsErrorExtrema:
    """Typed error extrema predicates."""

    pooled_bound: _DiagnosticEnsure
    pooled_attained: _DiagnosticEnsure
    replica_bound: _DiagnosticEnsure
    event_attained: _DiagnosticEnsure


_DEAL_POLICY_12_ERROR_EXTREMA: Final[
    DealPolicyAssetDiagnosticsErrorExtrema
] = DealPolicyAssetDiagnosticsErrorExtrema(
    pooled_bound=(
        lambda pooled, replicas, result: all(
            (
                finite_real(value) and abs(float(value)) <= result.max_mean
                for value in (row.get('mean_error_se', 0) for row in pooled)
            ),
        )
    ),
    pooled_attained=(
        lambda pooled, replicas, result: any(
            (
                finite_real(value) and abs(float(value)) == result.max_mean
                for value in (row.get('mean_error_se', 0) for row in pooled)
            ),
        )
    ),
    replica_bound=(
        lambda pooled, replicas, result: all(
            (
                finite_real(value) and abs(float(value)) <= result.max_event
                for value in (row.get('mean_error_se', 0) for row in replicas)
            ),
        )
    ),
    event_attained=(
        lambda pooled, replicas, result: (
            result.max_event == result.max_mean
            or any(
                (
                    finite_real(value)
                    and abs(float(value)) == result.max_event
                    for value in (
                        row.get('mean_error_se', 0) for row in replicas
                    )
                ),
            )
        )
    ),
)


# Contract: Before call: pooled is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_12.pooled)
# Contract: Before call: replicas is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_12.replicas)
# Contract: Before call: for every row in pooled, then key in row, it is not
#   the case that key starts with '_'.
@deal.pre(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.pooled_keys)
# Contract: Before call: for every row in replicas, then key in row, it is not
#   the case that key starts with '_'.
@deal.pre(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.replica_keys)
# Contract: On return: result is an instance of _AssetDiagnostics.
@deal.post(_DEAL_POLICY_12.type)
# Contract: On return: (result.max_mean is finite and real-valued; and
#   result.max_mean is at least 0).
@deal.post(_DEAL_POLICY_12.mean)
# Contract: On return: (result.max_event is finite and real-valued; and
#   result.max_event is at least result.max_mean).
@deal.post(_DEAL_POLICY_12.event)
# Contract: On return: for every value in result.sd_ratios, value is at least
#   0.
@deal.post(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.sd)
# Contract: On return: for every value in result.variance_ratios, value is at
#   least 0.
@deal.post(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.variance)
# Contract: Input/output relation: the number of items in result.sd_ratios
#   equals the sum of (finite_real(value) and value > 0 for value in
#   (row.get('theory_sd_iq', 0) for row in pooled)).
@deal.ensure(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.sd_count)
# Contract: Input/output relation: the number of items in
#   result.variance_ratios equals the sum of (finite_real(value) and value > 0
#   for value in (row.get('theory_variance', 1) for row in pooled if 'variance'
#   in row)).
@deal.ensure(_DEAL_POLICY_12_INPUT_AND_RATIO_DOMAIN.variance_count)
# Contract: Input/output relation: for every value in (row.get('mean_error_se',
#   0) for row in pooled), (value is finite and real-valued; and the absolute
#   value of float(value) is at most result.max_mean).
@deal.ensure(_DEAL_POLICY_12_ERROR_EXTREMA.pooled_bound)
# Contract: Input/output relation: for at least one value in
#   (row.get('mean_error_se', 0) for row in pooled), (value is finite and
#   real-valued; and the absolute value of float(value) equals
#   result.max_mean).
@deal.ensure(_DEAL_POLICY_12_ERROR_EXTREMA.pooled_attained)
# Contract: Input/output relation: for every value in (row.get('mean_error_se',
#   0) for row in replicas), (value is finite and real-valued; and the absolute
#   value of float(value) is at most result.max_event).
@deal.ensure(_DEAL_POLICY_12_ERROR_EXTREMA.replica_bound)
# Contract: Input/output relation: if result.max_event differs from
#   result.max_mean, then for at least one value in (row.get('mean_error_se',
#   0) for row in replicas), (value is finite and real-valued; and the absolute
#   value of float(value) equals result.max_event).
@deal.ensure(_DEAL_POLICY_12_ERROR_EXTREMA.event_attained)
# Contract: Permit only these exception types to escape: TypeError, ValueError,
#   KeyError, OverflowError.
@deal.raises(TypeError, ValueError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def _asset_diagnostics(
    pooled: list[ScalarRow], replicas: list[ScalarRow],
) -> _AssetDiagnostics:
    """Summarize standardized errors and relative model discrepancies.

    Apply the existing absent-field defaults, preserving arithmetic order,
    and reject malformed present diagnostics. No publication or file writing
    occurs in this numerical stage; its results are used for display only.
    """
    # Preserve the historical defaults only for absent diagnostic fields.
    # An explicitly present malformed value is not an absent observation.
    pooled_errors: list[float] = []
    replica_errors: list[float] = []
    for rows, errors in ((pooled, pooled_errors), (replicas, replica_errors)):
        for row in rows:
            error = row.get('mean_error_se', 0)
            if not finite_real(error):
                raise TypeError('Mean-error diagnostic requires a finite real')
            errors.append(abs(float(error)))
    error_maxima = (max(pooled_errors), max(pooled_errors + replica_errors))
    ratios: list[float] = []
    variance_ratios: list[float] = []
    for row in pooled:
        target_sd = row.get('theory_sd_iq', 0)
        if not finite_real(target_sd):
            raise TypeError('Theoretical IQ SD requires a finite real')
        if target_sd > 0:
            sd = numeric_fields(row, ('sd_iq',))['sd_iq']
            ratios.append(abs(float(sd) / float(target_sd) - 1))
        if 'variance' in row:
            target_variance = row.get('theory_variance', 1)
            if not finite_real(target_variance):
                raise TypeError('Theoretical variance requires a finite real')
            if target_variance > 0:
                variance = numeric_fields(row, ('variance',))['variance']
                variance_ratios.append(
                    abs(float(variance) / float(target_variance) - 1),
                )
    return _AssetDiagnostics(*error_maxima, ratios, variance_ratios)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator14 = Callable[[str, AssetData], bool | str]
type _PolicyValidator15 = Callable[[str, AssetData, AssetBuild], bool | str]


# Typed predicates for write_assets: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyWriteAssets(NamedTuple):
    """Immutable named validators for write assets."""

    pre_01: Callable[[object, AssetData], bool | str] = lambda project, data: (
        isinstance(project, str) and project in PROJECTS
    )
    pre_02: Callable[[str, object], bool | str] = lambda project, data: (
        isinstance(data, dict)
        and {'pooled', 'replicates', 'config'}
        <= cast(Mapping[object, object], data).keys()
    )
    post_01: ObjectValidator = lambda result: (
        isinstance(result, dict)
        and set(cast(Mapping[object, object], result).keys())
        == {'project', 'directory', 'files', 'n_rows', 'n_replicates'}
    )
    ensure_01: _PolicyValidator15 = lambda project, data, result: (
        result['project'] == project
        and result['n_rows'] == len(data['pooled'])
        and (result['n_replicates'] == len(data['replicates']))
    )
    ensure_02: _PolicyValidator15 = lambda project, data, result: (
        Path(result['directory'])
        == ROOT.joinpath('analyses', project, 'simulation-data')
    )
    ensure_03: _PolicyValidator15 = lambda project, data, result: (
        len(result['files']) >= 3
    )
    ensure_07: _PolicyValidator15 = lambda project, data, result: (
        result['n_rows'] > 0 and result['n_replicates'] > 0
    )


_DEAL_POLICY_13: Final[DealPolicyWriteAssets] = DealPolicyWriteAssets()


@dataclass(frozen=True, slots=True)
class DealPolicyWriteAssetsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_03: _PolicyValidator14
    pre_04: _PolicyValidator14
    post_02: Callable[[AssetBuild], bool | str]
    ensure_04: _PolicyValidator15
    ensure_05: _PolicyValidator15
    ensure_06: _PolicyValidator15


_DEAL_POLICY_13_COLLECTION: Final[DealPolicyWriteAssetsCollectionChecks] = (
    DealPolicyWriteAssetsCollectionChecks(
        pre_03=(
            lambda project, data: all(
                (
                    isinstance(rows, list)
                    and bool(rows)
                    and all((isinstance(row, dict) for row in rows))
                    for rows in (data['pooled'], data['replicates'])
                ),
            )
        ),
        pre_04=(
            lambda project, data: (
                isinstance(data['config'], dict)
                and all(
                    (
                        exact_python_int(value) and value > 0
                        for value in (
                            data['config']['trials'],
                            data['config']['replicates'],
                            data['config']['chunk'],
                        )
                    ),
                )
            )
        ),
        post_02=(
            lambda result: (
                bool(result['files'])
                and len(result['files']) == len(set(result['files']))
                and all(Path(path).is_file() for path in result['files'])
            )
        ),
        ensure_04=(
            lambda project, data, result: all(
                (
                    Path(path).is_relative_to(Path(result['directory']))
                    for path in result['files']
                ),
            )
        ),
        ensure_05=(
            lambda project, data, result: any(
                (
                    Path(path).name == 'summary.json'
                    for path in result['files']
                ),
            )
        ),
        ensure_06=(
            lambda project, data, result: all(
                (
                    Path(path).suffix in {'.csv', '.tex', '.json'}
                    for path in result['files']
                ),
            )
        ),
    )
)


# Contract: Before call: (project is an instance of str; and project belongs to
#   PROJECTS).
@deal.pre(_DEAL_POLICY_13.pre_01)
# Contract: Before call: (data is an instance of dict; and {'pooled',
#   'replicates', 'config'} is at most the keys of data).
@deal.pre(_DEAL_POLICY_13.pre_02)
# Contract: Before call: for every rows in (data['pooled'],
#   data['replicates']), (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero); and for every row in rows, row is an instance of
#   dict).
@deal.pre(_DEAL_POLICY_13_COLLECTION.pre_03)
# Contract: Before call: (data['config'] is an instance of dict; and for every
#   value in (data['config']['trials'], data['config']['replicates'],
#   data['config']['chunk']), (value has the exact built-in integer type; and
#   value is greater than 0)).
@deal.pre(_DEAL_POLICY_13_COLLECTION.pre_04)
# Contract: On return: (result is an instance of dict; and the set of the keys
#   of result equals {'project', 'directory', 'files', 'n_rows',
#   'n_replicates'}).
@deal.post(_DEAL_POLICY_13.post_01)
# Contract: Input/output relation: (result['project'] equals project; and
#   result['n_rows'] equals the number of items in data['pooled']; and
#   result['n_replicates'] equals the number of items in data['replicates']).
@deal.ensure(_DEAL_POLICY_13.ensure_01)
# Contract: Input/output relation: Path(result['directory']) equals
#   ROOT.joinpath('analyses', project, 'simulation-data').
@deal.ensure(_DEAL_POLICY_13.ensure_02)
# Contract: On return: (result['files'] is truthy (nonempty or nonzero); and
#   the number of items in result['files'] equals the number of items in the
#   set of result['files']; and for every path in result['files'], Path(path)
#   is an existing file).
@deal.post(_DEAL_POLICY_13_COLLECTION.post_02)
# Formatting can overflow when converting out-of-domain numeric fields.
# Keep the public writer aligned with its project-specific helpers and
# the enclosing simulation publication task, which already allows this.
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, csv.Error, OverflowError.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Input/output relation: the number of items in result['files'] is at
#   least 3.
@deal.ensure(_DEAL_POLICY_13.ensure_03)
# Contract: Input/output relation: for every path in result['files'],
#   Path(path) lies within Path(result['directory']).
@deal.ensure(_DEAL_POLICY_13_COLLECTION.ensure_04)
# Contract: Input/output relation: for at least one path in result['files'],
#   Path(path).name equals 'summary.json'.
@deal.ensure(_DEAL_POLICY_13_COLLECTION.ensure_05)
# Contract: Input/output relation: for every path in result['files'],
#   Path(path).suffix belongs to {'.csv', '.tex', '.json'}.
@deal.ensure(_DEAL_POLICY_13_COLLECTION.ensure_06)
# Contract: Input/output relation: (result['n_rows'] is greater than 0; and
#   result['n_replicates'] is greater than 0).
@deal.ensure(_DEAL_POLICY_13.ensure_07)
def write_assets(project: str, data: AssetData) -> AssetBuild:
    """Create the report's CSV/TeX/JSON assets from the Dask terminal record.

    Every report retains its Dask-pooled and replicate CSVs and its
    full numerical configuration. The printed tables are tailored selections,
    with population/conditional labels and trial denominators kept explicit.
    This is an output boundary, rather than a new statistical calculator.
    """
    config = data['config']
    trials, replicate_count, chunk = (
        config['trials'],
        config['replicates'],
        config['chunk'],
    )
    # Do not rely on enabled decorators to narrow untrusted JSON values.
    # The three count fields must be exact positive Python integers.
    if (
        not exact_python_int(trials)
        or not exact_python_int(replicate_count)
        or not exact_python_int(chunk)
    ):
        raise TypeError('Report simulation counts must be Python integers')
    if min(trials, replicate_count, chunk) <= 0:
        raise ValueError('Report simulation counts must be positive')
    directory = ROOT.joinpath('analyses', project, 'simulation-data')
    directory.mkdir(parents=True, exist_ok=True)
    directory.joinpath('summary.json').write_text(
        json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )
    # Private per-case metadata is retained losslessly in summary.json. Plot
    # CSVs contain scalar fields only: PGFPlots is not a general JSON decoder.
    pooled = public_scalar_rows(data['pooled'])
    replicas = public_scalar_rows(data['replicates'])
    write_csv(directory.joinpath('replicate-records.csv'), replicas)
    diagnostics = _asset_diagnostics(pooled, replicas)
    # Each project writes its original tables and computes its narrative
    # before adding common seed provenance and diagnostic macros.
    narrative = NarrativeInputs(
        directory, pooled, replicas, config, diagnostics.sd_ratios,
    )
    if project == 'hoeflin-ferguson':
        narrative_result = hoeflin_discussion(narrative)
    elif project == 'towers-multiple-test-admissions':
        narrative_result = towers_discussion(narrative)
    else:
        narrative_result = sequential_discussion(narrative)
    discussion = append_seed_provenance(
        narrative_result.discussion, config, replicate_count,
    )
    directory.joinpath('results-discussion.tex').write_text(
        discussion, encoding='utf-8',
    )

    # Counts use plain TeX thin spaces so the same macro is valid in prose or
    # mathematics. Scalar diagnostics retain ordinary decimal displays.
    macros = {
        'SimTrials': f'{trials:,}'.replace(',', r'\,'),
        'SimReplicates': str(replicate_count),
        'SimPooledTrials': f'{trials * replicate_count:,}'.replace(',', r'\,'),
        'SimChunk': f'{chunk:,}'.replace(',', r'\,'),
        'SimMaxMeanSE': f'{diagnostics.max_mean:.3f}',
        'SimMaxVarianceRatio': (
            f'{max(diagnostics.variance_ratios, default=0):.6f}'
        ),
        'SimRareMin': str(narrative_result.rare_min),
        'SimRareMax': str(narrative_result.rare_max),
        'SimMaxEventSE': f'{diagnostics.max_event:.3f}',
        'SimMaxSDRelativeError': (
            f'{max(diagnostics.sd_ratios, default=0):.6f}'
        ),
    }
    directory.joinpath('macros.tex').write_text(
        '% Computed by the Dask report task; display rounding only.\n'
        + ''.join(
            '\\newcommand{\\' + key + '}{' + value + '}\n'
            for key, value in macros.items()
        ),
        encoding='utf-8',
    )
    files = sorted(
        str(path)
        for path in directory.iterdir()
        if path.is_file() and path.suffix in {'.csv', '.tex', '.json'}
    )
    return {
        'project': project,
        'directory': str(directory),
        'files': files,
        'n_rows': len(pooled),
        'n_replicates': len(replicas),
    }


# Preserve the earlier internal spellings for downstream callers; the
# shared reporting interfaces above are now explicitly public.
_numeric_fields = numeric_fields
_count_fields = count_fields

"""Publish Dask simulation records through contracted common table writers.

Preserve every numerical value and the original output schemas and
publication boundaries. No simulation or nested Dask compute occurs here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import exact_python_int, finite_real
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
    max_mean, max_event, ratios, variance_ratios = _asset_diagnostics(
        pooled, replicas,
    )
    rare_min, rare_max = 0, 0

    # Generate each narrative in the same branch as its tables. This keeps
    # the calibrated and rare-event records scoped to the Towers branch
    # and makes their definite assignment explicit without dummy records.
    # A changed trial count or seed configuration cannot leave stale text.
    if project == 'hoeflin-ferguson':
        write_hoeflin_tables(directory, pooled, replicas, config)
        # Hoeflin's narrative concerns the eight pooled battery sizes,
        # not the individual replicate counts used by the Towers writer.
        rare_counts = [
            count_fields(row, ('count_rare',))['count_rare'] for row in pooled
        ]
        rare_min, rare_max = min(rare_counts), max(rare_counts)
        first = next(row for row in pooled if row['n'] == 1)
        last = next(row for row in pooled if row['n'] == 1000)
        first_numbers = numeric_fields(first, ('mse',))
        last_numbers = numeric_fields(last, ('mse', 'observed_sd'))
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + 'At $n=1$ and $n=1000$, the observed factor-prediction MSEs are '
            + format_number(first_numbers['mse'])
            + ' and '
            + format_number(last_numbers['mse'])
            + ', respectively. The raw-mean SD at $n=1000$ is '
            + format_number(last_numbers['observed_sd'])
            + (
                r', close to its positive correlation floor $\sqrt{0.6}$; '
                r'the decreasing MSE concerns recovery of the simulated '
                r'factor, not removal of population differences. '
            )
            + 'The pooled rare count ranges from '
            + str(rare_min)
            + ' to '
            + str(rare_max)
            + (
                r' across the eight coupled sizes. A count on this scale '
                r'is sensitive to individual extreme draws; the exact '
                r'intervals quantify that uncertainty. The shared draws '
                r'prevent adding these eight counts as independent '
                r'evidence.'
            )
            + '\n'
        )
    elif project == 'towers-multiple-test-admissions':
        calibrated, rare_case, rare_min, rare_max = write_towers_tables(
            directory, pooled, replicas,
        )
        nominal = next(row for row in pooled if row['label'] == 'E2')
        nominal_numbers = numeric_fields(nominal, ('union',))
        calibrated_numbers = numeric_fields(
            calibrated,
            (
                'union_low',
                'theory_union',
                'union_high',
                'union',
                'mean_error_se',
            ),
        )
        target_inside = (
            calibrated_numbers['union_low']
            <= calibrated_numbers['theory_union']
            <= calibrated_numbers['union_high']
        )
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + 'The nominal E2 rule admits '
            + str(nominal['union_count'])
            + ' of '
            + str(nominal['n_samples'])
            + ' pairs ('
            + format_number(100 * nominal_numbers['union'], 4)
            + r'\%), while OR2 admits '
            + str(calibrated['union_count'])
            + ' ('
            + format_number(100 * calibrated_numbers['union'], 4)
            + r'\%). The latter is '
            + format_number(calibrated_numbers['mean_error_se'], 3)
            + (
                ' binomial standard errors from its fixed model target. '
                'The target '
            )
            + ('is inside' if target_inside else 'is outside')
            + (
                r" this run's displayed 95\% Wilson interval. Such a "
                r'pointwise interval can miss a known target in a '
                r'correctly specified simulation; the much more '
                r'conservative, predeclared implementation diagnostic '
                r'still passes. The cutoff and seeds were not retuned.'
            )
            + '\n\n'
            + 'For Rare, '
            + str(rare_case['both'])
            + ' joint passes occur among '
            + str(rare_case['marginal_a'])
            + (
                ' passers of A. Thus the conditional estimate is based on '
                'that small actual denominator, not the full '
            )
            + str(rare_case['n_samples'])
            + (
                ' pairs. The conditional interval and the separate exact '
                'joint interval make the loss of rare-event precision '
                'visible.'
            )
            + '\n'
        )
    else:
        write_sequential_tables(directory, pooled, replicas, config)
        selected = next(
            row
            for row in pooled
            if row['r'] == 2
            and row['k'] == 10
            and row['mode'] == 'conditional'
        )
        limit = next(
            row
            for row in pooled
            if row['r'] == 1 and row['mode'] == 'conditional_limit'
        )
        selected_numbers = numeric_fields(
            selected, ('mean_iq', 'sd_iq', 'theory_mean_iq', 'theory_sd_iq'),
        )
        limit_numbers = numeric_fields(limit, ('mean_iq', 'mean_error_se'))
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + (
                'With two observed IQ-150 scores and ten future scores, '
                'the simulated actual-mean centre is '
            )
            + format_number(selected_numbers['mean_iq'], 4)
            + ' IQ and its outcome SD is '
            + format_number(selected_numbers['sd_iq'], 4)
            + ' IQ, compared with targets '
            + format_number(selected_numbers['theory_mean_iq'], 4)
            + ' and '
            + format_number(selected_numbers['theory_sd_iq'], 4)
            + (
                '. These SD units describe a single actual mean, not its '
                'Monte Carlo estimation error. '
            )
            + 'For the one-start limiting law, the observed centre '
            + format_number(limit_numbers['mean_iq'], 4)
            + ' differs from target 130 by '
            + format_number(limit_numbers['mean_error_se'], 3)
            + (
                ' Monte Carlo standard errors. This small '
                'centre-estimation discrepancy is distinct from the '
                'limiting outcome SD of approximately 7.35 IQ\\@. '
                'The largest '
                'relative SD discrepancy over all laws is '
            )
            + format_number(100 * max(ratios, default=0), 4)
            + (
                r'\%; pointwise 95\% intervals are not simultaneous '
                r'guarantees across all 24 laws.'
            )
            + '\n'
        )
    # Catalog provenance belongs to the generated discussion, not to a
    # manually edited seed label. Historical and small test records without
    # a catalog retain their original byte representation.
    seed_source = config.get('seed_source')
    if seed_source is not None:
        seed_digest = (
            cast(Mapping[object, object], seed_source).get('sha256')
            if isinstance(seed_source, Mapping)
            else None
        )
        root_values = cast(Sequence[object], config.get('seeds'))
        if (
            not isinstance(seed_digest, str)
            or re.fullmatch('[0-9a-f]{64}', seed_digest) is None
            or not isinstance(root_values, (list, tuple))
            or len(root_values) != replicate_count
            or not all(
                isinstance(root, int)
                and exact_python_int(root)
                and 0 <= root < 2**32
                for root in root_values
            )
        ):
            raise ValueError('Expected catalog digest and ordered roots')
        discussion += (
            '\n'
            + r'\par\begingroup\raggedright\noindent'
            + r'\textbf{Executed seed provenance.} '
            + 'Ordered root seeds: '
            + ', '.join(str(root) for root in root_values)
            + '. Catalog SHA-256: '
            + r'\nolinkurl{'
            + seed_digest
            + '}. The values above are tied to this executed campaign.'
            + r'\par\endgroup'
            + '\n'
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
        'SimMaxMeanSE': f'{max_mean:.3f}',
        'SimMaxVarianceRatio': f'{max(variance_ratios, default=0):.6f}',
        'SimRareMin': str(rare_min),
        'SimRareMax': str(rare_max),
        'SimMaxEventSE': f'{max_event:.3f}',
        'SimMaxSDRelativeError': f'{max(ratios, default=0):.6f}',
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

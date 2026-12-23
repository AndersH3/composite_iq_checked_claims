"""Pool independent replicate sufficient statistics and preserve metadata.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal

from library.python.moments import MomentSummary, merge_moments
from library.python.numeric import exact_python_int
from library.python.statistics_events import (
    EventRecordValidator,
    event_result,
)
from library.python.statistics_moments import (
    moment_result,
)
from library.python.statistics_schema import (
    EVENT_META,
    HOEFLIN,
    MOMENT_META,
    PROJECTS,
    SEQUENTIAL,
    TOWERS,
    ObjectValidator,
    sample_identifiers,
)

# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator19 = (
    Callable[
        [Mapping[str, object], list[MomentSummary]], bool | str,
    ]
)
type _PolicyValidator20 = (
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
)


# This boundary receives sufficient statistics already validated by pool_rows.
# Reuse MomentSummary for the two-pass merge rather than duplicate its schema.
# Typed predicates for pool_moment_group: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPoolMomentGroup(NamedTuple):
    """Immutable named validators for pool moment group."""

    check_pool_moment_group_pre_01: _PolicyValidator19 = lambda meta, group: (
        isinstance(meta, dict) and meta.keys() >= MOMENT_META
    )
    check_pool_moment_group_pre_02: _PolicyValidator19 = lambda meta, group: (
        meta['project'] in (HOEFLIN, SEQUENTIAL)
    )
    check_pool_moment_group_pre_03: Callable[
        [Mapping[str, object], object],
        bool | str,
    ] = lambda meta, group: (
        isinstance(group, list) and bool(cast(Sequence[object], group))
    )
    check_pool_moment_group_pre_04: _PolicyValidator19 = lambda meta, group: (
        exact_python_int(meta['n_samples']) and meta['n_samples'] >= 2
    )
    # Runtime return-class validation must be able to inspect an arbitrary

    # object.
    check_pool_moment_group_post_01: ObjectValidator = lambda result: (
        isinstance(result, dict)
    )
    check_pool_moment_group_ensure_01: _PolicyValidator20 = (
        lambda meta, group, result: result['n_samples'] == meta['n_samples']
    )


_DEAL_POLICY_10: Final[DealPolicyPoolMomentGroup] = DealPolicyPoolMomentGroup()


@dataclass(frozen=True, slots=True)
class DealPolicyPoolMomentGroupCounts:
    """Typed counts predicates."""

    check_pool_moment_group_pre_05: _PolicyValidator19
    check_pool_moment_group_ensure_02: _PolicyValidator20
    check_pool_moment_group_ensure_03: _PolicyValidator20
    check_pool_moment_group_ensure_04: _PolicyValidator20


_DEAL_POLICY_10_COUNTS: Final[DealPolicyPoolMomentGroupCounts] = (
    DealPolicyPoolMomentGroupCounts(
        check_pool_moment_group_pre_05=(
            lambda meta, group: (
                meta['n_samples'] == sum(part['n'] for part in group)
            )
        ),
        check_pool_moment_group_ensure_02=(
            lambda meta, group, result: (
                result['count2'] == sum(part['counts'][0] for part in group)
            )
        ),
        check_pool_moment_group_ensure_03=(
            lambda meta, group, result: (
                result['count3'] == sum(part['counts'][1] for part in group)
            )
        ),
        check_pool_moment_group_ensure_04=(
            lambda meta, group, result: (
                result['count_rare']
                == sum(part['counts'][2] for part in group)
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyPoolMomentGroupMomentIdentities:
    """Typed moment identities predicates."""

    check_pool_moment_group_post_02: EventRecordValidator
    r72_check_pool_moment_group_ensure_09: _PolicyValidator20
    r72_check_pool_moment_group_ensure_10: _PolicyValidator20
    r72_check_pool_moment_group_ensure_11: _PolicyValidator20


_DEAL_POLICY_10_MOMENT_IDENTITIES: Final[
    DealPolicyPoolMomentGroupMomentIdentities
] = DealPolicyPoolMomentGroupMomentIdentities(
    check_pool_moment_group_post_02=(
        lambda result: all(
            (
                isinstance(value, float) and value >= 0
                for value in (result['variance'], result['mse'])
            ),
        )
    ),
    # Typed predicates for pool_moment_group; input and result types mirror
    # its signature.
    # Preserve the complete original lambda and its runtime argument names.
    r72_check_pool_moment_group_ensure_09=(
        lambda meta, group, result: (
            result['mean']
            == math.fsum(part['n'] * part['mean'] for part in group)
            / sum(part['n'] for part in group)
        )
    ),
    r72_check_pool_moment_group_ensure_10=(
        lambda meta, group, result: (
            isinstance(result['mean'], float)
            and result['variance']
            == (
                math.fsum(part['m2'] for part in group)
                + math.fsum(
                    (
                        part['n'] * (part['mean'] - result['mean']) ** 2
                        for part in group
                    ),
                )
            )
            / (sum(part['n'] for part in group) - 1)
        )
    ),
    r72_check_pool_moment_group_ensure_11=(
        lambda meta, group, result: (
            result['mse']
            == math.fsum(part['mse_sum'] for part in group)
            / sum(part['n'] for part in group)
        )
    ),
)


# Contract: Before call: (meta is an instance of dict; and the keys of meta is
#   at least MOMENT_META).
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_01)
# Contract: Before call: meta['project'] belongs to (HOEFLIN, SEQUENTIAL).
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_02)
# Contract: Before call: (group is an instance of list; and group is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_03)
# Contract: Before call: (meta['n_samples'] has the exact built-in integer
#   type; and meta['n_samples'] is at least 2).
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_04)
# Contract: Before call: meta['n_samples'] equals the sum of (part['n'] for
#   part in group).
@deal.pre(_DEAL_POLICY_10_COUNTS.check_pool_moment_group_pre_05)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_10.check_pool_moment_group_post_01)
# Contract: On return: for every value in (result['variance'], result['mse']),
#   (value is an instance of float; and value is at least 0).
@deal.post(_DEAL_POLICY_10_MOMENT_IDENTITIES.check_pool_moment_group_post_02)
# Contract: Input/output relation: result['n_samples'] equals
#   meta['n_samples'].
@deal.ensure(_DEAL_POLICY_10.check_pool_moment_group_ensure_01)
# Contract: Input/output relation: result['mean'] equals math.fsum((part['n'] *
#   part['mean'] for part in group)) / sum((part['n'] for part in group)).
@deal.ensure(
    _DEAL_POLICY_10_MOMENT_IDENTITIES.r72_check_pool_moment_group_ensure_09,
)
# Contract: Input/output relation: (result['mean'] is an instance of float; and
#   result['variance'] equals (math.fsum((part['m2'] for part in group)) +
#   math.fsum((part['n'] * (part['mean'] - result['mean']) ** 2 for part in
#   group))) / (sum((part['n'] for part in group)) - 1)).
@deal.ensure(
    _DEAL_POLICY_10_MOMENT_IDENTITIES.r72_check_pool_moment_group_ensure_10,
)
# Contract: Input/output relation: result['mse'] equals
#   math.fsum((part['mse_sum'] for part in group)) / sum((part['n'] for part in
#   group)).
@deal.ensure(
    _DEAL_POLICY_10_MOMENT_IDENTITIES.r72_check_pool_moment_group_ensure_11,
)
# Contract: Input/output relation: result['count2'] equals the sum of
#   (part['counts'][0] for part in group).
@deal.ensure(_DEAL_POLICY_10_COUNTS.check_pool_moment_group_ensure_02)
# Contract: Input/output relation: result['count3'] equals the sum of
#   (part['counts'][1] for part in group).
@deal.ensure(_DEAL_POLICY_10_COUNTS.check_pool_moment_group_ensure_03)
# Contract: Input/output relation: result['count_rare'] equals the sum of
#   (part['counts'][2] for part in group).
@deal.ensure(_DEAL_POLICY_10_COUNTS.check_pool_moment_group_ensure_04)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   KeyError, OverflowError.
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def pool_moment_group(
    meta: Mapping[str, object],
    group: list[MomentSummary],
) -> dict[str, object]:
    """Pool validated replicate sufficient statistics using the two-pass merge.

    The centered sums and weighted errors were reconstructed from the
    unbiased replicate variances and MSEs by pool_rows. The original
    within-plus-between summation order and public result schema remain.
    """
    total = meta.get('n_samples')
    if not exact_python_int(total) or total < 2 or not group:
        raise ValueError(
            'Merged moments must conserve at least two observations',
        )
    merged = merge_moments(group, method='two_pass')
    if merged['n'] != total:
        raise ValueError(
            'Merged moments must conserve at least two observations',
        )
    try:
        variance = merged['m2'] / (total - 1)
        mse = merged['mse_sum'] / total
    except ZeroDivisionError as error:
        raise ValueError('Invalid pooled moment denominator') from error
    return moment_result(meta, merged['mean'], variance, mse, merged['counts'])


# Individual event partitions and moment summaries are checked before
# pooling, so corruption cannot be hidden by compensation across replicates.
_PoolingRow = Mapping[str, object]
_PoolingRowPre = Callable[[_PoolingRow, int], bool | str]
_Partition = tuple[int, int, int, int]
_PartitionPost = Callable[[_Partition], bool | str]
_PartitionEnsure = Callable[[_PoolingRow, int, _Partition], bool | str]


class DealPolicyReplicatePartition(NamedTuple):
    """Check exact count types, conservation, and every partition cell."""

    row_type: Callable[[object, int], bool | str] = lambda row, size: (
        isinstance(row, Mapping)
    )
    size_type: Callable[
        [_PoolingRow, object], bool | str,
    ] = lambda row, size: (
        exact_python_int(size)
    )
    size_domain: _PoolingRowPre = lambda row, size: size >= 2
    tuple_type: ObjectValidator = lambda result: isinstance(result, tuple)
    cell_count: _PartitionPost = lambda result: len(result) == 4
    total: _PartitionEnsure = lambda row, size, result: sum(result) == size
    neither: _PartitionEnsure = lambda row, size, result: (
        result[0] == row['neither']
    )
    a_only: _PartitionEnsure = lambda row, size, result: (
        result[1] == row['a_only']
    )
    b_only: _PartitionEnsure = lambda row, size, result: (
        result[2] == row['b_only']
    )
    both: _PartitionEnsure = lambda row, size, result: result[3] == row['both']


_DEAL_POLICY_PARTITION: Final[DealPolicyReplicatePartition] = (
    DealPolicyReplicatePartition()
)


@dataclass(frozen=True, slots=True)
class DealPolicyReplicatePartitionCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    integer_cells: _PartitionPost
    nonnegative_cells: _PartitionPost
    bounds: _PartitionEnsure
    input_counts: _PartitionEnsure


_DEAL_POLICY_PARTITION_COLLECTION: Final[
    DealPolicyReplicatePartitionCollectionChecks
] = DealPolicyReplicatePartitionCollectionChecks(
    integer_cells=(
        lambda result: all(exact_python_int(cell) for cell in result)
    ),
    nonnegative_cells=(lambda result: all(cell >= 0 for cell in result)),
    bounds=(lambda row, size, result: all(cell <= size for cell in result)),
    input_counts=(
        lambda row, size, result: all(
            isinstance(row[key], numbers.Integral)
            and not isinstance(row[key], bool)
            for key in ('neither', 'a_only', 'b_only', 'both')
        )
    ),
)


# Contract: Before call: row is an instance of Mapping.
@deal.pre(_DEAL_POLICY_PARTITION.row_type)
# Contract: Before call: size has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_PARTITION.size_type)
# Contract: Before call: size is at least 2.
@deal.pre(_DEAL_POLICY_PARTITION.size_domain)
# Contract: On return: result is an instance of tuple.
@deal.post(_DEAL_POLICY_PARTITION.tuple_type)
# Contract: On return: the number of items in result equals 4.
@deal.post(_DEAL_POLICY_PARTITION.cell_count)
# Contract: On return: for every cell in result, cell has the exact built-in
#   integer type.
@deal.post(_DEAL_POLICY_PARTITION_COLLECTION.integer_cells)
# Contract: On return: for every cell in result, cell is at least 0.
@deal.post(_DEAL_POLICY_PARTITION_COLLECTION.nonnegative_cells)
# Contract: Input/output relation: the sum of result equals size.
@deal.ensure(_DEAL_POLICY_PARTITION.total)
# Contract: Input/output relation: for every cell in result, cell is at most
#   size.
@deal.ensure(_DEAL_POLICY_PARTITION_COLLECTION.bounds)
# Contract: Input/output relation: result[0] equals row['neither'].
@deal.ensure(_DEAL_POLICY_PARTITION.neither)
# Contract: Input/output relation: result[1] equals row['a_only'].
@deal.ensure(_DEAL_POLICY_PARTITION.a_only)
# Contract: Input/output relation: result[2] equals row['b_only'].
@deal.ensure(_DEAL_POLICY_PARTITION.b_only)
# Contract: Input/output relation: result[3] equals row['both'].
@deal.ensure(_DEAL_POLICY_PARTITION.both)
# Contract: Input/output relation: for every key in ('neither', 'a_only',
#   'b_only', 'both'), (row[key] is an instance of numbers.Integral; and
#   row[key] is not an instance of bool).
@deal.ensure(_DEAL_POLICY_PARTITION_COLLECTION.input_counts)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   KeyError, OverflowError.
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def replicate_partition(row: _PoolingRow, size: int) -> _Partition:
    """Recover one disjoint four-cell count partition without coercion.

    Verify each input before converting to a Python integer. The sum and
    original cell order must match that replicate's exact sample count.
    No aggregation can hide an individually invalid partition.
    """
    cells: list[int] = []
    for name in ('neither', 'a_only', 'b_only', 'both'):
        count = row[name]
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or not 0 <= int(count) <= size
        ):
            raise ValueError(
                'An individual replicate has an invalid event '
                'partition',
            )
        cells.append(int(count))
    if sum(cells) != size:
        raise ValueError(
            'An individual replicate has an invalid event '
            'partition',
        )
    return cells[0], cells[1], cells[2], cells[3]


_MomentPartPost = Callable[[MomentSummary], bool | str]
_MomentPartEnsure = Callable[[_PoolingRow, int, MomentSummary], bool | str]


class DealPolicyReplicateMoments(NamedTuple):
    """Protect one replicate's exact centered sufficient statistics."""

    fields: _MomentPartPost = lambda result: (
        set(result)
        == {
            'n',
            'mean',
            'm2',
            'mse_sum',
            'counts',
        }
    )
    sample_count: _MomentPartEnsure = lambda row, size, result: (
        result['n'] == size
    )
    mean: _MomentPartEnsure = lambda row, size, result: (
        result['mean'] == row['mean']
    )
    mean_finite: _MomentPartPost = lambda result: math.isfinite(result['mean'])
    tail_order: _MomentPartPost = lambda result: (
        result['counts'][0] >= result['counts'][1] >= result['counts'][2] >= 0
    )
    count_two: _MomentPartEnsure = lambda row, size, result: (
        result['counts'][0] == row['count2']
    )
    count_three: _MomentPartEnsure = lambda row, size, result: (
        result['counts'][1] == row['count3']
    )
    rare_count: _MomentPartEnsure = lambda row, size, result: (
        result['counts'][2] == row['count_rare']
    )


_DEAL_POLICY_REPLICATE_MOMENTS: Final[DealPolicyReplicateMoments] = (
    DealPolicyReplicateMoments()
)


@dataclass(frozen=True, slots=True)
class DealPolicyReplicateMomentsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    centered_moment: _MomentPartEnsure
    prediction_error: _MomentPartEnsure
    count_types: _MomentPartPost
    tail_bounds: _MomentPartEnsure


_DEAL_POLICY_REPLICATE_MOMENTS_COLLECTION: Final[
    DealPolicyReplicateMomentsCollectionChecks
] = DealPolicyReplicateMomentsCollectionChecks(
    centered_moment=(
        lambda row, size, result: (
            isinstance(variance := row['variance'], (int, float))
            and result['m2'] == (size - 1) * variance
        )
    ),
    prediction_error=(
        lambda row, size, result: (
            isinstance(mse := row['mse'], (int, float))
            and result['mse_sum'] == size * mse
        )
    ),
    count_types=(
        lambda result: all(exact_python_int(cell) for cell in result['counts'])
    ),
    tail_bounds=(
        lambda row, size, result: all(
            cell <= size for cell in result['counts']
        )
    ),
)


# Contract: Before call: row is an instance of Mapping.
@deal.pre(_DEAL_POLICY_PARTITION.row_type)
# Contract: Before call: size has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_PARTITION.size_type)
# Contract: Before call: size is at least 2.
@deal.pre(_DEAL_POLICY_PARTITION.size_domain)
# Contract: On return: the set of result equals {'n', 'mean', 'm2', 'mse_sum',
#   'counts'}.
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.fields)
# Contract: Input/output relation: result['n'] equals size.
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.sample_count)
# Contract: Input/output relation: result['mean'] equals row['mean'].
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.mean)
# Contract: On return: result['mean'] is finite.
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.mean_finite)
# Contract: Input/output relation: ((variance := row['variance']) is an
#   instance of (int, float); and result['m2'] equals (size - 1) * variance).
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS_COLLECTION.centered_moment)
# Contract: Input/output relation: ((mse := row['mse']) is an instance of (int,
#   float); and result['mse_sum'] equals size * mse).
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS_COLLECTION.prediction_error)
# Contract: On return: for every cell in result['counts'], cell has the exact
#   built-in integer type.
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS_COLLECTION.count_types)
# Contract: On return: result['counts'][0] is at least result['counts'][1]; and
#   result['counts'][1] is at least result['counts'][2]; and
#   result['counts'][2] is at least 0.
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.tail_order)
# Contract: Input/output relation: for every cell in result['counts'], cell is
#   at most size.
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS_COLLECTION.tail_bounds)
# Contract: Input/output relation: result['counts'][0] equals row['count2'].
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.count_two)
# Contract: Input/output relation: result['counts'][1] equals row['count3'].
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.count_three)
# Contract: Input/output relation: result['counts'][2] equals
#   row['count_rare'].
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.rare_count)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   KeyError, OverflowError.
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def replicate_moments(row: _PoolingRow, size: int) -> MomentSummary:
    """Reconstruct centered and nested statistics for a single replicate.

    Validate the original scalar domain, then convert sample variance and
    mean squared error to the sufficient statistics used by merge_moments.
    Preserve exact integer events and the previous validation order.
    """
    mean, variance, mse = (
        row[name] for name in ('mean', 'variance', 'mse')
    )
    if (
        isinstance(mean, bool)
        or not isinstance(mean, (int, float))
        or isinstance(variance, bool)
        or not isinstance(variance, (int, float))
    ):
        raise ValueError(
            'An individual replicate has invalid moment summaries',
        )
    if (
        isinstance(mse, bool)
        or not isinstance(mse, (int, float))
        or not all(
            math.isfinite(value) for value in (mean, variance, mse)
        )
        or variance < 0
        or mse < 0
    ):
        raise ValueError(
            'An individual replicate has invalid moment summaries',
        )
    tails: list[int] = []
    for name in ('count2', 'count3', 'count_rare'):
        count = row[name]
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or not 0 <= int(count) <= size
        ):
            raise ValueError(
                'An individual replicate has invalid nested '
                'event counts',
            )
        tails.append(int(count))
    c2, c3, rare = tails[0], tails[1], tails[2]
    # Compare exact Python ints, not mixed signed/unsigned
    # NumPy scalars.
    if not c2 >= c3 >= rare:
        raise ValueError(
            'An individual replicate has invalid nested event '
            'counts',
        )
    return {
        'n': size,
        'mean': mean,
        'm2': (size - 1) * variance,
        'mse_sum': size * mse,
        'counts': (c2, c3, rare),
    }


_PoolingGroup = list[_PoolingRow]
_PoolingGroupPre = Callable[[str, _PoolingGroup], bool | str]
_PoolingGroupPost = Callable[[dict[str, object]], bool | str]
_PoolingGroupEnsure = Callable[
    [str, _PoolingGroup, dict[str, object]], bool | str,
]


class DealPolicyPoolCase(NamedTuple):
    """Check a complete case's identity, totals, and stream provenance."""

    project: _PoolingGroupPre = lambda project, group: project in PROJECTS
    group_type: Callable[[str, object], bool | str] = lambda project, group: (
        isinstance(group, list)
    )
    nonempty: _PoolingGroupPre = lambda project, group: bool(group)
    project_preserved: _PoolingGroupEnsure = lambda project, group, result: (
        result.get('project') == project
    )
    pooled_replicate: _PoolingGroupPost = lambda result: (
        result.get('replicate') == 0
    )
    pooled_seed: _PoolingGroupPost = lambda result: result.get('seed') == 0
    group_size: _PoolingGroupEnsure = lambda project, group, result: (
        result.get('replicates') == len(group)
    )
    metadata_type: _PoolingGroupPost = lambda result: isinstance(
        result.get('_meta'), dict,
    )
    count_fields: _PoolingGroupPost = lambda result: (
        {'n_samples', 'replicate', 'seed'} <= result.keys()
    )


_DEAL_POLICY_POOL_CASE: Final[DealPolicyPoolCase] = DealPolicyPoolCase()


@dataclass(frozen=True, slots=True)
class DealPolicyPoolCaseCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    project_matches: _PoolingGroupPre
    aggregate_samples: _PoolingGroupEnsure
    stream_order: _PoolingGroupEnsure


_DEAL_POLICY_POOL_CASE_COLLECTION: Final[
    DealPolicyPoolCaseCollectionChecks
] = DealPolicyPoolCaseCollectionChecks(
    project_matches=(
        lambda project, group: all(
            row.get('project') == project for row in group
        )
    ),
    aggregate_samples=(
        lambda project, group, result: (
            result.get('n_samples')
            == sum(sample_identifiers(row)[0] for row in group)
        )
    ),
    stream_order=(
        lambda project, group, result: (
            result.get('seeds')
            == [
                seed
                for _, _, seed in sorted(
                    (sample_identifiers(row) for row in group),
                    key=lambda item: item[1],
                )
            ]
        )
    ),
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_POOL_CASE.project)
# Contract: Before call: group is an instance of list.
@deal.pre(_DEAL_POLICY_POOL_CASE.group_type)
# Contract: Before call: group is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_POOL_CASE.nonempty)
# Contract: Before call: for every row in group, row.get('project') equals
#   project.
@deal.pre(_DEAL_POLICY_POOL_CASE_COLLECTION.project_matches)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_10.check_pool_moment_group_post_01)
# Contract: Input/output relation: result.get('project') equals project.
@deal.ensure(_DEAL_POLICY_POOL_CASE.project_preserved)
# Contract: Input/output relation: result.get('n_samples') equals the sum of
#   (sample_identifiers(row)[0] for row in group).
@deal.ensure(_DEAL_POLICY_POOL_CASE_COLLECTION.aggregate_samples)
# Contract: On return: result.get('replicate') equals 0.
@deal.post(_DEAL_POLICY_POOL_CASE.pooled_replicate)
# Contract: On return: result.get('seed') equals 0.
@deal.post(_DEAL_POLICY_POOL_CASE.pooled_seed)
# Contract: Input/output relation: result.get('replicates') equals the number
#   of items in group.
@deal.ensure(_DEAL_POLICY_POOL_CASE.group_size)
# Contract: Input/output relation: result.get('seeds') equals [seed for _, _,
#   seed in sorted((sample_identifiers(row) for row in group), key=lambda item:
#   item[1])].
@deal.ensure(_DEAL_POLICY_POOL_CASE_COLLECTION.stream_order)
# Contract: On return: result.get('_meta') is an instance of dict.
@deal.post(_DEAL_POLICY_POOL_CASE.metadata_type)
# Contract: On return: {'n_samples', 'replicate', 'seed'} is at most the keys
#   of result.
@deal.post(_DEAL_POLICY_POOL_CASE.count_fields)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   KeyError, OverflowError.
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def pool_case_group(project: str, group: _PoolingGroup) -> dict[str, object]:
    """Pool one already identified case and preserve its stream ordering.

    Reject duplicate stream identifiers before validating each row. Keep
    the existing metadata compatibility, parameter identity, and analytic
    estimators; do not collapse invalid individual records into totals.
    """
    identifiers = [sample_identifiers(row) for row in group]
    if len({replicate for _, replicate, _ in identifiers}) != len(group):
        raise ValueError('A case contains duplicate replicate identifiers')
    if len({seed for _, _, seed in identifiers}) != len(group):
        raise ValueError('A case contains duplicate stream seeds')
    first = group[0]
    meta: dict[str, object]
    # Preserve legacy records that predate the nested metadata field.
    if '_meta' not in first:
        required = (
            EVENT_META
            if project == TOWERS
            else MOMENT_META
            | (
                {'n', 'theory_sd', 'theory_mse'}
                if project == HOEFLIN
                else {'r', 'k', 'mode'}
            )
        )
        meta = {name: first[name] for name in required}
    else:
        raw_meta = first['_meta']
        if not isinstance(raw_meta, dict):
            raise ValueError(
                'Replicate metadata must be a dictionary with string keys',
            )
        # Validate every key before narrowing the read-only mapping.
        raw_mapping = cast(Mapping[object, object], raw_meta)
        if not all(isinstance(name, str) for name in raw_mapping):
            raise ValueError(
                'Replicate metadata must be a dictionary with string keys',
            )
        meta = dict(cast(Mapping[str, object], raw_mapping))
    identity = {
        name: value
        for name, value in meta.items()
        if name not in {'n_samples', 'replicate', 'seed'}
    }
    parts: list[MomentSummary] = []
    event_totals = [0, 0, 0, 0]
    for row, (size, _, _) in zip(group, identifiers, strict=True):
        if any(row.get(name) != value for name, value in identity.items()):
            raise ValueError(
                'Replicates disagree about their case identity or '
                'theoretical model',
            )
        if project == TOWERS:
            cells = replicate_partition(row, size)
            # The four exact integer additions retain the old cell order.
            event_totals = [
                left + right for left, right in zip(
                    event_totals, cells, strict=True,
                )
            ]
        else:
            parts.append(replicate_moments(row, size))
    meta.update(
        n_samples=sum(size for size, _, _ in identifiers),
        replicate=0, seed=0,
    )
    if project == TOWERS:
        pooled = event_result(meta, tuple(event_totals))
    else:
        pooled = pool_moment_group(meta, parts)
    # Report seed order follows exact replicate indices, not input order.
    pooled.update(
        replicates=len(group),
        seeds=[seed for _, _, seed in sorted(
            identifiers, key=lambda identity: identity[1],
        )],
    )
    return pooled


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator21 = (
    Callable[
        [str, Sequence[Mapping[str, object]]], bool | str,
    ]
)
type _PolicyValidator22 = Callable[[list[dict[str, object]]], bool | str]
type _PolicyValidator23 = (
    Callable[
        [str, Sequence[Mapping[str, object]], list[dict[str, object]]],
        bool | str,
    ]
)


# Typed predicates for pool_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPoolRows(NamedTuple):
    """Immutable named validators for pool rows."""

    check_pool_rows_pre_01: _PolicyValidator21 = lambda project, rows: (
        project in PROJECTS
    )
    # Runtime return-class validation must be able to inspect an arbitrary

    # object.
    check_pool_rows_post_01: ObjectValidator = lambda result: isinstance(
        result, list,
    )
    check_pool_rows_ensure_02: _PolicyValidator23 = (
        lambda project, rows, result: bool(result) and len(result) <= len(rows)
    )


_DEAL_POLICY_11: Final[DealPolicyPoolRows] = DealPolicyPoolRows()


@dataclass(frozen=True, slots=True)
class DealPolicyPoolRowsSourceAndSampleConservation:
    """Typed source and sample conservation predicates."""

    check_pool_rows_pre_02: _PolicyValidator21
    check_pool_rows_pre_03: _PolicyValidator21
    check_pool_rows_post_02: _PolicyValidator22
    check_pool_rows_ensure_01: _PolicyValidator23
    check_pool_rows_post_03: _PolicyValidator22


_DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION: Final[
    DealPolicyPoolRowsSourceAndSampleConservation
] = DealPolicyPoolRowsSourceAndSampleConservation(
    check_pool_rows_pre_02=(
        lambda project, rows: (
            isinstance(rows, list)
            and bool(rows)
            and all(isinstance(row, dict) for row in rows)
        )
    ),
    check_pool_rows_pre_03=(
        lambda project, rows: all(
            (row.get('project') == project for row in rows),
        )
    ),
    check_pool_rows_post_02=(
        lambda result: all(
            (row['replicate'] == 0 and row['seed'] == 0 for row in result),
        )
    ),
    check_pool_rows_ensure_01=(
        lambda project, rows, result: (
            sum(
                (sample_identifiers(row)[0] for row in result),
            )
            == sum(sample_identifiers(row)[0] for row in rows)
        )
    ),
    check_pool_rows_post_03=(
        lambda result: all(
            (
                exact_python_int(row['n_samples']) and row['n_samples'] >= 2
                for row in result
            ),
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyPoolRowsResultMetadata:
    """Typed result metadata predicates."""

    check_pool_rows_post_04: _PolicyValidator22
    check_pool_rows_post_05: _PolicyValidator22
    check_pool_rows_post_06: _PolicyValidator22
    check_pool_rows_post_07: _PolicyValidator22
    r72_check_pool_rows_post_08: _PolicyValidator22


_DEAL_POLICY_11_RESULT_METADATA: Final[DealPolicyPoolRowsResultMetadata] = (
    DealPolicyPoolRowsResultMetadata(
        check_pool_rows_post_04=(
            lambda result: all(
                (
                    '_meta' in row and isinstance(row['_meta'], dict)
                    for row in result
                ),
            )
        ),
        check_pool_rows_post_05=(
            lambda result: all(row['project'] in PROJECTS for row in result)
        ),
        check_pool_rows_post_06=(
            lambda result: all(
                (
                    'seeds' in row and isinstance(row['seeds'], list)
                    for row in result
                ),
            )
        ),
        check_pool_rows_post_07=(
            lambda result: all(
                (
                    isinstance(row['seeds'], list)
                    and len(set(cast(Sequence[object], row['seeds'])))
                    == row['replicates']
                    for row in result
                ),
            )
        ),
        # Typed predicates for pool_rows; input and result types mirror its
        # signature.
        # Preserve the complete original lambda and its runtime argument names.
        r72_check_pool_rows_post_08=(
            lambda result: all(
                (
                    exact_python_int(row['replicates'])
                    and row['replicates'] >= 1
                    and isinstance(row['seeds'], list)
                    and (
                        row['replicates']
                        == len(cast(Sequence[object], row['seeds']))
                    )
                    for row in result
                ),
            )
        ),
    )
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_11.check_pool_rows_pre_01)
# Contract: Before call: (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero); and for every row in rows, row is an instance of
#   dict).
@deal.pre(
    _DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION.check_pool_rows_pre_02,
)
# Contract: Before call: for every row in rows, row.get('project') equals
#   project.
@deal.pre(
    _DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION.check_pool_rows_pre_03,
)
# Contract: On return: result is an instance of list.
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_01)
# Contract: On return: for every row in result, (row['replicate'] equals 0; and
#   row['seed'] equals 0).
@deal.post(
    _DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION.check_pool_rows_post_02,
)
# Contract: Input/output relation: the sum of (sample_identifiers(row)[0] for
#   row in result) equals the sum of (sample_identifiers(row)[0] for row in
#   rows).
@deal.ensure(
    _DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION.check_pool_rows_ensure_01,
)
# Contract: Input/output relation: (result is truthy (nonempty or nonzero); and
#   the number of items in result is at most the number of items in rows).
@deal.ensure(_DEAL_POLICY_11.check_pool_rows_ensure_02)
# Contract: On return: for every row in result, (row['replicates'] has the
#   exact built-in integer type; and row['replicates'] is at least 1; and
#   row['seeds'] is an instance of list; and row['replicates'] equals the
#   number of items in row['seeds']).
@deal.post(_DEAL_POLICY_11_RESULT_METADATA.r72_check_pool_rows_post_08)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   KeyError, OverflowError.
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: On return: for every row in result, (row['n_samples'] has the exact
#   built-in integer type; and row['n_samples'] is at least 2).
@deal.post(
    _DEAL_POLICY_11_SOURCE_AND_SAMPLE_CONSERVATION.check_pool_rows_post_03,
)
# Contract: On return: for every row in result, ('_meta' belongs to row; and
#   row['_meta'] is an instance of dict).
@deal.post(_DEAL_POLICY_11_RESULT_METADATA.check_pool_rows_post_04)
# Contract: On return: for every row in result, row['project'] belongs to
#   PROJECTS.
@deal.post(_DEAL_POLICY_11_RESULT_METADATA.check_pool_rows_post_05)
# Contract: On return: for every row in result, ('seeds' belongs to row; and
#   row['seeds'] is an instance of list).
@deal.post(_DEAL_POLICY_11_RESULT_METADATA.check_pool_rows_post_06)
# Contract: On return: for every row in result, (row['seeds'] is an instance of
#   list; and the number of items in the set of row['seeds'] equals
#   row['replicates']).
@deal.post(_DEAL_POLICY_11_RESULT_METADATA.check_pool_rows_post_07)
def pool_rows(
    project: str,
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Pool equal-design replicates without losing between-run variation.

    Pool complete equal-design replicates without losing between-run
    variation.

    Validate case keys, stream identities and individual partitions before
    aggregation. Convert integer cells exactly. Moment records produced by
    the public constructors contain Python real scalars; retain that
    canonical int/float domain when reconstructing sufficient statistics.
    Do not coerce text or arbitrary objects into published observations.
    """
    if project not in PROJECTS or not rows:
        raise ValueError(
            'Pooling requires a supported project and nonempty rows',
        )
    groups: dict[
        tuple[int] | tuple[int, int, str], list[Mapping[str, object]],
    ] = {}
    for row in rows:
        if row.get('project') != project:
            raise ValueError(
                'Replicate project does not match the requested analysis',
            )
        if project == SEQUENTIAL:
            r, k, mode = row.get('r'), row.get('k'), row.get('mode')
            if (
                isinstance(r, bool)
                or not isinstance(r, numbers.Integral)
                or isinstance(k, bool)
                or not isinstance(k, numbers.Integral)
            ):
                raise ValueError(
                    'Invalid sequential case identity',
                )
            if (
                int(r) < 1
                or int(k) < 0
                or not isinstance(mode, str)
                or not mode
            ):
                raise ValueError('Invalid sequential case identity')
            key: tuple[int] | tuple[int, int, str] = (int(r), int(k), mode)
        else:
            index = row.get('n' if project == HOEFLIN else 'case_index')
            if (
                isinstance(index, bool)
                or not isinstance(index, numbers.Integral)
                or int(index) < (1 if project == HOEFLIN else 0)
            ):
                raise ValueError('Invalid pooled case index')
            key = (int(index),)
        groups.setdefault(key, []).append(row)
    result: list[dict[str, object]] = []
    for key in sorted(groups):
        result.append(pool_case_group(project, groups[key]))
    return result

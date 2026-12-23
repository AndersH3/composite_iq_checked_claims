"""Combine validated replicate moment summaries into one public result.

The two-pass merge, count conservation, and original Deal contracts remain
at the statistical boundary. Researcher/requester: Anders Hellström.
AI-assisted refactoring.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal

from library.python.moments import MomentSummary, merge_moments
from library.python.numeric import exact_python_int
from library.python.statistics_events import EventRecordValidator
from library.python.statistics_moments import moment_result
from library.python.statistics_schema import (
    HOEFLIN,
    MOMENT_META,
    SEQUENTIAL,
    ObjectValidator,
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

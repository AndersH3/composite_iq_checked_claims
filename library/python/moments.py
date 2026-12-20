"""Canonical centered-moment reduction shared by Dask and IQ-gap studies.

NumPy calculates block means and centered variances; the parallel
Chan and two-pass merges retain between-block and between-replicate
variation. Inputs and outputs carry the
original Deal contracts, including the worker transport allowance.
No model-specific sampling or file I/O belongs in this module.

Researcher/requester: Anders Hellström.
AI disclosure: AI-assisted source consolidation; regression checks pending.
"""

from dataclasses import dataclass
from collections.abc import Callable, Mapping, Sequence
from typing import Final, cast
import math
from typing import TypedDict

import deal
import numpy as np
from numpy.typing import NDArray

# A centered summary stores scalar Python numbers, never sample arrays.
# Keep the three nested event counts fixed in length and order.
TailCounts = tuple[int, int, int]
FloatArray = NDArray[np.float16 | np.float32 | np.float64 | np.longdouble]


class MomentSummary(TypedDict):
    """Serializable block or replicate summary with centered sum of squares.

    n counts observations, mean is the sample mean, m2 is the unnormalized
    centered sum of squares, and mse_sum is the sum of squared prediction
    errors. counts records the three nested threshold events in order.
    This schema has no runtime constructor or change to the dictionary format.
    """

    n: int
    mean: float
    m2: float
    mse_sum: float
    counts: TailCounts


# Result-only invariants use post; ensure is reserved for relations to
# the actual input arguments, including optional arrays and thresholds.
# Typed predicates for partial_moment; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundPartialMomentPre:

    """Immutable named validators for R75Bound partial moment pre."""

    post_09: Callable[[MomentSummary], bool | str]
    post_10: Callable[[MomentSummary], bool | str]
    post_11: Callable[[Mapping[str, object]], bool | str]
    post_14: Callable[[MomentSummary], bool | str]


_DEAL_POLICY_01: Final[DealPolicyR75boundPartialMomentPre] = (
    DealPolicyR75boundPartialMomentPre(
        post_09=(
            lambda result: math.isfinite(result['mean'])
            and math.isfinite(result['m2'])
        ),
        post_10=(lambda result: result['m2'] >= 0 and result['mse_sum'] >= 0),
        post_11=(
            lambda result: isinstance(result['counts'], tuple)
            and len(cast(Sequence[object], result['counts'])) == 3
        ),
        post_14=(
            lambda result: result['counts'][0]
            >= result['counts'][1]
            >= result['counts'][2]
        ),
    )
)


# Typed predicates for partial_moment; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_partial_moment_pre(TypedDict):
    """Exact bound pre argument record for partial_moment."""

    values: FloatArray
    mse: FloatArray | None
    rare_threshold: float | None


@dataclass(frozen=True, slots=True)
class DealPolicyR75boundPartialMomentEnsure:

    """Immutable named validators for R75Bound partial moment ensure."""

    pre_01: Callable[[Mapping[str, object]], bool | str]
    pre_02: Callable[[_R75Bound_partial_moment_pre], bool | str]
    pre_03: Callable[[_R75Bound_partial_moment_pre], bool | str]
    pre_04: Callable[[_R75Bound_partial_moment_pre], bool | str]
    pre_05: Callable[[_R75Bound_partial_moment_pre], bool | str]
    pre_06: Callable[[_R75Bound_partial_moment_pre], bool | str]
    pre_07: Callable[[_R75Bound_partial_moment_pre], bool | str]


_DEAL_POLICY_02: Final[DealPolicyR75boundPartialMomentEnsure] = (
    DealPolicyR75boundPartialMomentEnsure(
        pre_01=(lambda _: isinstance(_['values'], np.ndarray)),
        pre_02=(lambda _: _['values'].ndim == 1 and _['values'].size >= 1),
        pre_03=(lambda _: np.issubdtype(_['values'].dtype, np.floating)),
        pre_04=(lambda _: _['values'].size <= 2000000),
        # Runtime class checks widen the inspected value to object; no schema
        # or narrower type is asserted, and Deal still evaluates isinstance.
        pre_05=(
            lambda _: _['mse'] is None
            or (
                isinstance(cast(object, _['mse']), np.ndarray)
                and _['mse'].shape == _['values'].shape
            )
        ),
        pre_06=(
            lambda _: _['mse'] is None
            or np.issubdtype(_['mse'].dtype, np.floating)
        ),
        pre_07=(
            lambda _: _['rare_threshold'] is None
            or (
                isinstance(_['rare_threshold'], float)
                and math.isfinite(_['rare_threshold'])
                and (_['rare_threshold'] > 3)
            )
        ),
    )
)


class _R75Bound_partial_moment_ensure(TypedDict):
    """Exact bound ensure argument record for partial_moment."""

    values: FloatArray
    mse: FloatArray | None
    rare_threshold: float | None
    result: MomentSummary


@dataclass(frozen=True, slots=True)
class DealPolicyPartialMoment:

    """Immutable named validators for partial moment."""

    ensure_08: Callable[[_R75Bound_partial_moment_ensure], bool | str]
    ensure_12: Callable[[_R75Bound_partial_moment_ensure], bool | str]
    ensure_13: Callable[[_R75Bound_partial_moment_ensure], bool | str]
    ensure_15: Callable[[_R75Bound_partial_moment_ensure], bool | str]


_DEAL_POLICY_03: Final[DealPolicyPartialMoment] = DealPolicyPartialMoment(
    ensure_08=(lambda _: _['result']['n'] == _['values'].size),
    ensure_12=(
        lambda _: all(
            (
                type(count) is int and 0 <= count <= _['values'].size
                for count in _['result']['counts']
            ),
        )
    ),
    ensure_13=(
        lambda _: _['rare_threshold'] is not None
        or _['result']['counts'] == (0, 0, 0)
    ),
    ensure_15=(lambda _: _['mse'] is not None or _['result']['mse_sum'] == 0),
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.pre(_DEAL_POLICY_02.pre_04)
@deal.pre(_DEAL_POLICY_02.pre_05)
@deal.pre(_DEAL_POLICY_02.pre_06)
@deal.pre(_DEAL_POLICY_02.pre_07)
@deal.ensure(_DEAL_POLICY_03.ensure_08)
@deal.post(_DEAL_POLICY_01.post_09)
@deal.post(_DEAL_POLICY_01.post_10)
@deal.post(_DEAL_POLICY_01.post_11)
@deal.ensure(_DEAL_POLICY_03.ensure_12)
@deal.ensure(_DEAL_POLICY_03.ensure_13)
@deal.post(_DEAL_POLICY_01.post_14)
@deal.ensure(_DEAL_POLICY_03.ensure_15)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def partial_moment(
    values: FloatArray,
    mse: FloatArray | None = None,
    rare_threshold: float | None = None,
) -> MomentSummary:
    """Center each block before squaring to avoid unstable raw second moments.

    n, mean, and m2=sum((x-mean)^2) admit numerically stable parallel
    composition. Optional squared prediction errors and nested tail counts
    use identical rows, rather than independent resimulated samples.
    """
    mean = float(np.mean(values))
    m2 = float(np.var(values, ddof=0)) * int(values.size)
    if rare_threshold is None:
        counts = (0, 0, 0)
    else:
        # A fixed-size tuple preserves the threshold order and makes the
        # arity explicit to both type checkers.
        counts = (
            int(np.count_nonzero(values > 2.0)),
            int(np.count_nonzero(values > 3.0)),
            int(np.count_nonzero(values > rare_threshold)),
        )
    return {
        'n': int(values.size),
        'mean': mean,
        'm2': m2,
        'mse_sum': float(np.sum(mse)) if mse is not None else 0.0,
        'counts': counts,
    }


# Typed predicates for merge_moments; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundMergeMomentsPre:

    """Immutable named validators for R75Bound merge moments pre."""

    post_10: Callable[[MomentSummary], bool | str]
    post_11: Callable[[MomentSummary], bool | str]
    post_14: Callable[[MomentSummary], bool | str]


_DEAL_POLICY_04: Final[DealPolicyR75boundMergeMomentsPre] = (
    DealPolicyR75boundMergeMomentsPre(
        post_10=(
            lambda result: result['n'] > 0
            and result['m2'] >= 0
            and (result['mse_sum'] >= 0)
        ),
        post_11=(
            lambda result: math.isfinite(result['mean'])
            and math.isfinite(result['m2'])
        ),
        post_14=(
            lambda result: 0
            <= result['counts'][2]
            <= result['counts'][1]
            <= result['counts'][0]
            <= result['n']
        ),
    )
)


# Typed predicates for merge_moments; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_merge_moments_pre(TypedDict):
    """Exact bound pre argument record for merge_moments."""

    parts: list[MomentSummary]
    method: str


@dataclass(frozen=True, slots=True)
class DealPolicyR75boundMergeMomentsEnsure:

    """Immutable named validators for R75Bound merge moments ensure."""

    pre_01: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_02: Callable[[Mapping[str, object]], bool | str]
    pre_03: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_04: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_05: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_06: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_07: Callable[[_R75Bound_merge_moments_pre], bool | str]
    pre_08: Callable[[_R75Bound_merge_moments_pre], bool | str]


_DEAL_POLICY_05: Final[DealPolicyR75boundMergeMomentsEnsure] = (
    DealPolicyR75boundMergeMomentsEnsure(
        pre_01=(lambda _: _['method'] in ('chan', 'two_pass')),
        pre_02=(
            lambda _: isinstance(_['parts'], list)
            and bool(cast(Sequence[object], _['parts']))
        ),
        pre_03=(
            lambda _: all(
                (
                    isinstance(cast(object, item), dict)
                    and {'n', 'mean', 'm2', 'mse_sum', 'counts'} <= item.keys()
                    for item in _['parts']
                ),
            )
        ),
        pre_04=(
            lambda _: all(
                (
                    type(item['n']) is int and item['n'] > 0
                    for item in _['parts']
                ),
            )
        ),
        pre_05=(
            lambda _: all(
                (
                    math.isfinite(item['mean'])
                    and math.isfinite(item['m2'])
                    and math.isfinite(item['mse_sum'])
                    for item in _['parts']
                ),
            )
        ),
        pre_06=(
            lambda _: all(
                (
                    item['m2'] >= 0 and item['mse_sum'] >= 0
                    for item in _['parts']
                ),
            )
        ),
        pre_07=(
            lambda _: all((len(item['counts']) == 3 for item in _['parts']))
        ),
        pre_08=(
            lambda _: all(
                (
                    item['counts'][0]
                    >= item['counts'][1]
                    >= item['counts'][2]
                    >= 0
                    for item in _['parts']
                ),
            )
        ),
    )
)


class _R75Bound_merge_moments_ensure(TypedDict):
    """Exact bound ensure argument record for merge_moments."""

    parts: list[MomentSummary]
    method: str
    result: MomentSummary


@dataclass(frozen=True, slots=True)
class DealPolicyMergeMoments:

    """Immutable named validators for merge moments."""

    ensure_09: Callable[[_R75Bound_merge_moments_ensure], bool | str]
    ensure_12: Callable[[_R75Bound_merge_moments_ensure], bool | str]
    ensure_13: Callable[[_R75Bound_merge_moments_ensure], bool | str]
    ensure_15: Callable[[_R75Bound_merge_moments_ensure], bool | str]


_DEAL_POLICY_06: Final[DealPolicyMergeMoments] = DealPolicyMergeMoments(
    ensure_09=(
        lambda _: _['result']['n'] == sum((item['n'] for item in _['parts']))
    ),
    ensure_12=(
        lambda _: _['result']['counts']
        == tuple(
            (
                sum((item['counts'][i] for item in _['parts']))
                for i in range(3)
            ),
        )
    ),
    ensure_13=(
        lambda _: math.isclose(
            _['result']['mse_sum'],
            math.fsum((item['mse_sum'] for item in _['parts'])),
            rel_tol=1e-13,
            abs_tol=1e-12,
        )
    ),
    ensure_15=(
        lambda _: _['method'] != 'two_pass'
        or _['result']['mean']
        == math.fsum((item['n'] * item['mean'] for item in _['parts']))
        / _['result']['n']
    ),
)


@deal.pre(_DEAL_POLICY_05.pre_01)
@deal.pre(_DEAL_POLICY_05.pre_02)
@deal.pre(_DEAL_POLICY_05.pre_03)
@deal.pre(_DEAL_POLICY_05.pre_04)
@deal.pre(_DEAL_POLICY_05.pre_05)
@deal.pre(_DEAL_POLICY_05.pre_06)
@deal.pre(_DEAL_POLICY_05.pre_07)
@deal.pre(_DEAL_POLICY_05.pre_08)
@deal.ensure(_DEAL_POLICY_06.ensure_09)
@deal.post(_DEAL_POLICY_04.post_10)
@deal.post(_DEAL_POLICY_04.post_11)
@deal.ensure(_DEAL_POLICY_06.ensure_12)
@deal.ensure(_DEAL_POLICY_06.ensure_13)
@deal.post(_DEAL_POLICY_04.post_14)
@deal.ensure(_DEAL_POLICY_06.ensure_15)
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
@deal.has('network')
def merge_moments(
    parts: list[MomentSummary], method: str = 'chan',
) -> MomentSummary:
    """Merge partial centered moments without ignoring between-block shifts.

    For block means m_A,m_B, counts n_A,n_B and sums M2_A,M2_B,
    the new M2 is M2_A + M2_B + (m_B-m_A)^2*n_A*n_B/(n_A+n_B).
    The default Chan strategy preserves the fixed ascending block order.
    The two_pass strategy preserves the weighted fsum mean and separately
    sums within- and between-group variation for completed replicates.
    The strategies agree in exact arithmetic but may differ in floating
    point. Counts and squared prediction errors share one additive path.
    """
    if method == 'two_pass':
        # Retain the report's previous weighted fsum order exactly.
        n = sum(item['n'] for item in parts)
        mean = math.fsum(item['n'] * item['mean'] for item in parts) / n
        within = math.fsum(item['m2'] for item in parts)
        between = math.fsum(
            item['n'] * (item['mean'] - mean) ** 2 for item in parts
        )
        m2 = within + between
    else:
        # Retain the block worker's fixed-order Chan recurrence.
        n, mean, m2 = 0, 0.0, 0.0
        for item in parts:
            size = item['n']
            new_total = n + size
            delta = item['mean'] - mean
            mean += delta * (size / new_total)
            m2 += item['m2'] + delta * delta * (n * size / new_total)
            n = new_total
    # These additive quantities do not depend on the variance strategy.
    counts = (
        sum(item['counts'][0] for item in parts),
        sum(item['counts'][1] for item in parts),
        sum(item['counts'][2] for item in parts),
    )
    return {
        'n': n,
        'mean': mean,
        'm2': m2,
        'mse_sum': math.fsum(item['mse_sum'] for item in parts),
        'counts': counts,
    }

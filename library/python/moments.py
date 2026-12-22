"""Canonical centered-moment reduction shared by Dask and IQ-gap studies.

NumPy calculates block means and centered variances; the parallel
Chan and two-pass merges retain between-block and between-replicate
variation. Inputs and outputs carry the
original Deal contracts, including the worker transport allowance.
No model-specific sampling or file I/O belongs in this module.

Researcher/requester: Anders Hellström.
AI disclosure: AI-assisted source consolidation; regression checks pending.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypedDict, cast

import deal
import numpy as np
from numpy.typing import NDArray

from library.python.numeric import exact_python_int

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
class _R75BoundPartialMomentPre(TypedDict):
    """Exact bound pre argument record for partial_moment."""

    values: FloatArray
    mse: FloatArray | None
    rare_threshold: float | None


class _R75BoundPartialMomentEnsure(TypedDict):
    """Exact bound ensure argument record for partial_moment."""

    values: FloatArray
    mse: FloatArray | None
    rare_threshold: float | None
    result: MomentSummary


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
type _PartialMomentValidator1 = Callable[
    [_R75BoundPartialMomentPre],
    bool | str,
]
type _PartialMomentValidator2 = Callable[
    [_R75BoundPartialMomentEnsure],
    bool | str,
]


class DealPolicyPartialMoment(NamedTuple):
    """Guard bounded sample vectors and exact block-summary invariants."""

    sample_array: Callable[[Mapping[str, object]], bool | str]
    nonempty_vector: _PartialMomentValidator1
    floating_samples: _PartialMomentValidator1
    block_budget: _PartialMomentValidator1
    mse_shape: _PartialMomentValidator1
    floating_mse: _PartialMomentValidator1
    rare_domain: _PartialMomentValidator1
    count_conserved: _PartialMomentValidator2
    counts_bounded: _PartialMomentValidator2
    absent_rare_counts: _PartialMomentValidator2
    absent_mse_sum: _PartialMomentValidator2


_DEAL_ARGS_03: Final[
    tuple[
        Callable[[Mapping[str, object]], bool | str], _PartialMomentValidator1,
        _PartialMomentValidator1, _PartialMomentValidator1,
        _PartialMomentValidator1, _PartialMomentValidator1,
        _PartialMomentValidator1, _PartialMomentValidator2,
        _PartialMomentValidator2, _PartialMomentValidator2,
        _PartialMomentValidator2,
    ]
] = (
    # sample_array
    lambda _: isinstance(_['values'], np.ndarray),
    # nonempty_vector
    lambda _: _['values'].ndim == 1 and _['values'].size >= 1,
    # floating_samples
    lambda _: np.issubdtype(_['values'].dtype, np.floating),
    # block_budget
    lambda _: _['values'].size <= 2000000,
    # mse_shape
    (
        lambda _: _['mse'] is None
        or (
            isinstance(cast(object, _['mse']), np.ndarray)
            and _['mse'].shape == _['values'].shape
        )
    ),
    # floating_mse
    (
        lambda _: _['mse'] is None
        or np.issubdtype(_['mse'].dtype, np.floating)
    ),
    # rare_domain
    (
        lambda _: _['rare_threshold'] is None
        or (
            isinstance(_['rare_threshold'], float)
            and math.isfinite(_['rare_threshold'])
            and (_['rare_threshold'] > 3)
        )
    ),
    # count_conserved
    lambda _: _['result']['n'] == _['values'].size,
    # counts_bounded
    (
        lambda _: all(
            (
                exact_python_int(count) and 0 <= count <= _['values'].size
                for count in _['result']['counts']
            ),
        )
    ),
    # absent_rare_counts
    (
        lambda _: _['rare_threshold'] is not None
        or _['result']['counts'] == (0, 0, 0)
    ),
    # absent_mse_sum
    lambda _: _['mse'] is not None or _['result']['mse_sum'] == 0,
)


_DEAL_POLICY_03: Final[DealPolicyPartialMoment] = (
    DealPolicyPartialMoment(*_DEAL_ARGS_03)
)


@deal.pre(_DEAL_POLICY_03.sample_array)
@deal.pre(_DEAL_POLICY_03.nonempty_vector)
@deal.pre(_DEAL_POLICY_03.floating_samples)
@deal.pre(_DEAL_POLICY_03.block_budget)
@deal.pre(_DEAL_POLICY_03.mse_shape)
@deal.pre(_DEAL_POLICY_03.floating_mse)
@deal.pre(_DEAL_POLICY_03.rare_domain)
@deal.ensure(_DEAL_POLICY_03.count_conserved)
@deal.post(_DEAL_POLICY_01.post_09)
@deal.post(_DEAL_POLICY_01.post_10)
@deal.post(_DEAL_POLICY_01.post_11)
@deal.ensure(_DEAL_POLICY_03.counts_bounded)
@deal.ensure(_DEAL_POLICY_03.absent_rare_counts)
@deal.post(_DEAL_POLICY_01.post_14)
@deal.ensure(_DEAL_POLICY_03.absent_mse_sum)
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


# Typed predicates for merge_moments; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundMergeMomentsPre(TypedDict):
    """Exact bound pre argument record for merge_moments."""

    parts: list[MomentSummary]
    method: str


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[_R75BoundMergeMomentsPre], bool | str]


class _R75BoundMergeMomentsEnsure(TypedDict):
    """Exact bound ensure argument record for merge_moments."""

    parts: list[MomentSummary]
    method: str
    result: MomentSummary


type _MergeMomentsValidator1 = Callable[[MomentSummary], bool | str]
type _MergeMomentsValidator2 = Callable[
    [_R75BoundMergeMomentsEnsure],
    bool | str,
]


class DealPolicyMergeMoments(NamedTuple):
    """Guard merge inputs and exact sample, tail and moment conservation."""

    nonnegative_summaries: _MergeMomentsValidator1
    nested_result_counts: _MergeMomentsValidator1
    merge_method: _PolicyValidator1
    nonempty_parts: Callable[[Mapping[str, object]], bool | str]
    part_schema: _PolicyValidator1
    positive_sizes: _PolicyValidator1
    finite_summaries: _PolicyValidator1
    nonnegative_parts: _PolicyValidator1
    triple_counts: _PolicyValidator1
    nested_part_counts: _PolicyValidator1
    sample_conservation: _MergeMomentsValidator2
    tail_conservation: _MergeMomentsValidator2
    mse_conservation: _MergeMomentsValidator2
    two_pass_mean: _MergeMomentsValidator2


_DEAL_ARGS_06: Final[
    tuple[
        _MergeMomentsValidator1, _MergeMomentsValidator1, _PolicyValidator1,
        Callable[[Mapping[str, object]], bool | str], _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _MergeMomentsValidator2,
        _MergeMomentsValidator2, _MergeMomentsValidator2,
        _MergeMomentsValidator2,
    ]
] = (
    # nonnegative_summaries
    (
        lambda result: result['n'] > 0
        and result['m2'] >= 0
        and (result['mse_sum'] >= 0)
    ),
    # nested_result_counts
    (
        lambda result: 0
        <= result['counts'][2]
        <= result['counts'][1]
        <= result['counts'][0]
        <= result['n']
    ),
    # merge_method
    lambda _: _['method'] in ('chan', 'two_pass'),
    # nonempty_parts
    (
        lambda _: isinstance(_['parts'], list)
        and bool(cast(Sequence[object], _['parts']))
    ),
    # part_schema
    (
        lambda _: all(
            (
                isinstance(cast(object, item), dict)
                and {'n', 'mean', 'm2', 'mse_sum', 'counts'} <= item.keys()
                for item in _['parts']
            ),
        )
    ),
    # positive_sizes
    (
        lambda _: all(
            (
                exact_python_int(item['n']) and item['n'] > 0
                for item in _['parts']
            ),
        )
    ),
    # finite_summaries
    (
        lambda _: all(
            (
                math.isfinite(item['mean'])
                and math.isfinite(item['m2'])
                and math.isfinite(item['mse_sum'])
                for item in _['parts']
            ),
        )
    ),
    # nonnegative_parts
    (
        lambda _: all(
            (
                item['m2'] >= 0 and item['mse_sum'] >= 0
                for item in _['parts']
            ),
        )
    ),
    # triple_counts
    lambda _: all(len(item['counts']) == 3 for item in _['parts']),
    # nested_part_counts
    (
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
    # sample_conservation
    lambda _: _['result']['n'] == sum(item['n'] for item in _['parts']),
    # tail_conservation
    (
        lambda _: _['result']['counts']
        == tuple(
            (
                sum((item['counts'][i] for item in _['parts']))
                for i in range(3)
            ),
        )
    ),
    # mse_conservation
    (
        lambda _: math.isclose(
            _['result']['mse_sum'],
            math.fsum(item['mse_sum'] for item in _['parts']),
            rel_tol=1e-13,
            abs_tol=1e-12,
        )
    ),
    # two_pass_mean
    (
        lambda _: _['method'] != 'two_pass'
        or _['result']['mean']
        == math.fsum(item['n'] * item['mean'] for item in _['parts'])
        / _['result']['n']
    ),
)


_DEAL_POLICY_06: Final[DealPolicyMergeMoments] = (
    DealPolicyMergeMoments(*_DEAL_ARGS_06)
)


@deal.pre(_DEAL_POLICY_06.merge_method)
@deal.pre(_DEAL_POLICY_06.nonempty_parts)
@deal.pre(_DEAL_POLICY_06.part_schema)
@deal.pre(_DEAL_POLICY_06.positive_sizes)
@deal.pre(_DEAL_POLICY_06.finite_summaries)
@deal.pre(_DEAL_POLICY_06.nonnegative_parts)
@deal.pre(_DEAL_POLICY_06.triple_counts)
@deal.pre(_DEAL_POLICY_06.nested_part_counts)
@deal.ensure(_DEAL_POLICY_06.sample_conservation)
@deal.post(_DEAL_POLICY_06.nonnegative_summaries)
@deal.post(_DEAL_POLICY_01.post_09)
@deal.ensure(_DEAL_POLICY_06.tail_conservation)
@deal.ensure(_DEAL_POLICY_06.mse_conservation)
@deal.post(_DEAL_POLICY_06.nested_result_counts)
@deal.ensure(_DEAL_POLICY_06.two_pass_mean)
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

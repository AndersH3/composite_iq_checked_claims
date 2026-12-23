"""Chunked IQ-gap simulations with worker-local sufficient statistics.

Chunked synthetic IQ-gap experiments with worker-local sufficient
statistics.

Anders Hellström requested the comparison of independent people and correlated
scores. NumPy supplies sampling and reduction, SciPy supplies analytic
reference
values, Dask schedules bounded blocks, and Deal checks callable boundaries.
No participant data enter this module. The CLI records run-specific provenance.
"""

import argparse
import math
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

# The CLI is launched from its analysis directory; Makefile sets PYTHONPATH.
import deal
import numpy as np
from dask.delayed import Delayed
from scipy.integrate import quad
from scipy.stats import foldnorm, norm

from library.python.moments import (
    FloatArray,
    MomentSummary,
    merge_moments,
    partial_moment,
)
from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
    parse_random_seeds,
)
from reporting.block_simulations import compute, delayed
from reporting.provenance import digest, dump

MODES = (
    'Gaussian',
    'Shared mixture',
    'Smooth mixture',
    'Block',
    'Conditional',
)
# Use distinct clauses for each estimand rather than one large compound
# predicate.
# Floating-point tolerances here are for summation, not statistical
# uncertainty.
MOMENT_RTOL = 1e-10
MOMENT_ATOL = 1e-7

# One fixed coefficient of the cross-group normal construction: the
# independent component has variance 1 - (1/3)^2 = 8/9. Compute its
# binary64 square root once, outside every simulation block.
BLOCK_RESIDUAL_WEIGHT: Final = math.sqrt(8.0 / 9.0)


class _IQArguments(argparse.Namespace):
    """Options populated by the bounded IQ-gap campaign parser."""

    rows_per_replicate: int
    replicates: int
    block: int
    workers: int
    output_dir: Path


class _IQScenarioRow(TypedDict):
    """Existing JSON result fields for one synthetic IQ-gap scenario."""

    label: str
    k: int
    rho: float
    mode: str
    means: list[float]
    analytic: list[float]
    mcse: list[float]
    passed: bool
    replicate_means: list[list[float]]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = (
    Callable[[int, int, int, float, float, float, str], bool | str]
)
type _PolicyValidator2 = (
    Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
)
type _PolicyValidator3 = (
    Callable[
        [
            int,
            int,
            int,
            float,
            float,
            float,
            str,
            tuple[MomentSummary, MomentSummary, MomentSummary],
        ],
        bool | str,
    ]
)


# Typed predicates for simulate_block; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicySimulateBlock(NamedTuple):
    """Immutable named validators for simulate block."""

    pre_01: _PolicyValidator1
    pre_02: _PolicyValidator1
    pre_03: _PolicyValidator1
    pre_04: _PolicyValidator1
    pre_05: _PolicyValidator1
    pre_06: _PolicyValidator1
    pre_07: _PolicyValidator1
    pre_08: _PolicyValidator1
    pre_09: _PolicyValidator1
    pre_10: _PolicyValidator1
    pre_11: _PolicyValidator1
    pre_12: _PolicyValidator1
    pre_13: _PolicyValidator1
    pre_14: _PolicyValidator1
    pre_15: _PolicyValidator1
    pre_16: _PolicyValidator1
    pre_17: _PolicyValidator1
    post_18: Callable[[object], bool | str]
    post_19: _PolicyValidator2
    post_20: _PolicyValidator2
    post_21: _PolicyValidator2
    post_22: _PolicyValidator2
    ensure_23: _PolicyValidator3
    post_24: _PolicyValidator2
    post_25: _PolicyValidator2
    ensure_26: _PolicyValidator3
    ensure_27: _PolicyValidator3
    ensure_28: _PolicyValidator3


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, Callable[[object], bool | str],
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator3, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator3,
    ]
] = (
    # pre_01
    (lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(seed)),
    # pre_02
    (lambda seed, n, k, rho, mu, sigma, mode: 0 <= seed < 2**64),
    # pre_03
    (lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(n)),
    # pre_04
    (lambda seed, n, k, rho, mu, sigma, mode: 2 <= n <= 1000000),
    # pre_05
    (lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(k)),
    # pre_06
    (lambda seed, n, k, rho, mu, sigma, mode: 2 <= k <= 100),
    # pre_07
    (
        lambda seed, n, k, rho, mu, sigma, mode: type(rho) in (float, int)
    ),
    # pre_08
    (lambda seed, n, k, rho, mu, sigma, mode: -1 <= rho <= 1),
    # pre_09
    (
        lambda seed, n, k, rho, mu, sigma, mode: k >= 2
        and rho >= -1.0 / (k - 1)
    ),
    # pre_10
    (lambda seed, n, k, rho, mu, sigma, mode: type(mu) in (float, int)),
    # pre_11
    (lambda seed, n, k, rho, mu, sigma, mode: abs(mu) <= 1000),
    # pre_12
    (
        lambda seed, n, k, rho, mu, sigma, mode: type(sigma) in (float, int)
    ),
    # pre_13
    (lambda seed, n, k, rho, mu, sigma, mode: 0 < sigma <= 100),
    # pre_14
    (lambda seed, n, k, rho, mu, sigma, mode: mode in MODES),
    # pre_15
    (
        lambda seed, n, k, rho, mu, sigma, mode: mode == 'Gaussian'
        or rho == 0.6
    ),
    # pre_16
    (
        lambda seed, n, k, rho, mu, sigma, mode: mode != 'Conditional'
        or k == 2
    ),
    # pre_17
    (
        lambda seed, n, k, rho, mu, sigma, mode: mode
        in ('Gaussian', 'Conditional')
        or k == 5
    ),
    # post_18
    (
        lambda result: isinstance(result, tuple)
        and len(cast(Sequence[object], result)) == 3
    ),
    # post_19
    (
        lambda result: all(
            (
                math.isfinite(row['mean']) and math.isfinite(row['m2'])
                for row in result
            ),
        )
    ),
    # post_20
    (lambda result: all(row['m2'] >= 0 for row in result)),
    # post_21
    (
        lambda result: 0
        <= result[0]['mean']
        <= result[1]['mean'] + MOMENT_ATOL
    ),
    # post_22
    (
        lambda result: abs(result[2]['mean'])
        <= result[0]['mean'] + MOMENT_ATOL
    ),
    # ensure_23
    (
        lambda seed, n, k, rho, mu, sigma, mode, result: all(
            (row['n'] == n for row in result),
        )
    ),
    # post_24
    (
        lambda result: all(row['counts'] == (0, 0, 0) for row in result)
    ),
    # post_25
    (lambda result: all(row['mse_sum'] == 0 for row in result)),
    # ensure_26
    (
        lambda seed, n, k, rho, mu, sigma, mode, result: k != 2
        or result[0] == result[1]
    ),
    # ensure_27
    (
        lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Block'
        or result[0] == result[1]
    ),
    # ensure_28
    (
        lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Gaussian'
        or rho != 1
        or all(row['mean'] == row['m2'] == 0 for row in result)
    ),
)


_DEAL_POLICY_01: Final[DealPolicySimulateBlock] = (
    DealPolicySimulateBlock(*_DEAL_ARGS_01)
)


# Contract: Before call: seed has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: seed lies in [0, 2 ** 64).
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: n has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: Before call: k has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_01.pre_05)
# Contract: Before call: k lies in [2, 100].
@deal.pre(_DEAL_POLICY_01.pre_06)
# Contract: Before call: the exact runtime type of rho belongs to (float, int).
@deal.pre(_DEAL_POLICY_01.pre_07)
# Contract: Before call: rho lies in [-1, 1].
@deal.pre(_DEAL_POLICY_01.pre_08)
# Contract: Before call: (k is at least 2; and rho is at least -1.0 / (k - 1)).
@deal.pre(_DEAL_POLICY_01.pre_09)
# Contract: Before call: the exact runtime type of mu belongs to (float, int).
@deal.pre(_DEAL_POLICY_01.pre_10)
# Contract: Before call: the absolute value of mu is at most 1000.
@deal.pre(_DEAL_POLICY_01.pre_11)
# Contract: Before call: the exact runtime type of sigma belongs to (float,
#   int).
@deal.pre(_DEAL_POLICY_01.pre_12)
# Contract: Before call: sigma lies in (0, 100].
@deal.pre(_DEAL_POLICY_01.pre_13)
# Contract: Before call: mode belongs to MODES.
@deal.pre(_DEAL_POLICY_01.pre_14)
# Contract: Before call: if mode differs from 'Gaussian', then rho equals 0.6.
@deal.pre(_DEAL_POLICY_01.pre_15)
# Contract: Before call: if mode equals 'Conditional', then k equals 2.
@deal.pre(_DEAL_POLICY_01.pre_16)
# Contract: Before call: (mode belongs to ('Gaussian', 'Conditional'); or k
#   equals 5).
@deal.pre(_DEAL_POLICY_01.pre_17)
# Contract: On return: (result is an instance of tuple; and the number of items
#   in result equals 3).
@deal.post(_DEAL_POLICY_01.post_18)
# Contract: On return: for every row in result, (row['mean'] is finite; and
#   row['m2'] is finite).
@deal.post(_DEAL_POLICY_01.post_19)
# Contract: On return: for every row in result, row['m2'] is at least 0.
@deal.post(_DEAL_POLICY_01.post_20)
# Contract: On return: result[0]['mean'] lies in [0, result[1]['mean'] +
#   MOMENT_ATOL].
@deal.post(_DEAL_POLICY_01.post_21)
# Contract: On return: the absolute value of result[2]['mean'] is at most
#   result[0]['mean'] + MOMENT_ATOL.
@deal.post(_DEAL_POLICY_01.post_22)
# Contract: Input/output relation: for every row in result, row['n'] equals n.
@deal.ensure(_DEAL_POLICY_01.ensure_23)
# Contract: On return: for every row in result, row['counts'] equals (0, 0, 0).
@deal.post(_DEAL_POLICY_01.post_24)
# Contract: On return: for every row in result, row['mse_sum'] equals 0.
@deal.post(_DEAL_POLICY_01.post_25)
# Contract: Input/output relation: if k equals 2, then result[0] equals
#   result[1].
@deal.ensure(_DEAL_POLICY_01.ensure_26)
# Contract: Input/output relation: if mode equals 'Block', then result[0]
#   equals result[1].
@deal.ensure(_DEAL_POLICY_01.ensure_27)
# Contract: Input/output relation: if mode equals 'Gaussian', then rho differs
#   from 1 or for every row in result, row['mean'] equals row['m2']; and
#   row['m2'] equals 0.
@deal.ensure(_DEAL_POLICY_01.ensure_28)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, MemoryError.
@deal.raises(ValueError, TypeError, OverflowError, MemoryError)
# Contract: Allow only these declared Deal effects: network, random, import.
@deal.has('network', 'random', 'import')
def simulate_block(
    seed: int, n: int, k: int, rho: float, mu: float, sigma: float, mode: str,
) -> tuple[MomentSummary, MomentSummary, MomentSummary]:
    """Generate one bounded block and return three centered-moment records.

    Rows are synthetic batteries or independent pairs. The seed selects a local
    PCG64 generator, not a mathematical proof of independence. The projection
    includes singular correlation boundaries. Conditional rows fix X1 at 145;
    block-model rows measure the cross-group gap. No participant input or I/O.
    Invalid model parameters violate the documented preconditions; allocation
    failures are not converted into simulated observations.
    """
    rng = np.random.Generator(np.random.PCG64(seed))
    z = rng.standard_normal((n, k))
    if mode == 'Block':
        # Four within-group pairs have correlation one; six have
        # correlation 1/3.
        # The first component uses NumPy's vector division by the fixed
        # positive integer 3; the independent weight is a model constant.
        raw_second: object = cast(
            object, np.divide(z[:, 0], 3) + BLOCK_RESIDUAL_WEIGHT * z[:, 1],
        )
        if not isinstance(raw_second, np.ndarray) or cast(
            object, raw_second.dtype,
        ) != np.dtype(np.float64):
            raise TypeError(
                'Block cross-group scores must be a binary64 array',
            )
        # The runtime dtype check establishes the array's scalar type.
        second = cast(FloatArray, raw_second)
        scores = mu + sigma * np.column_stack(
            (z[:, 0], z[:, 0], z[:, 0], second, second),
        )
    elif mode == 'Conditional':
        scores = np.column_stack(
            (
                np.full(n, 145.0),
                mu + rho * (145 - mu) + sigma * np.sqrt(1 - rho**2) * z[:, 0],
            ),
        )
    else:
        # Mixture choice is per person, not per test. The Gaussian case
        # uses a scalar correlation, whereas mixtures broadcast a column.
        c: float | FloatArray
        if mode == 'Shared mixture':
            c = np.where(rng.random((n, 1)) < rho, 1.0, 0.0)
        elif mode == 'Smooth mixture':
            c = np.where(rng.random((n, 1)) < 0.5, 0.3, 0.9)
        else:
            c = rho
        center = z.mean(axis=1, keepdims=True)
        scores = mu + sigma * (
            np.sqrt(1 - c) * (z - center)
            + np.sqrt(np.maximum(0, 1 + (k - 1) * c)) * center
        )
    signed = (
        scores[:, 0] - scores[:, -1]
        if mode == 'Block'
        else scores[:, 0] - scores[:, 1]
    )
    # Center before squaring via the existing shared reducer; no raw-moment
    # subtraction or duplicate pooling algorithm is maintained here.
    return (
        partial_moment(np.abs(signed)),
        partial_moment(np.ptp(scores, axis=1)),
        partial_moment(signed),
    )


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator4 = Callable[[int, float, float, float, str], bool | str]
type _PolicyValidator5 = Callable[[FloatArray], bool | str]
type _PolicyValidator6 = (
    Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]
)


# Separate the analytic reference from the random-number implementation.
# Typed predicates for analytic_means; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyAnalyticMeans(NamedTuple):
    """Immutable named validators for analytic means."""

    pre_01: _PolicyValidator4
    pre_02: _PolicyValidator4
    pre_03: _PolicyValidator4
    pre_04: _PolicyValidator4
    pre_05: _PolicyValidator4
    pre_06: _PolicyValidator4
    pre_07: _PolicyValidator4
    pre_08: _PolicyValidator4
    pre_09: _PolicyValidator4
    pre_10: _PolicyValidator4
    pre_11: _PolicyValidator4
    pre_12: _PolicyValidator4
    pre_13: _PolicyValidator4
    post_14: _PolicyValidator5
    post_15: _PolicyValidator5
    post_16: _PolicyValidator5
    post_17: _PolicyValidator5
    ensure_18: _PolicyValidator6
    ensure_19: _PolicyValidator6
    ensure_20: _PolicyValidator6
    ensure_21: _PolicyValidator6
    ensure_22: _PolicyValidator6


_DEAL_ARGS_02: Final[
    tuple[
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator5, _PolicyValidator5,
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator6,
        _PolicyValidator6, _PolicyValidator6, _PolicyValidator6,
        _PolicyValidator6,
    ]
] = (
    # pre_01
    (lambda k, rho, mu, sigma, mode: exact_python_int(k)),
    # pre_02
    (lambda k, rho, mu, sigma, mode: 2 <= k <= 100),
    # pre_03
    (lambda k, rho, mu, sigma, mode: type(rho) in (float, int)),
    # pre_04
    (lambda k, rho, mu, sigma, mode: -1 <= rho <= 1),
    # pre_05
    (lambda k, rho, mu, sigma, mode: k >= 2 and rho >= -1.0 / (k - 1)),
    # pre_06
    (lambda k, rho, mu, sigma, mode: type(mu) in (float, int)),
    # pre_07
    (lambda k, rho, mu, sigma, mode: abs(mu) <= 1000),
    # pre_08
    (lambda k, rho, mu, sigma, mode: type(sigma) in (float, int)),
    # pre_09
    (lambda k, rho, mu, sigma, mode: 0 < sigma <= 100),
    # pre_10
    (lambda k, rho, mu, sigma, mode: mode in MODES),
    # pre_11
    (lambda k, rho, mu, sigma, mode: mode == 'Gaussian' or rho == 0.6),
    # pre_12
    (lambda k, rho, mu, sigma, mode: mode != 'Conditional' or k == 2),
    # pre_13
    (
        lambda k, rho, mu, sigma, mode: mode in ('Gaussian', 'Conditional')
        or k == 5
    ),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    # post_14
    (
        lambda result: isinstance(cast(object, result), np.ndarray)
        and result.shape == (3,)
    ),
    # post_15
    (lambda result: bool(np.isfinite(result).all())),
    # Keep comparisons in the array's existing floating dtype. Indexed
    # one-element slices avoid NumPy's incompletely typed scalar extraction;
    # all() reduces the exact same inequalities to a Python truth value.
    # The independent shape postcondition requires exactly three elements.
    # post_16
    (
        lambda result: bool(
            (result[:1] >= 0).all()
            and (result[:1] <= result[1:2] + MOMENT_ATOL).all(),
        )
    ),
    # post_17
    (
        lambda result: bool(
            (np.abs(result[2:3]) <= result[:1] + MOMENT_ATOL).all(),
        )
    ),
    # ensure_18
    (
        lambda k, rho, mu, sigma, mode, result: mode == 'Conditional'
        or result[2] == 0
    ),
    # ensure_19
    (
        lambda k, rho, mu, sigma, mode, result: k != 2
        or result[0] == result[1]
    ),
    # ensure_20
    (
        lambda k, rho, mu, sigma, mode, result: mode != 'Block'
        or result[0] == result[1]
    ),
    # ensure_21
    (
        lambda k, rho, mu, sigma, mode, result: rho != 1
        or np.count_nonzero(result) == 0
    ),
    # ensure_22
    (
        lambda k, rho, mu, sigma, mode, result: mode != 'Conditional'
        or math.isclose(float(result[2:3].reshape(())), (1 - rho) * (145 - mu))
    ),
)


_DEAL_POLICY_02: Final[DealPolicyAnalyticMeans] = (
    DealPolicyAnalyticMeans(*_DEAL_ARGS_02)
)


# Contract: Before call: k has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: Before call: k lies in [2, 100].
@deal.pre(_DEAL_POLICY_02.pre_02)
# Contract: Before call: the exact runtime type of rho belongs to (float, int).
@deal.pre(_DEAL_POLICY_02.pre_03)
# Contract: Before call: rho lies in [-1, 1].
@deal.pre(_DEAL_POLICY_02.pre_04)
# Contract: Before call: (k is at least 2; and rho is at least -1.0 / (k - 1)).
@deal.pre(_DEAL_POLICY_02.pre_05)
# Contract: Before call: the exact runtime type of mu belongs to (float, int).
@deal.pre(_DEAL_POLICY_02.pre_06)
# Contract: Before call: the absolute value of mu is at most 1000.
@deal.pre(_DEAL_POLICY_02.pre_07)
# Contract: Before call: the exact runtime type of sigma belongs to (float,
#   int).
@deal.pre(_DEAL_POLICY_02.pre_08)
# Contract: Before call: sigma lies in (0, 100].
@deal.pre(_DEAL_POLICY_02.pre_09)
# Contract: Before call: mode belongs to MODES.
@deal.pre(_DEAL_POLICY_02.pre_10)
# Contract: Before call: if mode differs from 'Gaussian', then rho equals 0.6.
@deal.pre(_DEAL_POLICY_02.pre_11)
# Contract: Before call: if mode equals 'Conditional', then k equals 2.
@deal.pre(_DEAL_POLICY_02.pre_12)
# Contract: Before call: (mode belongs to ('Gaussian', 'Conditional'); or k
#   equals 5).
@deal.pre(_DEAL_POLICY_02.pre_13)
# Contract: On return: (result is an instance of np.ndarray; and result.shape
#   equals (3,)).
@deal.post(_DEAL_POLICY_02.post_14)
# Contract: On return: np.isfinite(result).all() is truthy (nonempty or
#   nonzero).
@deal.post(_DEAL_POLICY_02.post_15)
# Contract: On return: (result[:1] >= 0).all() and (result[:1] <= result[1:2] +
#   MOMENT_ATOL).all() is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_02.post_16)
# Contract: On return: (np.abs(result[2:3]) <= result[:1] + MOMENT_ATOL).all()
#   is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_02.post_17)
# Contract: Input/output relation: if mode differs from 'Conditional', then
#   result[2] equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_18)
# Contract: Input/output relation: if k equals 2, then result[0] equals
#   result[1].
@deal.ensure(_DEAL_POLICY_02.ensure_19)
# Contract: Input/output relation: if mode equals 'Block', then result[0]
#   equals result[1].
@deal.ensure(_DEAL_POLICY_02.ensure_20)
# Contract: Input/output relation: if rho equals 1, then
#   np.count_nonzero(result) equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_21)
# Contract: Input/output relation: if mode equals 'Conditional', then
#   float(result[2:3].reshape(())) agrees numerically with (1 - rho) * (145 -
#   mu) at the function's default tolerances.
@deal.ensure(_DEAL_POLICY_02.ensure_22)
def analytic_means(
    k: int, rho: float, mu: float, sigma: float, mode: str,
) -> FloatArray:
    """Evaluate the three model means without random draws or Dask tasks.

    The result orders absolute gap, range, and signed gap. The Gaussian
    two-score and duplicated-group cases have closed forms; other ranges use
    SciPy quadrature. The folded-normal library handles nonzero conditional
    means. Returned decimals are approximations, not certified enclosures.
    """
    if mode == 'Conditional':
        delta = (1 - rho) * (145 - mu)
        tau = sigma * math.sqrt(1 - rho**2)
        # Avoid overflow in standardizing a near-degenerate conditional law.
        # Beyond 40 SDs the folded correction is below binary64 resolution.
        if tau == 0 or abs(delta) >= 40 * tau:
            gap = abs(delta)
        elif delta == 0:
            gap = tau * math.sqrt(2 / math.pi)
        else:
            # The preceding branch excludes zero tau, so standardization
            # is scalar real division, not a dynamically typed NumPy ufunc.
            gap = foldnorm.mean(abs(delta) / tau, scale=tau)
        return np.array([gap, gap, delta])
    if mode == 'Block':
        gap = 2 * sigma * math.sqrt((2 / 3) / math.pi)
        return np.array([gap, gap, 0.0])
    scale = math.sqrt(1 - rho)
    if mode == 'Shared mixture':
        scale = 1 - rho
    elif mode == 'Smooth mixture':
        scale = (math.sqrt(0.7) + math.sqrt(0.1)) / 2
    gap = 2 * sigma * scale / math.sqrt(math.pi)
    if k == 2 or scale == 0:
        return np.array([gap, gap, 0.0])
    # The order-statistic density is k phi(x) Phi(x)^(k-1).
    a = quad(
        lambda x: k * x * norm.pdf(x) * norm.cdf(x) ** (k - 1),
        -np.inf,
        np.inf,
        epsabs=1e-11,
    )[0]
    return np.array([gap, 2 * sigma * scale * a, 0.0])


# Explicit typed signatures preserve Deal's argument binding at each boundary.
_IQScenario = tuple[int, int, float, str]
_IQGraphPre = Callable[[_IQArguments, list[int], int, _IQScenario], bool]
_IQGraphEnsure = Callable[
    [_IQArguments, list[int], int, _IQScenario, list[Delayed]],
    bool,
]
_IQResultsPre = Callable[[object, int, int], bool]
_IQResults = tuple[tuple[MomentSummary, MomentSummary, MomentSummary], ...]
_IQResultsPost = Callable[[_IQResults], bool]
_IQResultsEnsure = Callable[[object, int, int, _IQResults], bool]


type _IqBlockTasksCombinedCheck1 = _IQGraphPre
type _IqBlockTasksCombinedCheck2 = Callable[[list[Delayed]], bool]


class DealPolicyIqBlockTasksCombined(NamedTuple):
    """Typed validators for the graph boundary."""

    bounded_block: _IqBlockTasksCombinedCheck1
    rows_cover_block: _IqBlockTasksCombinedCheck1
    whole_blocks: _IqBlockTasksCombinedCheck1
    block_count: _IqBlockTasksCombinedCheck1
    replicate_count: _IqBlockTasksCombinedCheck1
    minimum_replicates: _IqBlockTasksCombinedCheck1
    unique_roots: _IqBlockTasksCombinedCheck1
    exact_roots: _IqBlockTasksCombinedCheck1
    root_domain: _IqBlockTasksCombinedCheck1
    scenario_index: _IqBlockTasksCombinedCheck1
    test_count: _IqBlockTasksCombinedCheck1
    correlation: _IqBlockTasksCombinedCheck1
    model: _IqBlockTasksCombinedCheck1
    graph_size: _IQGraphEnsure
    task_class: _IqBlockTasksCombinedCheck2
    task_identity: _IqBlockTasksCombinedCheck2


_DEAL_ARGS_IQ_GRAPH_1_COMBINED: Final[
    tuple[
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IqBlockTasksCombinedCheck1,
        _IQGraphEnsure,
        _IqBlockTasksCombinedCheck2,
        _IqBlockTasksCombinedCheck2,
    ]
] = (
    # bounded_block
    lambda args, seeds, blocks, scenario: 2 <= args.block <= 1000000,
    # rows_cover_block
    lambda args, seeds, blocks, scenario: (
        args.rows_per_replicate >= args.block
    ),
    # whole_blocks
    lambda args, seeds, blocks, scenario: (
        args.block > 0 and args.rows_per_replicate % args.block == 0
    ),
    # block_count
    lambda args, seeds, blocks, scenario: (
        args.block > 0 and blocks == args.rows_per_replicate // args.block
    ),
    # replicate_count
    lambda args, seeds, blocks, scenario: len(seeds) == args.replicates,
    # minimum_replicates
    lambda args, seeds, blocks, scenario: len(seeds) >= 2,
    # unique_roots
    lambda args, seeds, blocks, scenario: len(set(seeds)) == len(seeds),
    # exact_roots
    lambda args, seeds, blocks, scenario: all(
        exact_python_int(seed) for seed in seeds
    ),
    # root_domain
    lambda args, seeds, blocks, scenario: all(
        0 <= seed < 2**32 for seed in seeds
    ),
    # scenario_index
    lambda args, seeds, blocks, scenario: scenario[0] >= 0,
    # test_count
    lambda args, seeds, blocks, scenario: scenario[1] >= 2,
    # correlation
    lambda args, seeds, blocks, scenario: (
        scenario[1] >= 2 and -1 / (scenario[1] - 1) <= scenario[2] <= 1
    ),
    # model
    lambda args, seeds, blocks, scenario: scenario[3] in MODES,
    # graph_size
    lambda args, seeds, blocks, scenario, result: (
        len(result) == len(seeds) * blocks
    ),
    # task_class
    lambda result: all(
        isinstance(task, Delayed) for task in cast(Sequence[object], result)
    ),
    # task_identity
    lambda result: (
        len({cast(object, task.key) for task in result}) == len(result)
    ),
)


_DEAL_POLICY_IQ_GRAPH_1: Final[DealPolicyIqBlockTasksCombined] = (
    DealPolicyIqBlockTasksCombined(*_DEAL_ARGS_IQ_GRAPH_1_COMBINED)
)


# Contract: Before call: args.block lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.bounded_block)
# Contract: Before call: args.rows_per_replicate is at least args.block.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.rows_cover_block)
# Contract: Before call: (args.block is greater than 0; and
#   args.rows_per_replicate % args.block equals 0).
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.whole_blocks)
# Contract: Before call: (args.block is greater than 0; and blocks equals
#   args.rows_per_replicate // args.block).
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.block_count)
# Contract: Before call: the number of items in seeds equals args.replicates.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.replicate_count)
# Contract: Before call: the number of items in seeds is at least 2.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.minimum_replicates)
# Contract: Before call: the number of items in the set of seeds equals the
#   number of items in seeds.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.unique_roots)
# Contract: Before call: for every seed in seeds, seed has the exact built-in
#   integer type.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.exact_roots)
# Contract: Before call: for every seed in seeds, seed lies in [0, 2 ** 32).
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.root_domain)
# Contract: Before call: scenario[0] is at least 0.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.scenario_index)
# Contract: Before call: scenario[1] is at least 2.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.test_count)
# Contract: Before call: (scenario[1] is at least 2; and scenario[2] lies in
#   [-1 / (scenario[1] - 1), 1]).
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.correlation)
# Contract: Before call: scenario[3] belongs to MODES.
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.model)
# Contract: Input/output relation: the number of items in result equals
#   len(seeds) * blocks.
@deal.ensure(_DEAL_POLICY_IQ_GRAPH_1.graph_size)
# Contract: On return: for every task in result, task is an instance of
#   Delayed.
@deal.post(_DEAL_POLICY_IQ_GRAPH_1.task_class)
# Contract: On return: the number of items in {cast(object, task.key) for task
#   in result} equals the number of items in result.
@deal.post(_DEAL_POLICY_IQ_GRAPH_1.task_identity)
# Contract: Permit only these exception types to escape: TypeError, ValueError,
#   OverflowError.
@deal.raises(TypeError, ValueError, OverflowError)
def _iq_block_tasks(
    args: _IQArguments,
    seeds: list[int],
    blocks: int,
    scenario: _IQScenario,
) -> list[Delayed]:
    """Build the ordered delayed blocks for exactly one IQ-gap scenario.

    Each root owns its replicate; scenario and block indexes identify the
    unchanged SeedSequence stream. No scheduler is executed here.
    """
    index, k, rho, mode = scenario
    # Each selected file root owns its replicate. Domain-separate by
    # model tag, scenario and block rather than changing the child-stream
    # numbering when the CLI replicate count or scheduling order changes.
    tasks: list[Delayed] = []
    for seed in seeds:
        for j in range(blocks):
            # Preserve the exact root/tag/scenario/block address and
            # uint64 request. NumPy's tolist converts the one word to
            # a Python integer without a floating-point conversion.
            state = np.random.SeedSequence(
                (seed, 1004, index, j),
            ).generate_state(1, dtype=np.uint64)
            if state.shape != (1,) or cast(
                object, state.dtype,
            ) != np.dtype(np.uint64):
                raise TypeError(
                    'IQ substream state must be one native uint64',
                )
            words: object = cast(object, state.tolist())
            if not isinstance(words, list):
                raise TypeError('IQ substream state must contain one word')
            if len(cast(Sequence[object], words)) != 1:
                raise ValueError(
                    'IQ substream state must contain exactly one word',
                )
            seed_word = cast(Sequence[object], words)[0]
            if not exact_python_int(seed_word) or not 0 <= seed_word < 2**64:
                raise TypeError(
                    'IQ substream seed must be an unsigned 64-bit word',
                )
            raw_task: object = delayed(simulate_block, pure=False)(
                seed_word, args.block, k, rho, 100.0, 15.0, mode,
            )
            if not isinstance(raw_task, Delayed):
                raise TypeError(
                    'IQ simulation block must be a Delayed task',
                )
            tasks.append(raw_task)
    return tasks


type _CheckedIqResultsCombinedCheck1 = _IQResultsPre
type _CheckedIqResultsCombinedCheck2 = _IQResultsEnsure
type _CheckedIqResultsCombinedCheck3 = _IQResultsPost


class DealPolicyCheckedIqResultsCombined(NamedTuple):
    """Typed validators for the results boundary."""

    expected_integer: _CheckedIqResultsCombinedCheck1
    expected_positive: _CheckedIqResultsCombinedCheck1
    block_integer: _CheckedIqResultsCombinedCheck1
    block_domain: _CheckedIqResultsCombinedCheck1
    same_result: _CheckedIqResultsCombinedCheck2
    expected_size: _CheckedIqResultsCombinedCheck2
    triple: _CheckedIqResultsCombinedCheck3
    complete_schema: _CheckedIqResultsCombinedCheck3
    count_integer: _CheckedIqResultsCombinedCheck3
    sample_count: _CheckedIqResultsCombinedCheck2
    mean_scalar: _CheckedIqResultsCombinedCheck3
    m2_scalar: _CheckedIqResultsCombinedCheck3
    mse_scalar: _CheckedIqResultsCombinedCheck3
    counts_shape: _CheckedIqResultsCombinedCheck3
    counts_integer: _CheckedIqResultsCombinedCheck3


_DEAL_ARGS_IQ_RESULTS_1_COMBINED: Final[
    tuple[
        _CheckedIqResultsCombinedCheck1,
        _CheckedIqResultsCombinedCheck1,
        _CheckedIqResultsCombinedCheck1,
        _CheckedIqResultsCombinedCheck1,
        _CheckedIqResultsCombinedCheck2,
        _CheckedIqResultsCombinedCheck2,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck2,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
        _CheckedIqResultsCombinedCheck3,
    ]
] = (
    # expected_integer
    lambda raw_resolved, expected_count, block_size: exact_python_int(
        expected_count,
    ),
    # expected_positive
    lambda raw_resolved, expected_count, block_size: expected_count > 0,
    # block_integer
    lambda raw_resolved, expected_count, block_size: exact_python_int(
        block_size,
    ),
    # block_domain
    lambda raw_resolved, expected_count, block_size: (
        2 <= block_size <= 1000000
    ),
    # same_result
    lambda raw_resolved, expected_count, block_size, result: (
        result is raw_resolved
    ),
    # expected_size
    lambda raw_resolved, expected_count, block_size, result: (
        len(result) == expected_count
    ),
    # triple
    lambda result: all(len(block) == 3 for block in result),
    # complete_schema
    lambda result: all(
        set(row) == {'n', 'mean', 'm2', 'mse_sum', 'counts'}
        for block in result
        for row in block
    ),
    # count_integer
    lambda result: all(
        exact_python_int(row['n']) for block in result for row in block
    ),
    # sample_count
    lambda raw_resolved, expected_count, block_size, result: all(
        row['n'] == block_size for block in result for row in block
    ),
    # mean_scalar
    lambda result: all(
        type(row['mean']) in (int, float) for block in result for row in block
    ),
    # m2_scalar
    lambda result: all(
        type(row['m2']) in (int, float) for block in result for row in block
    ),
    # mse_scalar
    lambda result: all(
        type(row['mse_sum']) in (int, float)
        for block in result
        for row in block
    ),
    # counts_shape
    lambda result: all(
        len(row['counts']) == 3 for block in result for row in block
    ),
    # counts_integer
    lambda result: all(
        exact_python_int(count)
        for block in result
        for row in block
        for count in row['counts']
    ),
)


_DEAL_POLICY_IQ_RESULTS_1: Final[DealPolicyCheckedIqResultsCombined] = (
    DealPolicyCheckedIqResultsCombined(*_DEAL_ARGS_IQ_RESULTS_1_COMBINED)
)


# Contract: Before call: expected_count has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.expected_integer)
# Contract: Before call: expected_count is greater than 0.
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.expected_positive)
# Contract: Before call: block_size has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.block_integer)
# Contract: Before call: block_size lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.block_domain)
# Contract: Input/output relation: result is identical to raw_resolved.
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_1.same_result)
# Contract: Input/output relation: the number of items in result equals
#   expected_count.
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_1.expected_size)
# Contract: On return: for every block in result, the number of items in block
#   equals 3.
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.triple)
# Contract: On return: for every block in result, then row in block, the set of
#   row equals {'n', 'mean', 'm2', 'mse_sum', 'counts'}.
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.complete_schema)
# Contract: On return: for every block in result, then row in block, row['n']
#   has the exact built-in integer type.
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.count_integer)
# Contract: Input/output relation: for every block in result, then row in
#   block, row['n'] equals block_size.
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_1.sample_count)
# Contract: On return: for every block in result, then row in block, the exact
#   runtime type of row['mean'] belongs to (int, float).
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.mean_scalar)
# Contract: On return: for every block in result, then row in block, the exact
#   runtime type of row['m2'] belongs to (int, float).
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.m2_scalar)
# Contract: On return: for every block in result, then row in block, the exact
#   runtime type of row['mse_sum'] belongs to (int, float).
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.mse_scalar)
# Contract: On return: for every block in result, then row in block, the number
#   of items in row['counts'] equals 3.
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.counts_shape)
# Contract: On return: for every block in result, then row in block, then count
#   in row['counts'], count has the exact built-in integer type.
@deal.post(_DEAL_POLICY_IQ_RESULTS_1.counts_integer)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
def _checked_iq_results(
    raw_resolved: object,
    expected_count: int,
    block_size: int,
) -> tuple[tuple[MomentSummary, MomentSummary, MomentSummary], ...]:
    """Check resolved IQ-gap block schemas before the shared moment merge.

    Validate the exact number of tasks, three summaries per block, the
    complete field set, numerical scalar types and nested count shape.
    Do not coerce, reorder or silently discard a worker result.
    """
    if not isinstance(raw_resolved, tuple):
        raise ValueError('Dask must return a tuple of IQ block results')
    resolved = cast(tuple[object, ...], raw_resolved)
    if len(resolved) != expected_count:
        raise ValueError('Dask returned the wrong number of IQ blocks')
    # Validate the exact worker result schema before the typed merge.
    # The shared merge_moments contracts additionally check the
    # numerical domain and conservation of the sufficient statistics.
    for block in resolved:
        if not isinstance(block, tuple):
            raise ValueError(
                'IQ block must contain three moment summaries',
            )
        summaries = cast(Sequence[object], block)
        if len(summaries) != 3:
            raise ValueError(
                'IQ block must contain three moment summaries',
            )
        for raw_summary in summaries:
            if not isinstance(raw_summary, dict):
                raise ValueError('Malformed IQ block moment summary')
            summary = cast(Mapping[object, object], raw_summary)
            if (
                set(summary) != {'n', 'mean', 'm2', 'mse_sum', 'counts'}
                or not exact_python_int(summary['n'])
                or summary['n'] != block_size
                or not all(
                    type(summary[key]) in (int, float)
                    for key in ('mean', 'm2', 'mse_sum')
                )
            ):
                raise ValueError('Malformed IQ block moment summary')
            if (
                not isinstance(counts := summary['counts'], tuple)
                or len(cast(Sequence[object], counts)) != 3
                or not all(
                    exact_python_int(count)
                    for count in cast(Sequence[object], counts)
                )
            ):
                raise ValueError('Malformed IQ block moment summary')
    # Every tuple and dictionary field was checked above. This cast
    # does not modify data or substitute for the merge contracts.
    return cast(
        tuple[tuple[MomentSummary, MomentSummary, MomentSummary], ...],
        resolved,
    )


if __name__ == '__main__':
    # Eight separately seeded replicates of five million rows per scenario.
    # Explicit worker count and bounded blocks limit memory and
    # scheduler overhead.
    import platform
    import time
    from importlib.metadata import version

    seed_catalog = parse_random_seeds(RANDOM_SEED_PATH.read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows-per-replicate', type=int, default=5_000_000)
    parser.add_argument(
        '--replicates',
        type=int,
        default=8,
        choices=range(2, len(seed_catalog.seeds) + 1),
        help=(
            'Take the first N roots from random_seeds.txt (default 8; max '
            '100)'
        ),
    )
    parser.add_argument('--block', type=int, default=250_000)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path(__file__).resolve().parent / 'simulation-data',
        help='Separate smoke evidence from production datasets',
    )
    cli_args = _IQArguments()
    parser.parse_args(namespace=cli_args)
    if not (
        2 <= cli_args.block <= 1_000_000
        and cli_args.rows_per_replicate >= cli_args.block
        and cli_args.rows_per_replicate % cli_args.block == 0
        and cli_args.replicates >= 2
        and cli_args.workers >= 1
    ):
        parser.error(
            'Require >=2 replicates, positive workers and exact bounded '
            'blocks',
        )
    deal.enable()
    cli_seeds = list(seed_catalog.seeds[: cli_args.replicates])
    scenarios = [
        ('Independent people', 2, 0.0, 'Gaussian'),
        ('Two tests', 2, 0.6, 'Gaussian'),
        ('Five tests', 5, 0.6, 'Gaussian'),
        ('Negative correlation', 5, -0.25, 'Gaussian'),
        ('Identical tests', 5, 1.0, 'Gaussian'),
        ('Shared mixture', 5, 0.6, 'Shared mixture'),
        ('Smooth mixture', 5, 0.6, 'Smooth mixture'),
        ('Block cross-group gap', 5, 0.6, 'Block'),
        ('First score 145', 2, 0.6, 'Conditional'),
        ('Ten tests', 10, 0.6, 'Gaussian'),
    ]
    blocks_per_replicate = cli_args.rows_per_replicate // cli_args.block
    total = cli_args.replicates * cli_args.rows_per_replicate
    rows: list[_IQScenarioRow] = []
    started = time.perf_counter()
    for scenario_index, (label, scenario_k, scenario_rho, scenario_mode) in (
        enumerate(scenarios)
    ):
        scenario_tasks = _iq_block_tasks(
            cli_args, cli_seeds, blocks_per_replicate,
            (scenario_index, scenario_k, scenario_rho, scenario_mode),
        )
        # Bind the unchanged scheduler settings. The external API returns
        # one object per submitted task, in submission order.
        # The external callable is variadic and may yield arbitrary objects.
        # Check the actual tuple result rather than inferring its contents.
        execute = cast(
            Callable[..., object],
            partial(
                compute, scheduler='threads', num_workers=cli_args.workers,
            ),
        )
        raw_scenario_results = execute(*scenario_tasks)
        results = _checked_iq_results(
            raw_scenario_results, len(scenario_tasks), cli_args.block,
        )
        # Pool in submission order, first within each replicate and then across
        # replicates. Shared merge_moments retains between-block variation.
        per_rep = [
            [
                merge_moments(
                    [
                        row[j]
                        for row in results[
                            rep * blocks_per_replicate:
                            (rep + 1) * blocks_per_replicate
                        ]
                    ],
                )
                for j in range(3)
            ]
            for rep in range(cli_args.replicates)
        ]
        aggregate = [
            merge_moments([row[j] for row in per_rep]) for j in range(3)
        ]
        # Keep the already validated scalar summaries for JSON separately
        # from their NumPy arrays, which are needed for the vector diagnostic.
        mean_values = [float(row['mean']) for row in aggregate]
        se_values = [
            math.sqrt(row['m2'] / (row['n'] - 1) / row['n'])
            for row in aggregate
        ]
        means = np.array(mean_values)
        se = np.array(se_values)
        exact = analytic_means(
            scenario_k, scenario_rho, 100.0, 15.0, scenario_mode,
        )
        passed = bool(np.all(np.abs(means - exact) <= 6 * se + 1e-8))
        # ndarray.tolist converts NumPy floating values to Python floats.
        # Check the three scalar elements before publishing any JSON.
        raw_exact: object = cast(object, exact.tolist())
        if not isinstance(raw_exact, list):
            raise TypeError(
                'IQ analytic means must be a list of scalar values',
            )
        analytic_values: list[float] = []
        for value in cast(Sequence[object], raw_exact):
            if not isinstance(value, float):
                raise TypeError('IQ analytic mean must be a Python float')
            analytic_values.append(value)
        if len(analytic_values) != 3:
            raise ValueError('IQ analytic means must contain three estimands')
        # JSON stores ordinary Python floats for the three estimands.
        # Preserve their order and the full replicate-means evidence.
        rows.append(
            {
                'label': label,
                'k': scenario_k,
                'rho': scenario_rho,
                'mode': scenario_mode,
                'means': mean_values,
                'analytic': analytic_values,
                'mcse': se_values,
                'passed': passed,
                'replicate_means': [
                    [row['mean'] for row in replicate] for replicate in per_rep
                ],
            },
        )
    if digest(RANDOM_SEED_PATH) != seed_catalog.sha256:
        raise ValueError('Random seed catalog changed during simulation')
    output = cli_args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Keep the same four parser settings and omit the output directory.
    settings = {
        'rows_per_replicate': cli_args.rows_per_replicate,
        'replicates': cli_args.replicates,
        'block': cli_args.block,
        'workers': cli_args.workers,
    }
    # Bind the new experiment to the exact seed file and ordered root
    # prefix. Old summary.json files retain their historical single seed.
    metadata = {
        'seeds': cli_seeds,
        'seed_source': {
            'path': 'random_seeds.txt',
            'sha256': seed_catalog.sha256,
        },
        'seed_derivation': (
            'SeedSequence((root,1004,scenario_index,'
            'block_index)).generate_state(1, dtype=uint64)'
        ),
        'rows_per_scenario': total,
        'settings': settings,
        'elapsed_seconds': time.perf_counter() - started,
        'source_sha256': digest(Path(__file__)),
        'bit_generator': 'PCG64',
        'scheduler': 'threads',
        'shared_seed_parser_sha256': digest(
            Path(__file__).resolve().parents[2] / 'library/python/numeric.py',
        ),
        'shared_reducer_sha256': digest(
            Path(__file__).resolve().parents[2] / 'library/python/moments.py',
        ),
        'provenance_sha256': digest(
            Path(__file__).resolve().parents[2] / 'reporting/provenance.py',
        ),
        'dask_adapter_sha256': digest(
            Path(__file__).resolve().parents[2]
            / 'reporting/block_simulations.py',
        ),
        'python': platform.python_version(),
        'versions': {
            name: version(name) for name in ('numpy', 'scipy', 'dask', 'deal')
        },
        'rows': rows,
    }
    dump(output / 'summary.json', metadata)
    lines = [
        f"{row['label']} & {row['means'][0]:.5f} & {row['analytic'][0]:.5f} & "
        f"{row['mcse'][0]:.5f} & {row['means'][1]:.5f} & "
        f"{row['analytic'][1]:.5f} & "
        f"{row['mcse'][1]:.5f} & {'PASS' if row['passed'] else 'FAIL'} "
        + r'\\'
        for row in rows
    ]
    (output / 'results.tex').write_text(
        '\n'.join(lines) + '\n', encoding='utf-8',
    )
    (output / 'run.tex').write_text(
        f'Executed {total:,} rows per scenario in '
        f'{cli_args.replicates} replicates; '
        f'block size {cli_args.block:,}, {cli_args.workers} threads; '
        f'ordered root seeds: {", ".join(map(str, cli_seeds))}. '
        r'Catalog SHA-256: \nolinkurl{'
        + seed_catalog.sha256
        + '}. '
        + f'{sum(row["passed"] for row in rows)} of {len(rows)} scenario '
        'diagnostics passed. The generated summary.json records the '
        'full run configuration, source digests and replicate results.\n',
        encoding='utf-8',
    )
    if not all(row['passed'] for row in rows):
        raise SystemExit(
            'Monte Carlo diagnostic failed; inspect retained results',
        )

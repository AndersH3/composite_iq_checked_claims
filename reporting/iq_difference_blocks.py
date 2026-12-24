"""Worker-local synthetic IQ-gap sampling and centered-moment reduction.

The fixed block and conditional models retain their original seed, NumPy
sampling order, affine transforms and exact Deal obligations.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import Callable, Sequence
from typing import Final, NamedTuple, cast

import deal
import numpy as np

from library.python.moments import FloatArray, MomentSummary, partial_moment
from library.python.numeric import exact_python_int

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


class IQBlockRequest(NamedTuple):
    """One worker-local seed and the fixed synthetic model parameters."""

    seed: int
    n: int
    k: int
    rho: float
    mu: float
    sigma: float
    mode: str


type _PolicyValidator1 = Callable[[IQBlockRequest], bool | str]
type _PolicyValidator2 = Callable[
    [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
]
type _PolicyValidator3 = Callable[
    [IQBlockRequest, tuple[MomentSummary, MomentSummary, MomentSummary]],
    bool | str,
]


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
    (lambda request: exact_python_int(request.seed)),
    # pre_02
    (lambda request: 0 <= request.seed < 2**64),
    # pre_03
    (lambda request: exact_python_int(request.n)),
    # pre_04
    (lambda request: 2 <= request.n <= 1000000),
    # pre_05
    (lambda request: exact_python_int(request.k)),
    # pre_06
    (lambda request: 2 <= request.k <= 100),
    # pre_07
    (
        lambda request: type(request.rho) in (float, int)
    ),
    # pre_08
    (lambda request: -1 <= request.rho <= 1),
    # pre_09
    (
        lambda request: request.k >= 2
        and request.rho >= -1.0 / (request.k - 1)
    ),
    # pre_10
    (lambda request: type(request.mu) in (float, int)),
    # pre_11
    (lambda request: abs(request.mu) <= 1000),
    # pre_12
    (
        lambda request: type(request.sigma) in (float, int)
    ),
    # pre_13
    (lambda request: 0 < request.sigma <= 100),
    # pre_14
    (lambda request: request.mode in MODES),
    # pre_15
    (
        lambda request: request.mode == 'Gaussian'
        or request.rho == 0.6
    ),
    # pre_16
    (
        lambda request: request.mode != 'Conditional'
        or request.k == 2
    ),
    # pre_17
    (
        lambda request: request.mode
        in ('Gaussian', 'Conditional')
        or request.k == 5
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
        lambda request, result: all(
            (row['n'] == request.n for row in result),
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
        lambda request, result: request.k != 2
        or result[0] == result[1]
    ),
    # ensure_27
    (
        lambda request, result: request.mode != 'Block'
        or result[0] == result[1]
    ),
    # ensure_28
    (
        lambda request, result: request.mode != 'Gaussian'
        or request.rho != 1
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
    request: IQBlockRequest,
) -> tuple[MomentSummary, MomentSummary, MomentSummary]:
    """Generate one bounded block and return three centered-moment records.

    Rows are synthetic batteries or independent pairs. The seed selects a local
    PCG64 generator, not a mathematical proof of independence. The projection
    includes singular correlation boundaries. Conditional rows fix X1 at 145;
    block-model rows measure the cross-group gap. No participant input or I/O.
    Invalid model parameters violate the documented preconditions; allocation
    failures are not converted into simulated observations.
    """
    n, k, rho, mu, sigma, mode = (
        request.n,
        request.k,
        request.rho,
        request.mu,
        request.sigma,
        request.mode,
    )
    rng = np.random.Generator(np.random.PCG64(request.seed))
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

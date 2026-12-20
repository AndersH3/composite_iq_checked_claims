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
from dataclasses import dataclass
from functools import partial
from importlib import import_module
from pathlib import Path
from typing import Final, TypedDict, cast

# The CLI is launched from its analysis directory; Makefile sets PYTHONPATH.
import dask.base as dask_base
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
from reporting.provenance import digest, dump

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
    object, import_module('dask.delayed').delayed,
)
if not callable(_raw_delayed_factory):
    raise TypeError('Dask delayed factory must be callable')
delayed: Final[Callable[..., Callable[..., object]]] = cast(
    Callable[..., Callable[..., object]], _raw_delayed_factory,
)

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


# Typed predicates for simulate_block; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicySimulateBlock:
    """Immutable named validators for simulate block."""

    pre_01: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_02: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_03: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_04: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_05: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_06: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_07: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_08: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_09: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_10: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_11: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_12: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_13: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_14: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_15: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_16: Callable[[int, int, int, float, float, float, str], bool | str]
    pre_17: Callable[[int, int, int, float, float, float, str], bool | str]
    post_18: Callable[[object], bool | str]
    post_19: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    post_20: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    post_21: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    post_22: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    ensure_23: Callable[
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
    post_24: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    post_25: Callable[
        [tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str,
    ]
    ensure_26: Callable[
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
    ensure_27: Callable[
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
    ensure_28: Callable[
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


_DEAL_POLICY_01: Final[DealPolicySimulateBlock] = DealPolicySimulateBlock(
    pre_01=(lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(seed)),
    pre_02=(lambda seed, n, k, rho, mu, sigma, mode: 0 <= seed < 2**64),
    pre_03=(lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(n)),
    pre_04=(lambda seed, n, k, rho, mu, sigma, mode: 2 <= n <= 1000000),
    pre_05=(lambda seed, n, k, rho, mu, sigma, mode: exact_python_int(k)),
    pre_06=(lambda seed, n, k, rho, mu, sigma, mode: 2 <= k <= 100),
    pre_07=(
        lambda seed, n, k, rho, mu, sigma, mode: type(rho) in (float, int)
    ),
    pre_08=(lambda seed, n, k, rho, mu, sigma, mode: -1 <= rho <= 1),
    pre_09=(
        lambda seed, n, k, rho, mu, sigma, mode: k >= 2
        and rho >= -1.0 / (k - 1)
    ),
    pre_10=(lambda seed, n, k, rho, mu, sigma, mode: type(mu) in (float, int)),
    pre_11=(lambda seed, n, k, rho, mu, sigma, mode: abs(mu) <= 1000),
    pre_12=(
        lambda seed, n, k, rho, mu, sigma, mode: type(sigma) in (float, int)
    ),
    pre_13=(lambda seed, n, k, rho, mu, sigma, mode: 0 < sigma <= 100),
    pre_14=(lambda seed, n, k, rho, mu, sigma, mode: mode in MODES),
    pre_15=(
        lambda seed, n, k, rho, mu, sigma, mode: mode == 'Gaussian'
        or rho == 0.6
    ),
    pre_16=(
        lambda seed, n, k, rho, mu, sigma, mode: mode != 'Conditional'
        or k == 2
    ),
    pre_17=(
        lambda seed, n, k, rho, mu, sigma, mode: mode
        in ('Gaussian', 'Conditional')
        or k == 5
    ),
    post_18=(
        lambda result: isinstance(result, tuple)
        and len(cast(Sequence[object], result)) == 3
    ),
    post_19=(
        lambda result: all(
            (
                math.isfinite(row['mean']) and math.isfinite(row['m2'])
                for row in result
            ),
        )
    ),
    post_20=(lambda result: all(row['m2'] >= 0 for row in result)),
    post_21=(
        lambda result: 0
        <= result[0]['mean']
        <= result[1]['mean'] + MOMENT_ATOL
    ),
    post_22=(
        lambda result: abs(result[2]['mean'])
        <= result[0]['mean'] + MOMENT_ATOL
    ),
    ensure_23=(
        lambda seed, n, k, rho, mu, sigma, mode, result: all(
            (row['n'] == n for row in result),
        )
    ),
    post_24=(
        lambda result: all(row['counts'] == (0, 0, 0) for row in result)
    ),
    post_25=(lambda result: all(row['mse_sum'] == 0 for row in result)),
    ensure_26=(
        lambda seed, n, k, rho, mu, sigma, mode, result: k != 2
        or result[0] == result[1]
    ),
    ensure_27=(
        lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Block'
        or result[0] == result[1]
    ),
    ensure_28=(
        lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Gaussian'
        or rho != 1
        or all(row['mean'] == row['m2'] == 0 for row in result)
    ),
)


@deal.pre(_DEAL_POLICY_01.pre_01)
@deal.pre(_DEAL_POLICY_01.pre_02)
@deal.pre(_DEAL_POLICY_01.pre_03)
@deal.pre(_DEAL_POLICY_01.pre_04)
@deal.pre(_DEAL_POLICY_01.pre_05)
@deal.pre(_DEAL_POLICY_01.pre_06)
@deal.pre(_DEAL_POLICY_01.pre_07)
@deal.pre(_DEAL_POLICY_01.pre_08)
@deal.pre(_DEAL_POLICY_01.pre_09)
@deal.pre(_DEAL_POLICY_01.pre_10)
@deal.pre(_DEAL_POLICY_01.pre_11)
@deal.pre(_DEAL_POLICY_01.pre_12)
@deal.pre(_DEAL_POLICY_01.pre_13)
@deal.pre(_DEAL_POLICY_01.pre_14)
@deal.pre(_DEAL_POLICY_01.pre_15)
@deal.pre(_DEAL_POLICY_01.pre_16)
@deal.pre(_DEAL_POLICY_01.pre_17)
@deal.post(_DEAL_POLICY_01.post_18)
@deal.post(_DEAL_POLICY_01.post_19)
@deal.post(_DEAL_POLICY_01.post_20)
@deal.post(_DEAL_POLICY_01.post_21)
@deal.post(_DEAL_POLICY_01.post_22)
@deal.ensure(_DEAL_POLICY_01.ensure_23)
@deal.post(_DEAL_POLICY_01.post_24)
@deal.post(_DEAL_POLICY_01.post_25)
@deal.ensure(_DEAL_POLICY_01.ensure_26)
@deal.ensure(_DEAL_POLICY_01.ensure_27)
@deal.ensure(_DEAL_POLICY_01.ensure_28)
@deal.raises(ValueError, TypeError, OverflowError, MemoryError)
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


# Separate the analytic reference from the random-number implementation.
# Typed predicates for analytic_means; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyAnalyticMeans:
    """Immutable named validators for analytic means."""

    pre_01: Callable[[int, float, float, float, str], bool | str]
    pre_02: Callable[[int, float, float, float, str], bool | str]
    pre_03: Callable[[int, float, float, float, str], bool | str]
    pre_04: Callable[[int, float, float, float, str], bool | str]
    pre_05: Callable[[int, float, float, float, str], bool | str]
    pre_06: Callable[[int, float, float, float, str], bool | str]
    pre_07: Callable[[int, float, float, float, str], bool | str]
    pre_08: Callable[[int, float, float, float, str], bool | str]
    pre_09: Callable[[int, float, float, float, str], bool | str]
    pre_10: Callable[[int, float, float, float, str], bool | str]
    pre_11: Callable[[int, float, float, float, str], bool | str]
    pre_12: Callable[[int, float, float, float, str], bool | str]
    pre_13: Callable[[int, float, float, float, str], bool | str]
    post_14: Callable[[FloatArray], bool | str]
    post_15: Callable[[FloatArray], bool | str]
    post_16: Callable[[FloatArray], bool | str]
    post_17: Callable[[FloatArray], bool | str]
    ensure_18: Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]
    ensure_19: Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]
    ensure_20: Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]
    ensure_21: Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]
    ensure_22: Callable[
        [int, float, float, float, str, FloatArray], bool | str,
    ]


_DEAL_POLICY_02: Final[DealPolicyAnalyticMeans] = DealPolicyAnalyticMeans(
    pre_01=(lambda k, rho, mu, sigma, mode: exact_python_int(k)),
    pre_02=(lambda k, rho, mu, sigma, mode: 2 <= k <= 100),
    pre_03=(lambda k, rho, mu, sigma, mode: type(rho) in (float, int)),
    pre_04=(lambda k, rho, mu, sigma, mode: -1 <= rho <= 1),
    pre_05=(lambda k, rho, mu, sigma, mode: k >= 2 and rho >= -1.0 / (k - 1)),
    pre_06=(lambda k, rho, mu, sigma, mode: type(mu) in (float, int)),
    pre_07=(lambda k, rho, mu, sigma, mode: abs(mu) <= 1000),
    pre_08=(lambda k, rho, mu, sigma, mode: type(sigma) in (float, int)),
    pre_09=(lambda k, rho, mu, sigma, mode: 0 < sigma <= 100),
    pre_10=(lambda k, rho, mu, sigma, mode: mode in MODES),
    pre_11=(lambda k, rho, mu, sigma, mode: mode == 'Gaussian' or rho == 0.6),
    pre_12=(lambda k, rho, mu, sigma, mode: mode != 'Conditional' or k == 2),
    pre_13=(
        lambda k, rho, mu, sigma, mode: mode in ('Gaussian', 'Conditional')
        or k == 5
    ),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    post_14=(
        lambda result: isinstance(cast(object, result), np.ndarray)
        and result.shape == (3,)
    ),
    post_15=(lambda result: bool(np.isfinite(result).all())),
    # Keep comparisons in the array's existing floating dtype. Indexed
    # one-element slices avoid NumPy's incompletely typed scalar extraction;
    # all() reduces the exact same inequalities to a Python truth value.
    # The independent shape postcondition requires exactly three elements.
    post_16=(
        lambda result: bool(
            (result[:1] >= 0).all()
            and (result[:1] <= result[1:2] + MOMENT_ATOL).all(),
        )
    ),
    post_17=(
        lambda result: bool(
            (np.abs(result[2:3]) <= result[:1] + MOMENT_ATOL).all(),
        )
    ),
    ensure_18=(
        lambda k, rho, mu, sigma, mode, result: mode == 'Conditional'
        or result[2] == 0
    ),
    ensure_19=(
        lambda k, rho, mu, sigma, mode, result: k != 2
        or result[0] == result[1]
    ),
    ensure_20=(
        lambda k, rho, mu, sigma, mode, result: mode != 'Block'
        or result[0] == result[1]
    ),
    ensure_21=(
        lambda k, rho, mu, sigma, mode, result: rho != 1
        or np.count_nonzero(result) == 0
    ),
    ensure_22=(
        lambda k, rho, mu, sigma, mode, result: mode != 'Conditional'
        or math.isclose(float(result[2:3].reshape(())), (1 - rho) * (145 - mu))
    ),
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.pre(_DEAL_POLICY_02.pre_04)
@deal.pre(_DEAL_POLICY_02.pre_05)
@deal.pre(_DEAL_POLICY_02.pre_06)
@deal.pre(_DEAL_POLICY_02.pre_07)
@deal.pre(_DEAL_POLICY_02.pre_08)
@deal.pre(_DEAL_POLICY_02.pre_09)
@deal.pre(_DEAL_POLICY_02.pre_10)
@deal.pre(_DEAL_POLICY_02.pre_11)
@deal.pre(_DEAL_POLICY_02.pre_12)
@deal.pre(_DEAL_POLICY_02.pre_13)
@deal.post(_DEAL_POLICY_02.post_14)
@deal.post(_DEAL_POLICY_02.post_15)
@deal.post(_DEAL_POLICY_02.post_16)
@deal.post(_DEAL_POLICY_02.post_17)
@deal.ensure(_DEAL_POLICY_02.ensure_18)
@deal.ensure(_DEAL_POLICY_02.ensure_19)
@deal.ensure(_DEAL_POLICY_02.ensure_20)
@deal.ensure(_DEAL_POLICY_02.ensure_21)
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


@dataclass(frozen=True, slots=True)
class DealPolicyGraph1:
    """Typed validators for the graph boundary."""

    bounded_block: _IQGraphPre
    rows_cover_block: _IQGraphPre
    whole_blocks: _IQGraphPre
    block_count: _IQGraphPre
    replicate_count: _IQGraphPre
    minimum_replicates: _IQGraphPre


_DEAL_POLICY_IQ_GRAPH_1: Final[DealPolicyGraph1] = (
    DealPolicyGraph1(
        bounded_block=(
            lambda args, seeds, blocks, scenario: 2 <= args.block <= 1_000_000
        ),
        rows_cover_block=(
            lambda args, seeds, blocks, scenario: (
                args.rows_per_replicate >= args.block
            )
        ),
        whole_blocks=(
            lambda args, seeds, blocks, scenario: (
                args.block > 0
                and args.rows_per_replicate % args.block == 0
            )
        ),
        block_count=(
            lambda args, seeds, blocks, scenario: (
                args.block > 0
                and blocks == args.rows_per_replicate // args.block
            )
        ),
        replicate_count=(
            lambda args, seeds, blocks, scenario: len(seeds) == args.replicates
        ),
        minimum_replicates=(
            lambda args, seeds, blocks, scenario: len(seeds) >= 2
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyGraph2:
    """Typed validators for the graph boundary."""

    unique_roots: _IQGraphPre
    exact_roots: _IQGraphPre
    root_domain: _IQGraphPre
    scenario_index: _IQGraphPre
    test_count: _IQGraphPre
    correlation: _IQGraphPre


_DEAL_POLICY_IQ_GRAPH_2: Final[DealPolicyGraph2] = (
    DealPolicyGraph2(
        unique_roots=(
            lambda args, seeds, blocks, scenario: len(set(seeds)) == len(seeds)
        ),
        exact_roots=(
            lambda args, seeds, blocks, scenario: (
                all(exact_python_int(seed) for seed in seeds)
            )
        ),
        root_domain=(
            lambda args, seeds, blocks, scenario: (
                all(0 <= seed < 2**32 for seed in seeds)
            )
        ),
        scenario_index=(
            lambda args, seeds, blocks, scenario: scenario[0] >= 0
        ),
        test_count=(
            lambda args, seeds, blocks, scenario: scenario[1] >= 2
        ),
        correlation=(
            lambda args, seeds, blocks, scenario: (
                scenario[1] >= 2
                and -1 / (scenario[1] - 1) <= scenario[2] <= 1
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyGraph3:
    """Typed validators for the graph boundary."""

    model: _IQGraphPre
    graph_size: _IQGraphEnsure
    task_class: Callable[[list[Delayed]], bool]
    task_identity: Callable[[list[Delayed]], bool]


_DEAL_POLICY_IQ_GRAPH_3: Final[DealPolicyGraph3] = (
    DealPolicyGraph3(
        model=(
            lambda args, seeds, blocks, scenario: scenario[3] in MODES
        ),
        graph_size=(
            lambda args, seeds, blocks, scenario, result: (
                len(result) == len(seeds) * blocks
            )
        ),
        task_class=(
            lambda result: all(
                isinstance(task, Delayed)
                for task in cast(Sequence[object], result)
            )
        ),
        task_identity=(
            lambda result: (
                len({cast(object, task.key) for task in result})
                == len(result)
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.bounded_block)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.rows_cover_block)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.whole_blocks)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.block_count)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.replicate_count)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_1.minimum_replicates)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.unique_roots)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.exact_roots)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.root_domain)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.scenario_index)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.test_count)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_2.correlation)
@deal.pre(_DEAL_POLICY_IQ_GRAPH_3.model)
@deal.ensure(_DEAL_POLICY_IQ_GRAPH_3.graph_size)
@deal.post(_DEAL_POLICY_IQ_GRAPH_3.task_class)
@deal.post(_DEAL_POLICY_IQ_GRAPH_3.task_identity)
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
            raw_words: object = cast(object, state.tolist())
            if not isinstance(raw_words, list):
                raise TypeError('IQ substream state must contain one word')
            words = cast(Sequence[object], raw_words)
            if len(words) != 1:
                raise ValueError(
                    'IQ substream state must contain exactly one word',
                )
            seed_word = words[0]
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


@dataclass(frozen=True, slots=True)
class DealPolicyResults1:
    """Typed validators for the results boundary."""

    expected_integer: _IQResultsPre
    expected_positive: _IQResultsPre
    block_integer: _IQResultsPre
    block_domain: _IQResultsPre
    same_result: _IQResultsEnsure
    expected_size: _IQResultsEnsure


_DEAL_POLICY_IQ_RESULTS_1: Final[DealPolicyResults1] = (
    DealPolicyResults1(
        expected_integer=(
            lambda raw_resolved, expected_count, block_size: (
                exact_python_int(expected_count)
            )
        ),
        expected_positive=(
            lambda raw_resolved, expected_count, block_size: expected_count > 0
        ),
        block_integer=(
            lambda raw_resolved, expected_count, block_size: (
                exact_python_int(block_size)
            )
        ),
        block_domain=(
            lambda raw_resolved, expected_count, block_size: (
                2 <= block_size <= 1_000_000
            )
        ),
        same_result=(
            lambda raw_resolved, expected_count, block_size, result: (
                result is raw_resolved
            )
        ),
        expected_size=(
            lambda raw_resolved, expected_count, block_size, result: (
                len(result) == expected_count
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyResults2:
    """Typed validators for the results boundary."""

    triple: _IQResultsPost
    complete_schema: _IQResultsPost
    count_integer: _IQResultsPost
    sample_count: _IQResultsEnsure
    mean_scalar: _IQResultsPost
    m2_scalar: _IQResultsPost


_DEAL_POLICY_IQ_RESULTS_2: Final[DealPolicyResults2] = (
    DealPolicyResults2(
        triple=(
            lambda result: all(len(block) == 3 for block in result)
        ),
        complete_schema=(
            lambda result: all(
                set(row) == {'n', 'mean', 'm2', 'mse_sum', 'counts'}
                for block in result for row in block
            )
        ),
        count_integer=(
            lambda result: all(
                exact_python_int(row['n'])
                for block in result for row in block
            )
        ),
        sample_count=(
            lambda raw_resolved, expected_count, block_size, result: all(
                row['n'] == block_size for block in result for row in block
            )
        ),
        mean_scalar=(
            lambda result: all(
                type(row['mean']) in (int, float)
                for block in result for row in block
            )
        ),
        m2_scalar=(
            lambda result: all(
                type(row['m2']) in (int, float)
                for block in result for row in block
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyResults3:
    """Typed validators for the results boundary."""

    mse_scalar: _IQResultsPost
    counts_shape: _IQResultsPost
    counts_integer: _IQResultsPost


_DEAL_POLICY_IQ_RESULTS_3: Final[DealPolicyResults3] = (
    DealPolicyResults3(
        mse_scalar=(
            lambda result: all(
                type(row['mse_sum']) in (int, float)
                for block in result for row in block
            )
        ),
        counts_shape=(
            lambda result: all(
                len(row['counts']) == 3
                for block in result for row in block
            )
        ),
        counts_integer=(
            lambda result: all(
                exact_python_int(count)
                for block in result for row in block for count in row['counts']
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.expected_integer)
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.expected_positive)
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.block_integer)
@deal.pre(_DEAL_POLICY_IQ_RESULTS_1.block_domain)
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_1.same_result)
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_1.expected_size)
@deal.post(_DEAL_POLICY_IQ_RESULTS_2.triple)
@deal.post(_DEAL_POLICY_IQ_RESULTS_2.complete_schema)
@deal.post(_DEAL_POLICY_IQ_RESULTS_2.count_integer)
@deal.ensure(_DEAL_POLICY_IQ_RESULTS_2.sample_count)
@deal.post(_DEAL_POLICY_IQ_RESULTS_2.mean_scalar)
@deal.post(_DEAL_POLICY_IQ_RESULTS_2.m2_scalar)
@deal.post(_DEAL_POLICY_IQ_RESULTS_3.mse_scalar)
@deal.post(_DEAL_POLICY_IQ_RESULTS_3.counts_shape)
@deal.post(_DEAL_POLICY_IQ_RESULTS_3.counts_integer)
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
                or type(summary['n']) is not int
                or summary['n'] != block_size
                or not all(
                    type(summary[key]) in (int, float)
                    for key in ('mean', 'm2', 'mse_sum')
                )
                or not isinstance(counts := summary['counts'], tuple)
                or len(cast(Sequence[object], counts)) != 3
                or not all(
                    type(count) is int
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
    metadata = dict(
        seeds=cli_seeds,
        seed_source={
            'path': 'random_seeds.txt',
            'sha256': seed_catalog.sha256,
        },
        seed_derivation=(
            'SeedSequence((root,1004,scenario_index,'
            'block_index)).generate_state(1, dtype=uint64)'
        ),
        rows_per_scenario=total,
        settings=settings,
        elapsed_seconds=time.perf_counter() - started,
        source_sha256=digest(Path(__file__)),
        bit_generator='PCG64',
        scheduler='threads',
        shared_seed_parser_sha256=digest(
            Path(__file__).resolve().parents[2] / 'library/python/numeric.py',
        ),
        shared_reducer_sha256=digest(
            Path(__file__).resolve().parents[2] / 'library/python/moments.py',
        ),
        provenance_sha256=digest(
            Path(__file__).resolve().parents[2] / 'reporting/provenance.py',
        ),
        python=platform.python_version(),
        versions={
            name: version(name) for name in ('numpy', 'scipy', 'dask', 'deal')
        },
        rows=rows,
    )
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
        'ordered root seeds and '
        'catalog SHA-256 are recorded in the generated summary.json.\n',
        encoding='utf-8',
    )
    if not all(row['passed'] for row in rows):
        raise SystemExit(
            'Monte Carlo diagnostic failed; inspect retained results',
        )

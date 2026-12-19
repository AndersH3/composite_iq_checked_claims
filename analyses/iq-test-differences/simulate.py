"""Chunked synthetic IQ-gap experiments with worker-local sufficient
statistics.

Anders Hellström requested the comparison of independent people and correlated
scores. NumPy supplies sampling and reduction, SciPy supplies analytic
reference
values, Dask schedules bounded blocks, and Deal checks callable boundaries.
No participant data enter this module. The CLI records run-specific provenance.
"""

from typing import Final, TypedDict
import argparse
import math
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from importlib import import_module
from typing import cast
from pathlib import Path

# The CLI is launched from its analysis directory; Makefile sets PYTHONPATH.

import dask.base as dask_base
from dask.delayed import Delayed
import deal
import numpy as np
from scipy.integrate import quad
from scipy.stats import foldnorm, norm

from library.python.moments import (
    FloatArray,
    MomentSummary,
    merge_moments,
    partial_moment,
)
from library.python.numeric import RANDOM_SEED_PATH, parse_random_seeds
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
    object, getattr(import_module('dask.delayed'), 'delayed'),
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
_check_simulate_block_pre_01: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: type(seed) is int)

_check_simulate_block_pre_02: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: 0 <= seed < 2**64)

_check_simulate_block_pre_03: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: type(n) is int)

_check_simulate_block_pre_04: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: 2 <= n <= 1_000_000)

_check_simulate_block_pre_05: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: type(k) is int)

_check_simulate_block_pre_06: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: 2 <= k <= 100)

_check_simulate_block_pre_07: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = lambda seed, n, k, rho, mu, sigma, mode: type(rho) in (float, int)

_check_simulate_block_pre_08: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: -1 <= rho <= 1)

_check_simulate_block_pre_09: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = lambda seed, n, k, rho, mu, sigma, mode: k >= 2 and rho >= -1.0 / (k - 1)

_check_simulate_block_pre_10: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = lambda seed, n, k, rho, mu, sigma, mode: type(mu) in (float, int)

_check_simulate_block_pre_11: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: abs(mu) <= 1000)

_check_simulate_block_pre_12: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = lambda seed, n, k, rho, mu, sigma, mode: type(sigma) in (float, int)

_check_simulate_block_pre_13: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: 0 < sigma <= 100)

_check_simulate_block_pre_14: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: mode in MODES)

_check_simulate_block_pre_15: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: mode == 'Gaussian' or rho == 0.6)

_check_simulate_block_pre_16: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (lambda seed, n, k, rho, mu, sigma, mode: mode != 'Conditional' or k == 2)

_check_simulate_block_pre_17: Final[
    Callable[[int, int, int, float, float, float, str], bool | str]
] = (
    lambda seed, n, k, rho, mu, sigma, mode: mode
    in ('Gaussian', 'Conditional')
    or k == 5
)

_check_simulate_block_post_18: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, tuple)
    and len(cast(Sequence[object], result)) == 3
)

_check_simulate_block_post_19: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = lambda result: all(
    math.isfinite(row['mean']) and math.isfinite(row['m2']) for row in result
)

_check_simulate_block_post_20: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = lambda result: all(row['m2'] >= 0 for row in result)

_check_simulate_block_post_21: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = (lambda result: 0 <= result[0]['mean'] <= result[1]['mean'] + MOMENT_ATOL)

_check_simulate_block_post_22: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = (lambda result: abs(result[2]['mean']) <= result[0]['mean'] + MOMENT_ATOL)

_check_simulate_block_ensure_23: Final[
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
] = lambda seed, n, k, rho, mu, sigma, mode, result: all(
    row['n'] == n for row in result
)

_check_simulate_block_post_24: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = lambda result: all(row['counts'] == (0, 0, 0) for row in result)

_check_simulate_block_post_25: Final[
    Callable[[tuple[MomentSummary, MomentSummary, MomentSummary]], bool | str]
] = lambda result: all(row['mse_sum'] == 0 for row in result)

_check_simulate_block_ensure_26: Final[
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
] = (
    lambda seed, n, k, rho, mu, sigma, mode, result: k != 2
    or result[0] == result[1]
)

_check_simulate_block_ensure_27: Final[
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
] = (
    lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Block'
    or result[0] == result[1]
)

_check_simulate_block_ensure_28: Final[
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
] = (
    lambda seed, n, k, rho, mu, sigma, mode, result: mode != 'Gaussian'
    or rho != 1
    or all(row['mean'] == row['m2'] == 0 for row in result)
)


@deal.pre(_check_simulate_block_pre_01)
@deal.pre(_check_simulate_block_pre_02)
@deal.pre(_check_simulate_block_pre_03)
@deal.pre(_check_simulate_block_pre_04)
@deal.pre(_check_simulate_block_pre_05)
@deal.pre(_check_simulate_block_pre_06)
@deal.pre(_check_simulate_block_pre_07)
@deal.pre(_check_simulate_block_pre_08)
@deal.pre(_check_simulate_block_pre_09)
@deal.pre(_check_simulate_block_pre_10)
@deal.pre(_check_simulate_block_pre_11)
@deal.pre(_check_simulate_block_pre_12)
@deal.pre(_check_simulate_block_pre_13)
@deal.pre(_check_simulate_block_pre_14)
@deal.pre(_check_simulate_block_pre_15)
@deal.pre(_check_simulate_block_pre_16)
@deal.pre(_check_simulate_block_pre_17)
@deal.post(_check_simulate_block_post_18)
@deal.post(_check_simulate_block_post_19)
@deal.post(_check_simulate_block_post_20)
@deal.post(_check_simulate_block_post_21)
@deal.post(_check_simulate_block_post_22)
@deal.ensure(_check_simulate_block_ensure_23)
@deal.post(_check_simulate_block_post_24)
@deal.post(_check_simulate_block_post_25)
@deal.ensure(_check_simulate_block_ensure_26)
@deal.ensure(_check_simulate_block_ensure_27)
@deal.ensure(_check_simulate_block_ensure_28)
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
_check_analytic_means_pre_01: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: type(k) is int)

_check_analytic_means_pre_02: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: 2 <= k <= 100)

_check_analytic_means_pre_03: Final[
    Callable[[int, float, float, float, str], bool | str]
] = lambda k, rho, mu, sigma, mode: type(rho) in (float, int)

_check_analytic_means_pre_04: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: -1 <= rho <= 1)

_check_analytic_means_pre_05: Final[
    Callable[[int, float, float, float, str], bool | str]
] = lambda k, rho, mu, sigma, mode: k >= 2 and rho >= -1.0 / (k - 1)

_check_analytic_means_pre_06: Final[
    Callable[[int, float, float, float, str], bool | str]
] = lambda k, rho, mu, sigma, mode: type(mu) in (float, int)

_check_analytic_means_pre_07: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: abs(mu) <= 1000)

_check_analytic_means_pre_08: Final[
    Callable[[int, float, float, float, str], bool | str]
] = lambda k, rho, mu, sigma, mode: type(sigma) in (float, int)

_check_analytic_means_pre_09: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: 0 < sigma <= 100)

_check_analytic_means_pre_10: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: mode in MODES)

_check_analytic_means_pre_11: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: mode == 'Gaussian' or rho == 0.6)

_check_analytic_means_pre_12: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (lambda k, rho, mu, sigma, mode: mode != 'Conditional' or k == 2)

_check_analytic_means_pre_13: Final[
    Callable[[int, float, float, float, str], bool | str]
] = (
    lambda k, rho, mu, sigma, mode: mode in ('Gaussian', 'Conditional')
    or k == 5
)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_check_analytic_means_post_14: Final[Callable[[FloatArray], bool | str]] = (
    lambda result: isinstance(cast(object, result), np.ndarray)
    and result.shape == (3,)
)

_check_analytic_means_post_15: Final[Callable[[FloatArray], bool | str]] = (
    lambda result: bool(np.isfinite(result).all())
)

# Keep comparisons in the array's existing floating dtype. Indexed
# one-element slices avoid NumPy's incompletely typed scalar extraction;
# all() reduces the exact same inequalities to a Python truth value.
# The independent shape postcondition requires exactly three elements.
_check_analytic_means_post_16: Final[Callable[[FloatArray], bool | str]] = (
    lambda result: bool(
        (result[:1] >= 0).all()
        and (result[:1] <= result[1:2] + MOMENT_ATOL).all(),
    )
)

_check_analytic_means_post_17: Final[Callable[[FloatArray], bool | str]] = (
    lambda result: bool(
        (np.abs(result[2:3]) <= result[:1] + MOMENT_ATOL).all(),
    )
)

_check_analytic_means_ensure_18: Final[
    Callable[[int, float, float, float, str, FloatArray], bool | str]
] = (
    lambda k, rho, mu, sigma, mode, result: mode == 'Conditional'
    or result[2] == 0
)

_check_analytic_means_ensure_19: Final[
    Callable[[int, float, float, float, str, FloatArray], bool | str]
] = (lambda k, rho, mu, sigma, mode, result: k != 2 or result[0] == result[1])

_check_analytic_means_ensure_20: Final[
    Callable[[int, float, float, float, str, FloatArray], bool | str]
] = (
    lambda k, rho, mu, sigma, mode, result: mode != 'Block'
    or result[0] == result[1]
)

_check_analytic_means_ensure_21: Final[
    Callable[[int, float, float, float, str, FloatArray], bool | str]
] = (
    lambda k, rho, mu, sigma, mode, result: rho != 1
    or np.count_nonzero(result) == 0
)

_check_analytic_means_ensure_22: Final[
    Callable[[int, float, float, float, str, FloatArray], bool | str]
] = (
    lambda k, rho, mu, sigma, mode, result: mode != 'Conditional'
    or math.isclose(float(result[2:3].reshape(())), (1 - rho) * (145 - mu))
)


@deal.pre(_check_analytic_means_pre_01)
@deal.pre(_check_analytic_means_pre_02)
@deal.pre(_check_analytic_means_pre_03)
@deal.pre(_check_analytic_means_pre_04)
@deal.pre(_check_analytic_means_pre_05)
@deal.pre(_check_analytic_means_pre_06)
@deal.pre(_check_analytic_means_pre_07)
@deal.pre(_check_analytic_means_pre_08)
@deal.pre(_check_analytic_means_pre_09)
@deal.pre(_check_analytic_means_pre_10)
@deal.pre(_check_analytic_means_pre_11)
@deal.pre(_check_analytic_means_pre_12)
@deal.pre(_check_analytic_means_pre_13)
@deal.post(_check_analytic_means_post_14)
@deal.post(_check_analytic_means_post_15)
@deal.post(_check_analytic_means_post_16)
@deal.post(_check_analytic_means_post_17)
@deal.ensure(_check_analytic_means_ensure_18)
@deal.ensure(_check_analytic_means_ensure_19)
@deal.ensure(_check_analytic_means_ensure_20)
@deal.ensure(_check_analytic_means_ensure_21)
@deal.ensure(_check_analytic_means_ensure_22)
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
    args = _IQArguments()
    parser.parse_args(namespace=args)
    if not (
        2 <= args.block <= 1_000_000
        and args.rows_per_replicate >= args.block
        and args.rows_per_replicate % args.block == 0
        and args.replicates >= 2
        and args.workers >= 1
    ):
        parser.error(
            'Require >=2 replicates, positive workers and exact bounded '
            'blocks',
        )
    deal.enable()
    seeds = list(seed_catalog.seeds[: args.replicates])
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
    blocks = args.rows_per_replicate // args.block
    total = args.replicates * args.rows_per_replicate
    rows: list[_IQScenarioRow] = []
    started = time.perf_counter()
    for index, (label, k, rho, mode) in enumerate(scenarios):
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
                if type(seed_word) is not int or not 0 <= seed_word < 2**64:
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
        # Bind the unchanged scheduler settings. The external API returns
        # one object per submitted task, in submission order.
        # The external callable is variadic and may yield arbitrary objects.
        # Check the actual tuple result rather than inferring its contents.
        execute = cast(
            Callable[..., object],
            partial(compute, scheduler='threads', num_workers=args.workers),
        )
        raw_resolved = execute(*tasks)
        if not isinstance(raw_resolved, tuple):
            raise ValueError('Dask must return a tuple of IQ block results')
        resolved = cast(tuple[object, ...], raw_resolved)
        if len(resolved) != len(tasks):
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
                    or summary['n'] != args.block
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
        results = cast(
            tuple[tuple[MomentSummary, MomentSummary, MomentSummary], ...],
            resolved,
        )
        # Pool in submission order, first within each replicate and then across
        # replicates. Shared merge_moments retains between-block variation.
        per_rep = [
            [
                merge_moments(
                    [
                        row[j]
                        for row in results[rep * blocks:(rep + 1) * blocks]
                    ],
                )
                for j in range(3)
            ]
            for rep in range(args.replicates)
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
        exact = analytic_means(k, rho, 100.0, 15.0, mode)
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
                'k': k,
                'rho': rho,
                'mode': mode,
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
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Keep the same four parser settings and omit the output directory.
    settings = {
        'rows_per_replicate': args.rows_per_replicate,
        'replicates': args.replicates,
        'block': args.block,
        'workers': args.workers,
    }
    # Bind the new experiment to the exact seed file and ordered root
    # prefix. Old summary.json files retain their historical single seed.
    metadata = dict(
        seeds=seeds,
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
        f'{args.replicates} replicates; '
        f'block size {args.block:,}, {args.workers} threads; '
        'ordered root seeds and '
        'catalog SHA-256 are recorded in the generated summary.json.\n',
        encoding='utf-8',
    )
    if not all(row['passed'] for row in rows):
        raise SystemExit(
            'Monte Carlo diagnostic failed; inspect retained results',
        )

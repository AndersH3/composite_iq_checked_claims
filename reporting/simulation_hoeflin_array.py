"""Construct the independent Hoeflin lazy Dask Array graphs and numeric tasks.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)
from dataclasses import dataclass
from typing import (
    Final,
    NamedTuple,
    cast,
)

import dask.array as da
import deal
from dask.delayed import Delayed
from scipy import stats

from library.python.numeric import (
    exact_python_int,
    valid_seed_values,
)
from library.python.statistics import moment_result
from reporting.block_simulations import COUNTS
from reporting.simulation_model import (
    _ARRAY_MEAN,
    _ARRAY_SAMPLE_VAR,
    _ARRAY_SUM,
    _NEW_GENERATOR,
    _SCALAR_ARRAY,
    HOEFLIN_MODEL_COEFFICIENTS,
    PROJECTS,
    SEEDS,
    GraphConfig,
    HoeflinModelCoefficients,
    _ArrayReplicate,
    _NormalGenerator,
    delayed,
)
from reporting.simulation_reference import _PolicyValidator5

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    '_DEAL_POLICY_03',
    '_DEAL_POLICY_04',
    '_DEAL_POLICY_04_COLLECTION',
    '_PolicyValidator7',
    '_PolicyValidator9',
    'graph_hoeflin',
]


# The Hoeflin case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _HoeflinArrayInput(NamedTuple):
    """Immutable hoeflin case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    battery: HoeflinModelCoefficients
    latent: da.Array
    residual: da.Array
    rare_threshold: da.Array


_HoeflinCasePre = Callable[[_HoeflinArrayInput], bool | str]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[Delayed], bool | str]


class DealPolicyHoeflinArrayCase(NamedTuple):
    """Immutable named validators for hoeflin array case."""

    pre_trials: _HoeflinCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _HoeflinCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _HoeflinCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_battery: _HoeflinCasePre = lambda request: (
        request.battery.battery_size in COUNTS
    )
    pre_variance: _HoeflinCasePre = lambda request: (
        request.battery.variance == 0.6 + 0.4 / request.battery.battery_size
    )
    pre_weight: _HoeflinCasePre = lambda request: (
        request.battery.residual_weight
        == math.sqrt(0.4 / request.battery.battery_size)
    )
    pre_sd: _HoeflinCasePre = lambda request: (
        request.battery.sd == math.sqrt(request.battery.variance)
    )
    pre_mse: _HoeflinCasePre = lambda request: (
        request.battery.mse == 1 - 0.6 / request.battery.variance
    )
    pre_latent: _HoeflinCasePre = lambda request: (
        cast(object, request.latent.shape) == (request.stream.n,)
    )
    pre_residual: _HoeflinCasePre = lambda request: (
        cast(object, request.residual.shape) == (request.stream.n,)
    )
    pre_threshold: _HoeflinCasePre = lambda request: (
        cast(object, request.rare_threshold.shape) == ()
    )
    post_delayed: _PolicyValidator5 = lambda result: isinstance(
        result, Delayed,
    )
    post_key_type: _PolicyValidator7 = lambda result: isinstance(
        result.key, str,
    )
    post_key_nonempty: _PolicyValidator7 = lambda result: bool(
        cast(object, result.key),
    )
    post_graph: _PolicyValidator7 = lambda result: bool(
        cast(object, result.dask),
    )


_DEAL_POLICY_03: Final[DealPolicyHoeflinArrayCase] = (
    DealPolicyHoeflinArrayCase()
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_03.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_03.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_03.pre_seed)
# Contract: Before call: request.battery.battery_size belongs to COUNTS.
@deal.pre(_DEAL_POLICY_03.pre_battery)
# Contract: Before call: request.battery.variance equals 0.6 + 0.4 /
#   request.battery.battery_size.
@deal.pre(_DEAL_POLICY_03.pre_variance)
# Contract: Before call: request.battery.residual_weight equals math.sqrt(0.4 /
#   request.battery.battery_size).
@deal.pre(_DEAL_POLICY_03.pre_weight)
# Contract: Before call: request.battery.sd equals
#   math.sqrt(request.battery.variance).
@deal.pre(_DEAL_POLICY_03.pre_sd)
# Contract: Before call: request.battery.mse equals 1 - 0.6 /
#   request.battery.variance.
@deal.pre(_DEAL_POLICY_03.pre_mse)
# Contract: Before call: request.latent.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_03.pre_latent)
# Contract: Before call: request.residual.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_03.pre_residual)
# Contract: Before call: request.rare_threshold.shape equals ().
@deal.pre(_DEAL_POLICY_03.pre_threshold)
# Contract: On return: result is an instance of Delayed.
@deal.post(_DEAL_POLICY_03.post_delayed)
# Contract: On return: result.key is an instance of str.
@deal.post(_DEAL_POLICY_03.post_key_type)
# Contract: On return: result.key is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_key_nonempty)
# Contract: On return: result.dask is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _hoeflin_array_case(request: _HoeflinArrayInput) -> Delayed:
    """Construct one Hoeflin battery summary without drawing new samples.

    Reuse the shared latent and residual vectors for the given replicate.
    Keep the same score, predictor and reduction graph and return a lazy
    moment_result task. Reject invalid public Dask operation results.
    """
    # Keep identifiers on the immutable named request; only reused arrays
    # and model coefficients need local names.
    battery, latent = request.battery, request.latent
    # Only the scalar coefficients were precomputed. The vector
    # divisions remain lazy Dask elementwise operations.
    mean_score: object = cast(
        object,
        math.sqrt(0.6) * latent
        + battery.residual_weight * request.residual,
    )
    if not isinstance(mean_score, da.Array):
        raise TypeError(
            'Dask mean score must be a public Array object',
        )
    estimate_numerator: object = cast(
        object, math.sqrt(0.6) * mean_score,
    )
    if not isinstance(estimate_numerator, da.Array):
        raise TypeError(
            'Dask estimate numerator must be a public Array object',
        )
    composite: object = cast(
        object, da.divide(mean_score, battery.sd),
    )
    estimate: object = cast(
        object, da.divide(estimate_numerator, battery.variance),
    )
    if not isinstance(composite, da.Array) or not isinstance(
        estimate, da.Array,
    ):
        raise TypeError(
            'Dask vector division must return public Array objects',
        )
    meta = {
        'project': PROJECTS[0],
        'replicate': request.stream.replicate,
        'seed': request.stream.seed,
        'n_samples': request.stream.n,
        'n': battery.battery_size,
        'theory_mean': 0.0,
        'theory_variance': 1.0,
        'theory_sd': battery.sd,
        'theory_mse': battery.mse,
    }
    raw_masks = (
        cast(object, composite > 2),
        cast(object, composite > 3),
        cast(object, composite > request.rare_threshold),
    )
    if not all(isinstance(mask, da.Array) for mask in raw_masks):
        raise TypeError(
            'Dask exceedance masks must be public Array objects',
        )
    counts = tuple(
        _ARRAY_SUM(mask)
        for mask in cast(tuple[da.Array, ...], raw_masks)
    )
    squared_error: object = cast(object, (estimate - latent) ** 2)
    if not isinstance(squared_error, da.Array):
        raise TypeError(
            'Dask squared error must be a public Array object',
        )
    moments = (
        _ARRAY_MEAN(composite),
        _ARRAY_SAMPLE_VAR(composite),
        _ARRAY_MEAN(squared_error),
    )
    if not all(
        isinstance(value, da.Array) for value in (*moments, *counts)
    ):
        raise TypeError(
            'Dask reductions must return public Array objects',
        )
    raw_row: object = delayed(moment_result)(meta, *moments, counts)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator8 = Callable[[GraphConfig], bool | str]
type _PolicyValidator9 = Callable[[GraphConfig, object], bool | str]
type _PolicyValidator10 = Callable[[GraphConfig, list[Delayed]], bool | str]


# Typed predicates for graph_hoeflin; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyGraphHoeflin(NamedTuple):
    """Immutable named validators for graph hoeflin."""

    pre_01: _PolicyValidator5 = lambda config: (
        isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    )
    pre_02: _PolicyValidator8 = lambda config: (
        exact_python_int(config['trials']) and 2 <= config['trials'] <= 1000000
    )
    pre_03: _PolicyValidator8 = lambda config: (
        exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    )
    pre_04: _PolicyValidator8 = lambda config: (
        len(set(config['seeds'])) == len(config['seeds'])
    )
    ensure_06: _PolicyValidator10 = lambda config, result: (
        len(result) == len(config['seeds']) * len(COUNTS)
    )
    pre_09: _PolicyValidator8 = lambda config: valid_seed_values(
        config['seeds'],
    )
    pre_10: _PolicyValidator8 = lambda config: (
        1 <= len(config['seeds']) <= len(SEEDS)
    )
    ensure_14: _PolicyValidator10 = lambda config, result: (
        len(result) % len(COUNTS) == 0
    )
    ensure_15: _PolicyValidator10 = lambda config, result: (
        len(result) >= len(COUNTS)
    )


_DEAL_POLICY_04: Final[DealPolicyGraphHoeflin] = DealPolicyGraphHoeflin()


@dataclass(frozen=True, slots=True)
class DealPolicyGraphHoeflinCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_05: _PolicyValidator9
    ensure_11: _PolicyValidator10
    ensure_12: _PolicyValidator10
    ensure_13: _PolicyValidator10


_DEAL_POLICY_04_COLLECTION: Final[DealPolicyGraphHoeflinCollectionChecks] = (
    DealPolicyGraphHoeflinCollectionChecks(
        ensure_05=(
            lambda config, result: (
                isinstance(result, list)
                and bool(cast(Sequence[object], result))
                and all(
                    (
                        isinstance(item, Delayed)
                        for item in cast(Sequence[object], result)
                    ),
                )
            )
        ),
        ensure_11=(
            lambda config, result: all(
                (isinstance(row.key, str) and bool(row.key) for row in result),
            )
        ),
        ensure_12=(
            lambda config, result: (
                len({row.key for row in result}) == len(result)
            )
        ),
        ensure_13=(
            lambda config, result: all(
                (bool(cast(object, row.dask)) for row in result),
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 1000000]).
@deal.pre(_DEAL_POLICY_04.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, config['trials']]).
@deal.pre(_DEAL_POLICY_04.pre_03)
# Contract: Before call: the number of items in the set of config['seeds']
#   equals the number of items in config['seeds'].
@deal.pre(_DEAL_POLICY_04.pre_04)
# Contract: Input/output relation: (result is an instance of list; and result
#   is truthy (nonempty or nonzero); and for every item in result, item is an
#   instance of Delayed).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_05)
# Contract: Input/output relation: the number of items in result equals
#   len(config['seeds']) * len(COUNTS).
@deal.ensure(_DEAL_POLICY_04.ensure_06)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_04.pre_09)
# Contract: Before call: the number of items in config['seeds'] lies in [1, the
#   number of items in SEEDS].
@deal.pre(_DEAL_POLICY_04.pre_10)
# Contract: Input/output relation: for every row in result, (row.key is an
#   instance of str; and row.key is truthy (nonempty or nonzero)).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_11)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.dask is truthy
#   (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_13)
# Contract: Input/output relation: len(result) % len(COUNTS) equals 0.
@deal.ensure(_DEAL_POLICY_04.ensure_14)
# Contract: Input/output relation: the number of items in result is at least
#   the number of items in COUNTS.
@deal.ensure(_DEAL_POLICY_04.ensure_15)
def graph_hoeflin(config: GraphConfig) -> list[Delayed]:
    """Construct the exact Gaussian aggregate law with common random numbers.

    Under joint normality, a mean of N residuals has the same distribution as
    E/sqrt(N). This permits N=1000 without materializing a billion individual
    tests. Shared G/E couples the eight marginal experiments; the eight rows
    are not eight independent replications of rare-tail evidence.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    threshold_task: object = delayed(stats.norm.isf)(1e-6)
    if not isinstance(threshold_task, Delayed):
        raise TypeError('Dask threshold must be a Delayed node')
    rare_threshold = _SCALAR_ARRAY(threshold_task)
    if not isinstance(rare_threshold, da.Array):
        raise TypeError('Dask threshold must be a public Array object')
    for replicate, seed in enumerate(config['seeds'], 1):
        generator = _NEW_GENERATOR(seed)
        if not isinstance(generator, _NormalGenerator) or not callable(
            generator.standard_normal,
        ):
            raise TypeError('Dask generator must expose standard_normal')
        # Retain both stateful draws, their order and the exact chunk size.
        # Validate the lazy result class without executing any graph.
        latent = generator.standard_normal(n, chunks=chunk)
        residual = generator.standard_normal(n, chunks=chunk)
        if not isinstance(latent, da.Array) or not isinstance(
            residual, da.Array,
        ):
            raise TypeError(
                'Dask standard_normal must return public Array objects',
            )
        stream = _ArrayReplicate(n, replicate, seed)
        for battery in HOEFLIN_MODEL_COEFFICIENTS:
            rows.append(
                _hoeflin_array_case(
                    _HoeflinArrayInput(
                        stream, battery, latent, residual, rare_threshold,
                    ),
                ),
            )
    return rows

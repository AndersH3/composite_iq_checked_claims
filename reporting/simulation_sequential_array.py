"""Construct the sequential Gaussian lazy Dask Array moment graphs.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import (
    Callable,
    Sequence,
)
from dataclasses import dataclass
from typing import (
    Final,
    Literal,
    NamedTuple,
    cast,
)

import dask.array as da
import deal
from dask.delayed import Delayed

from library.python.numeric import valid_seed_values
from library.python.statistics import moment_result
from reporting.simulation_hoeflin_array import (
    _DEAL_POLICY_03,
    _DEAL_POLICY_04,
    _DEAL_POLICY_04_COLLECTION,
    _PolicyValidator7,
)
from reporting.simulation_model import (
    _ARRAY_MEAN,
    _ARRAY_ROW_MEAN,
    _ARRAY_ROW_SUM,
    _ARRAY_SAMPLE_VAR,
    _NEW_GENERATOR,
    PROJECTS,
    SEEDS,
    SEQUENTIAL_MODEL_COEFFICIENTS,
    STANDARDIZED_INITIAL_SCORE,
    GraphConfig,
    SequentialCaseCoefficients,
    SequentialInitialCoefficients,
    _ArrayReplicate,
    _NormalGenerator,
    delayed,
)
from reporting.simulation_reference import _PolicyValidator5

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    '_DEAL_POLICY_09',
    'graph_sequential',
]


class _SequentialModeInput(NamedTuple):
    """One finite or limiting law and its already built lazy score array."""

    stream: _ArrayReplicate
    r: int
    case: SequentialCaseCoefficients
    mode: Literal['population', 'conditional']
    values: da.Array
    mean: float
    variance: float


_SequentialModePre = Callable[[_SequentialModeInput], bool | str]


# Each obligation protects immediate stream identifiers, the mathematical
# mode and its published theory metadata, or the lazy array/task boundary.
class DealPolicySequentialModeTask(NamedTuple):
    """Immutable named validators for sequential mode task."""

    trials: _SequentialModePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    replicate: _SequentialModePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    seed: _SequentialModePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    initial: _SequentialModePre = lambda request: request.r in (1, 2, 3)
    future: _SequentialModePre = lambda request: (
        request.case.k in (1, 2, 10, 0)
    )
    label: _SequentialModePre = lambda request: (
        request.mode in ('population', 'conditional')
    )
    mean: _SequentialModePre = lambda request: (
        request.mean
        == (0.0 if request.mode == 'population' else request.case.mean)
    )
    variance: _SequentialModePre = lambda request: (
        request.variance
        == (
            request.case.population_variance
            if request.mode == 'population'
            else request.case.conditional_variance
        )
    )
    mean_finite: _SequentialModePre = lambda request: math.isfinite(
        request.mean,
    )
    variance_domain: _SequentialModePre = lambda request: (
        0 < request.variance <= 1
    )
    array_shape: _SequentialModePre = lambda request: (
        cast(object, request.values.shape) == (request.stream.n,)
    )
    return_key: _PolicyValidator7 = lambda result: (
        isinstance(result.key, str) and bool(result.key)
    )


_DEAL_POLICY_07: Final[DealPolicySequentialModeTask] = (
    DealPolicySequentialModeTask()
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_07.trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_07.replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_07.seed)
# Contract: Before call: request.r belongs to (1, 2, 3).
@deal.pre(_DEAL_POLICY_07.initial)
# Contract: Before call: request.case.k belongs to (1, 2, 10, 0).
@deal.pre(_DEAL_POLICY_07.future)
# Contract: Before call: request.mode belongs to ('population', 'conditional').
@deal.pre(_DEAL_POLICY_07.label)
# Contract: Before call: request.mean equals 0.0 if request.mode ==
#   'population' else request.case.mean.
@deal.pre(_DEAL_POLICY_07.mean)
# Contract: Before call: request.variance equals
#   request.case.population_variance if request.mode == 'population' else
#   request.case.conditional_variance.
@deal.pre(_DEAL_POLICY_07.variance)
# Contract: Before call: request.mean is finite.
@deal.pre(_DEAL_POLICY_07.mean_finite)
# Contract: Before call: request.variance lies in (0, 1].
@deal.pre(_DEAL_POLICY_07.variance_domain)
# Contract: Before call: request.values.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_07.array_shape)
# Contract: On return: result is an instance of Delayed.
@deal.post(_DEAL_POLICY_03.post_delayed)
# Contract: On return: (result.key is an instance of str; and result.key is
#   truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_07.return_key)
# Contract: On return: result.dask is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _sequential_mode_task(request: _SequentialModeInput) -> Delayed:
    """Build exactly one moment task for the specified sequential law.

    Retain the previous immediate identifiers, seed offset, mode suffix,
    theoretical quantities, lazy reductions and nominal result checks.
    This boundary neither computes the score array nor changes its samples.
    """
    stream, r, case, mode, values, mean, variance = request
    n, replicate, seed = stream
    k = case.k
    meta = {
        'project': PROJECTS[2],
        'replicate': replicate,
        'seed': seed + 2000 + 100 * r,
        'n_samples': n,
        'r': r,
        'k': k,
        'mode': mode + ('_limit' if k == 0 else ''),
        'theory_mean': mean,
        'theory_variance': variance,
    }
    moments = (_ARRAY_MEAN(values), _ARRAY_SAMPLE_VAR(values))
    if not all(
        isinstance(value, da.Array) for value in moments
    ):
        raise TypeError(
            'Dask reductions must return public Array objects',
        )
    raw_row: object = delayed(moment_result)(meta, *moments)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# The sequential case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _SequentialArrayInput(NamedTuple):
    """Immutable sequential case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    initial: SequentialInitialCoefficients
    case: SequentialCaseCoefficients
    latent: da.Array
    population_noise: da.Array
    future_noise: da.Array
    posterior: da.Array


_SequentialCasePre = Callable[[_SequentialArrayInput], bool | str]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator14 = Callable[[list[Delayed]], bool | str]


class DealPolicySequentialArrayCase(NamedTuple):
    """Immutable named validators for sequential array case."""

    pre_trials: _SequentialCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _SequentialCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _SequentialCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_initial: _SequentialCasePre = lambda request: (
        request.initial.r in (1, 2, 3)
    )
    pre_case: _SequentialCasePre = lambda request: (
        request.case in request.initial.cases
    )
    pre_future: _SequentialCasePre = lambda request: (
        request.case.k in (1, 2, 10, 0)
    )
    pre_mean: _SequentialCasePre = lambda request: math.isfinite(
        request.case.mean,
    )
    pre_population_variance: _SequentialCasePre = lambda request: (
        0 < request.case.population_variance <= 1
    )
    pre_conditional_variance: _SequentialCasePre = lambda request: (
        0
        < request.case.conditional_variance
        <= request.case.population_variance
    )
    pre_latent: _SequentialCasePre = lambda request: (
        cast(object, request.latent.shape) == (request.stream.n,)
    )
    pre_population_noise: _SequentialCasePre = lambda request: (
        cast(object, request.population_noise.shape)
        == (request.stream.n, request.initial.r + 10)
    )
    pre_future_noise: _SequentialCasePre = lambda request: (
        cast(object, request.future_noise.shape) == (request.stream.n, 10)
    )
    pre_posterior: _SequentialCasePre = lambda request: (
        cast(object, request.posterior.shape) == (request.stream.n,)
    )
    post_paired: _PolicyValidator14 = lambda result: len(result) == 2


_DEAL_POLICY_08: Final[DealPolicySequentialArrayCase] = (
    DealPolicySequentialArrayCase()
)


@dataclass(frozen=True, slots=True)
class DealPolicySequentialArrayCaseCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_rows: _PolicyValidator5
    post_key: _PolicyValidator14
    post_distinct: _PolicyValidator14
    post_graph: _PolicyValidator14


_DEAL_POLICY_08_COLLECTION: Final[
    DealPolicySequentialArrayCaseCollectionChecks
] = DealPolicySequentialArrayCaseCollectionChecks(
    post_rows=(
        lambda result: (
            isinstance(result, list)
            and all(
                (
                    isinstance(row, Delayed)
                    for row in cast(Sequence[object], result)
                ),
            )
        )
    ),
    post_key=(
        lambda result: all(
            (isinstance(row.key, str) and bool(row.key) for row in result),
        )
    ),
    post_distinct=(lambda result: len({row.key for row in result}) == 2),
    post_graph=(
        lambda result: all(
            (bool(cast(object, row.dask)) for row in result),
        )
    ),
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_08.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_08.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_08.pre_seed)
# Contract: Before call: request.initial.r belongs to (1, 2, 3).
@deal.pre(_DEAL_POLICY_08.pre_initial)
# Contract: Before call: request.case belongs to request.initial.cases.
@deal.pre(_DEAL_POLICY_08.pre_case)
# Contract: Before call: request.case.k belongs to (1, 2, 10, 0).
@deal.pre(_DEAL_POLICY_08.pre_future)
# Contract: Before call: request.case.mean is finite.
@deal.pre(_DEAL_POLICY_08.pre_mean)
# Contract: Before call: request.case.population_variance lies in (0, 1].
@deal.pre(_DEAL_POLICY_08.pre_population_variance)
# Contract: Before call: request.case.conditional_variance lies in (0,
#   request.case.population_variance].
@deal.pre(_DEAL_POLICY_08.pre_conditional_variance)
# Contract: Before call: request.latent.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_08.pre_latent)
# Contract: Before call: request.population_noise.shape equals
#   (request.stream.n, request.initial.r + 10).
@deal.pre(_DEAL_POLICY_08.pre_population_noise)
# Contract: Before call: request.future_noise.shape equals (request.stream.n,
#   10).
@deal.pre(_DEAL_POLICY_08.pre_future_noise)
# Contract: Before call: request.posterior.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_08.pre_posterior)
# Contract: On return: (result is an instance of list; and for every row in
#   result, row is an instance of Delayed).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_rows)
# Contract: On return: the number of items in result equals 2.
@deal.post(_DEAL_POLICY_08.post_paired)
# Contract: On return: for every row in result, (row.key is an instance of str;
#   and row.key is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_key)
# Contract: On return: the number of items in {row.key for row in result}
#   equals 2.
@deal.post(_DEAL_POLICY_08_COLLECTION.post_distinct)
# Contract: On return: for every row in result, row.dask is truthy (nonempty or
#   nonzero).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _sequential_array_case(request: _SequentialArrayInput) -> list[Delayed]:
    """Construct the population and conditional tasks for one future count.

    Share the original latent, posterior and noise arrays. The zero-count
    case denotes the limit law; finite cases retain the original slicing,
    row reductions and division. Return two lazy moment summaries in order.
    """
    # The named request already retains the shared noise vectors and stream.
    case = request.case
    r = request.initial.r
    k = case.k
    total = r + k
    if k:
        population_slice: object = cast(
            object, request.population_noise[:, :total],
        )
        future_slice: object = cast(object, request.future_noise[:, :k])
        if not isinstance(
            population_slice, da.Array,
        ) or not isinstance(future_slice, da.Array):
            raise TypeError(
                'Dask score slices must be public Array objects',
            )
        population_mean = _ARRAY_ROW_MEAN(population_slice)
        future_sum = _ARRAY_ROW_SUM(future_slice)
        if not isinstance(
            population_mean, da.Array,
        ) or not isinstance(future_sum, da.Array):
            raise TypeError(
                'Dask row reductions must be public Array objects',
            )
        population: object = cast(
            object,
            math.sqrt(0.6) * request.latent
            + math.sqrt(0.4) * population_mean,
        )
        conditional_numerator: object = cast(
            object,
            r * STANDARDIZED_INITIAL_SCORE
            + k * math.sqrt(0.6) * request.posterior
            + math.sqrt(0.4) * future_sum,
        )
        if not isinstance(conditional_numerator, da.Array):
            raise TypeError(
                'Dask conditional numerator must be a public '
                'Array object',
            )
        conditional: object = cast(
            object, da.divide(conditional_numerator, total),
        )
    else:
        population = cast(object, math.sqrt(0.6) * request.latent)
        conditional = cast(object, math.sqrt(0.6) * request.posterior)
    if not isinstance(population, da.Array) or not isinstance(
        conditional, da.Array,
    ):
        raise TypeError(
            'Dask sequential scores must be public Array objects',
        )
    # These two laws are fixed, not an open-ended list of cases. Construct
    # the two lazy tasks explicitly, in the original population/conditional
    # order. The cardinality is visible to the static linter as well as Deal.
    return [
        _sequential_mode_task(
            _SequentialModeInput(
                request.stream, r, case, 'population', population,
                0.0, case.population_variance,
            ),
        ),
        _sequential_mode_task(
            _SequentialModeInput(
                request.stream, r, case, 'conditional', conditional,
                case.mean, case.conditional_variance,
            ),
        ),
    ]


# Typed predicates for graph_sequential; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphSequential:
    """Immutable named validators for graph sequential."""

    pre_04: Callable[[GraphConfig], bool | str]
    ensure_05: Callable[[GraphConfig, object], bool | str]
    ensure_06: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_09: Final[DealPolicyGraphSequential] = DealPolicyGraphSequential(
    pre_04=(
        lambda config: bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    ),
    ensure_05=(
        lambda config, result: isinstance(result, list)
        and all(
            (
                isinstance(item, Delayed)
                for item in cast(Sequence[object], result)
            ),
        )
    ),
    ensure_06=(
        lambda config, result: len(result) == 24 * len(config['seeds'])
    ),
    ensure_13=(lambda config, result: len(result) % 24 == 0),
    ensure_14=(lambda config, result: bool(result)),
    ensure_15=(lambda config, result: len(result) >= 24),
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
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Input/output relation: (result is an instance of list; and for
#   every item in result, item is an instance of Delayed).
@deal.ensure(_DEAL_POLICY_09.ensure_05)
# Contract: Input/output relation: the number of items in result equals 24 *
#   len(config['seeds']).
@deal.ensure(_DEAL_POLICY_09.ensure_06)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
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
# Contract: Input/output relation: len(result) % 24 equals 0.
@deal.ensure(_DEAL_POLICY_09.ensure_13)
# Contract: Input/output relation: result is truthy (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_09.ensure_14)
# Contract: Input/output relation: the number of items in result is at least
#   24.
@deal.ensure(_DEAL_POLICY_09.ensure_15)
def graph_sequential(config: GraphConfig) -> list[Delayed]:
    """Generate full finite test/future vectors, plus limiting latent laws.

    Conditional sampling draws the posterior common factor directly. Rejecting
    unconditioned draws until r exact IQ values are 150 would fail for a
    continuous model. Finite vectors supply an independent implementation of
    a separate implementation using maintained Gaussian algebra.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    for replicate, seed in enumerate(config['seeds'], 1):
        for initial in SEQUENTIAL_MODEL_COEFFICIENTS:
            r = initial.r
            generator = _NEW_GENERATOR(seed + 2000 + 100 * r)
            if not isinstance(generator, _NormalGenerator) or not callable(
                generator.standard_normal,
            ):
                raise TypeError('Dask generator must expose standard_normal')
            # Preserve all three draws from the same stateful generator,
            # including their order, sizes and two-dimensional chunk shapes.
            latent = generator.standard_normal(n, chunks=chunk)
            population_noise = generator.standard_normal(
                (n, r + 10), chunks=(chunk, r + 10),
            )
            future_noise = generator.standard_normal(
                (n, 10), chunks=(chunk, 10),
            )
            if (
                not isinstance(latent, da.Array)
                or not isinstance(population_noise, da.Array)
                or not isinstance(future_noise, da.Array)
            ):
                raise TypeError(
                    'Dask standard_normal must return public Array objects',
                )
            # The ordered case records include the posterior factor and
            # theoretical moments, independent of these random arrays.
            posterior: object = cast(
                object, initial.posterior_mean + initial.posterior_sd * latent,
            )
            if not isinstance(posterior, da.Array):
                raise TypeError(
                    'Dask posterior factor must be a public Array object',
                )
            stream = _ArrayReplicate(n, replicate, seed)
            for case in initial.cases:
                rows.extend(
                    _sequential_array_case(
                        _SequentialArrayInput(
                            stream, initial, case, latent, population_noise,
                            future_noise, posterior,
                        ),
                    ),
                )
    return rows

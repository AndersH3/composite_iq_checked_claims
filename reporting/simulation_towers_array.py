"""Construct the Towers lazy Dask Array event graphs and numeric tasks.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)
from dataclasses import dataclass
from operator import getitem
from typing import (
    Final,
    NamedTuple,
    cast,
)

import dask.array as da
import deal
from dask.delayed import Delayed

from library.python.numeric import (
    exact_python_int,
    valid_seed_values,
)
from library.python.statistics import (
    EVENT_CASE_FIELDS,
    event_result,
)
from reporting.simulation_hoeflin_array import (
    _DEAL_POLICY_03,
    _PolicyValidator9,
)
from reporting.simulation_model import (
    _ARRAY_SUM,
    _NEW_GENERATOR,
    _SCALAR_ARRAY,
    PROJECTS,
    SEEDS,
    GraphConfig,
    _ArrayReplicate,
    _NormalGenerator,
    delayed,
)

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    '_DEAL_POLICY_06',
    '_DEAL_POLICY_06_COLLECTION',
    '_PolicyValidator11',
    '_PolicyValidator12',
    '_PolicyValidator13',
    'graph_towers',
]


# The Towers case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _TowersArrayInput(NamedTuple):
    """Immutable towers case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    case_table: Delayed
    select: Callable[[Delayed, str | int], object]
    case_index: int
    x: da.Array
    y: da.Array


_TowersCasePre = Callable[[_TowersArrayInput], bool | str]


class DealPolicyTowersArrayCase(NamedTuple):
    """Immutable named validators for towers array case."""

    pre_trials: _TowersCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _TowersCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _TowersCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_index: _TowersCasePre = lambda request: 0 <= request.case_index < 5
    # Delayed is callable and has dynamic attributes. Access the typed second

    # tuple slot (case_table) directly to avoid descriptor-style inference.
    pre_cases: _TowersCasePre = lambda request: bool(
        cast(object, request[1].dask),
    )
    pre_case_graph: _TowersCasePre = lambda request: (
        cast(object, request.x.chunks) == cast(object, request.y.chunks)
    )
    pre_select: _TowersCasePre = lambda request: callable(request.select)
    pre_first: _TowersCasePre = lambda request: (
        cast(object, request.x.shape) == (request.stream.n,)
    )
    pre_second: _TowersCasePre = lambda request: (
        cast(object, request.y.shape) == (request.stream.n,)
    )


_DEAL_POLICY_05: Final[DealPolicyTowersArrayCase] = DealPolicyTowersArrayCase()


@dataclass(frozen=True, slots=True)
class DealPolicyTowersArrayCaseCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_case_key: _TowersCasePre


_DEAL_POLICY_05_COLLECTION: Final[
    DealPolicyTowersArrayCaseCollectionChecks
] = DealPolicyTowersArrayCaseCollectionChecks(
    pre_case_key=(
        lambda request: (
            isinstance((key := cast(object, request[1].key)), str)
            and bool(key)
        )
    ),
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_05.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_05.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_05.pre_seed)
# Contract: Before call: request.case_index lies in [0, 5).
@deal.pre(_DEAL_POLICY_05.pre_index)
# Contract: Before call: request[1].dask is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_05.pre_cases)
# Contract: Before call: ((key := cast(object, request[1].key)) is an instance
#   of str; and key is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_05_COLLECTION.pre_case_key)
# Contract: Before call: request.x.chunks equals request.y.chunks.
@deal.pre(_DEAL_POLICY_05.pre_case_graph)
# Contract: Before call: request.select is callable.
@deal.pre(_DEAL_POLICY_05.pre_select)
# Contract: Before call: request.x.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_05.pre_first)
# Contract: Before call: request.y.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_05.pre_second)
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
def _towers_array_case(request: _TowersArrayInput) -> Delayed:
    """Construct one disjoint event partition for a shared correlated pair.

    Keep every threshold and analytic case field as a delayed projection.
    Reuse the existing two arrays and their derived seed metadata; return
    a lazy event_result task, never a resolved reference or event count.
    """
    # Delayed and callable fields are stored objects, not bound methods.
    # Literal tuple projection preserves their precise declared types.
    select = request[2]
    case: object = select(request[1], request.case_index)
    if not isinstance(case, Delayed):
        raise TypeError('Dask reference case must be a Delayed node')
    # Scalar thresholds remain lazy graph dependencies of every event
    # classification; reading/integrating references is a Dask task.
    cutoff_a: object = select(case, 'cutoff_a')
    cutoff_b: object = select(case, 'cutoff_b')
    if not isinstance(cutoff_a, Delayed) or not isinstance(
        cutoff_b, Delayed,
    ):
        raise TypeError(
            'Dask reference thresholds must be Delayed nodes',
        )
    a = _SCALAR_ARRAY(cutoff_a)
    b = _SCALAR_ARRAY(cutoff_b)
    if not isinstance(a, da.Array) or not isinstance(b, da.Array):
        raise TypeError('Dask thresholds must be public Array objects')
    above_a, above_b = (
        cast(object, request.x > a), cast(object, request.y > b),
    )
    if not isinstance(above_a, da.Array) or not isinstance(
        above_b, da.Array,
    ):
        raise TypeError('Dask admissions must be public Array objects')
    raw_cells = (
        cast(object, ~above_a & ~above_b),
        cast(object, above_a & ~above_b),
        cast(object, ~above_a & above_b),
        cast(object, above_a & above_b),
    )
    if not all(isinstance(cell, da.Array) for cell in raw_cells):
        raise TypeError(
            'Dask event masks must be public Array objects',
        )
    counts = tuple(
        _ARRAY_SUM(cell)
        for cell in cast(tuple[da.Array, ...], raw_cells)
    )
    if not all(isinstance(value, da.Array) for value in counts):
        raise TypeError(
            'Dask event counts must be public Array objects',
        )
    # The graph-stage record contains immediate identifiers and
    # delayed reference projections, not just scalar str/int values.
    # Dask resolves the nested mapping before event_result executes.
    meta: dict[str, object] = {
        'project': PROJECTS[1],
        'replicate': request.stream.replicate,
        'seed': request.stream.seed + 1000,
        'n_samples': request.stream.n,
    }
    projections = {
        key: select(case, key)
        for key in EVENT_CASE_FIELDS
    }
    if not all(
        isinstance(value, Delayed) for value in projections.values()
    ):
        raise TypeError('Dask case projections must be Delayed nodes')
    meta.update(projections)
    raw_row: object = delayed(event_result)(meta, counts)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator11 = Callable[[GraphConfig, Delayed], bool | str]
type _PolicyValidator12 = Callable[[GraphConfig, Delayed, object], bool | str]
type _PolicyValidator13 = (
    Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
)


# Typed predicates for graph_towers; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyGraphTowers(NamedTuple):
    """Immutable named validators for graph towers."""

    pre_01: Callable[[object, Delayed], bool | str] = (
        lambda config, reference: (
            isinstance(config, dict)
            and {'trials', 'chunk', 'seeds'}
            <= cast(Mapping[object, object], config).keys()
        )
    )
    pre_02: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['trials']) and 2 <= config['trials'] <= 1000000
    )
    pre_03: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    )
    pre_04: _PolicyValidator11 = lambda config, reference: (
        bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_05: _PolicyValidator9 = lambda config, reference: isinstance(
        reference, Delayed,
    )
    ensure_07: _PolicyValidator13 = lambda config, reference, result: (
        len(result) == 5 * len(config['seeds'])
    )
    pre_10: _PolicyValidator11 = lambda config, reference: valid_seed_values(
        config['seeds'],
    )
    pre_11: _PolicyValidator11 = lambda config, reference: (
        1 <= len(config['seeds']) <= len(SEEDS)
    )
    ensure_14: _PolicyValidator13 = lambda config, reference, result: (
        len(result) % 5 == 0
    )
    ensure_15: _PolicyValidator13 = lambda config, reference, result: bool(
        result,
    )


_DEAL_POLICY_06: Final[DealPolicyGraphTowers] = DealPolicyGraphTowers()


@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowersCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_06: _PolicyValidator12
    ensure_12: _PolicyValidator13
    ensure_13: _PolicyValidator13


_DEAL_POLICY_06_COLLECTION: Final[DealPolicyGraphTowersCollectionChecks] = (
    DealPolicyGraphTowersCollectionChecks(
        ensure_06=(
            lambda config, reference, result: (
                isinstance(result, list)
                and all(
                    (
                        isinstance(item, Delayed)
                        for item in cast(Sequence[object], result)
                    ),
                )
            )
        ),
        ensure_12=(
            lambda config, reference, result: all(
                (isinstance(row.key, str) and bool(row.key) for row in result),
            )
        ),
        ensure_13=(
            lambda config, reference, result: (
                len({row.key for row in result}) == len(result)
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 1000000]).
@deal.pre(_DEAL_POLICY_06.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, config['trials']]).
@deal.pre(_DEAL_POLICY_06.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_06.pre_04)
# Contract: Before call: reference is an instance of Delayed.
@deal.pre(_DEAL_POLICY_06.pre_05)
# Contract: Input/output relation: (result is an instance of list; and for
#   every item in result, item is an instance of Delayed).
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_06)
# Contract: Input/output relation: the number of items in result equals 5 *
#   len(config['seeds']).
@deal.ensure(_DEAL_POLICY_06.ensure_07)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_06.pre_10)
# Contract: Before call: the number of items in config['seeds'] lies in [1, the
#   number of items in SEEDS].
@deal.pre(_DEAL_POLICY_06.pre_11)
# Contract: Input/output relation: for every row in result, (row.key is an
#   instance of str; and row.key is truthy (nonempty or nonzero)).
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_12)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_13)
# Contract: Input/output relation: len(result) % 5 equals 0.
@deal.ensure(_DEAL_POLICY_06.ensure_14)
# Contract: Input/output relation: result is truthy (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_06.ensure_15)
def graph_towers(config: GraphConfig, reference: Delayed) -> list[Delayed]:
    """Count disjoint event cells on shared correlated Dask random arrays."""
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    # Explicit pure delayed projections replace dynamic Delayed indexing.
    # Neither the reference integration nor its item lookups execute here.
    # Use the same shared reference dependency for every case and replicate.
    select: Callable[[Delayed, str | int], object] = delayed(
        getitem, pure=True,
    )
    cases: object = select(reference, 'cases')
    if not isinstance(cases, Delayed):
        raise TypeError('Dask reference cases must be a Delayed node')
    for replicate, seed in enumerate(config['seeds'], 1):
        generator = _NEW_GENERATOR(seed + 1000)
        if not isinstance(generator, _NormalGenerator) or not callable(
            generator.standard_normal,
        ):
            raise TypeError('Dask generator must expose standard_normal')
        x = generator.standard_normal(n, chunks=chunk)
        independent = generator.standard_normal(n, chunks=chunk)
        if not isinstance(x, da.Array) or not isinstance(
            independent, da.Array,
        ):
            raise TypeError(
                'Dask standard_normal must return public Array objects',
            )
        # This fixed coefficient is computed on the driver; the correlated
        # pair itself remains a lazy array built from the original draws.
        y: object = cast(
            object, 0.7 * x + math.sqrt(1 - 0.7**2) * independent,
        )
        if not isinstance(y, da.Array):
            raise TypeError('Dask correlation must return a public Array')
        stream = _ArrayReplicate(n, replicate, seed)
        for index in range(5):
            rows.append(
                _towers_array_case(
                    _TowersArrayInput(stream, cases, select, index, x, y),
                ),
            )
    return rows

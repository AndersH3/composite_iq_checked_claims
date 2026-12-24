"""Build bounded worker-local Dask graphs for all three studies.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

from collections.abc import (
    Callable,
    Sequence,
)
from dataclasses import dataclass
from typing import (
    Final,
    NamedTuple,
    cast,
)

import deal
from dask.delayed import Delayed
from scipy import stats

from library.python.numeric import (
    exact_python_int,
    valid_seed_values,
)
from reporting.block_simulations import (
    COUNTS,
    finish_event,
    finish_moment,
    hoeflin_block,
    sequential_block,
    towers_block,
)
from reporting.simulation_hoeflin_array import (
    _DEAL_POLICY_04,
    _DEAL_POLICY_04_COLLECTION,
    _PolicyValidator9,
)
from reporting.simulation_model import (
    HOEFLIN_MODEL_COEFFICIENTS,
    PROJECTS,
    SEQUENTIAL_MODEL_COEFFICIENTS,
    GraphConfig,
    delayed,
)
from reporting.simulation_sequential_array import _DEAL_POLICY_09
from reporting.simulation_towers_array import (
    _DEAL_POLICY_06,
    _DEAL_POLICY_06_COLLECTION,
    _PolicyValidator11,
    _PolicyValidator12,
    _PolicyValidator13,
)

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    'block_sizes',
    'graph_hoeflin_blocks',
    'graph_sequential_blocks',
    'graph_towers_blocks',
]

# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator15 = Callable[[int, int], bool | str]
type _PolicyValidator16 = Callable[[list[int]], bool | str]
type _PolicyValidator17 = Callable[[int, int, list[int]], bool | str]


# Typed predicates for block_sizes; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyBlockSizes(NamedTuple):
    """Immutable named validators for block sizes."""

    pre_01: _PolicyValidator15 = lambda trials, chunk: (
        exact_python_int(trials) and 2 <= trials <= 100000000
    )
    pre_02: _PolicyValidator15 = lambda trials, chunk: (
        exact_python_int(chunk) and 1 <= chunk <= 2000000
    )
    pre_03: _PolicyValidator15 = lambda trials, chunk: (
        (trials + chunk - 1) // chunk <= 1024
    )
    post_04: _PolicyValidator16 = lambda result: (
        isinstance(cast(object, result), list) and bool(result)
    )
    ensure_06: _PolicyValidator17 = lambda trials, chunk, result: (
        sum(result) == trials
    )
    ensure_07: _PolicyValidator17 = lambda trials, chunk, result: (
        max(result) <= chunk
    )
    ensure_08: _PolicyValidator17 = lambda trials, chunk, result: (
        len(result) == (trials + chunk - 1) // chunk
    )
    ensure_10: _PolicyValidator17 = lambda trials, chunk, result: (
        result[-1] == trials - chunk * (len(result) - 1)
    )
    ensure_14: _PolicyValidator17 = lambda trials, chunk, result: (
        1 <= len(result) <= 1024
    )
    ensure_15: _PolicyValidator17 = lambda trials, chunk, result: (
        1 <= result[-1] <= min(trials, chunk)
    )


_DEAL_POLICY_10: Final[DealPolicyBlockSizes] = DealPolicyBlockSizes()


@dataclass(frozen=True, slots=True)
class DealPolicyBlockSizesCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_05: _PolicyValidator16
    ensure_09: _PolicyValidator17
    ensure_11: _PolicyValidator17


_DEAL_POLICY_10_COLLECTION: Final[DealPolicyBlockSizesCollectionChecks] = (
    DealPolicyBlockSizesCollectionChecks(
        post_05=(
            lambda result: all(
                (exact_python_int(value) and value >= 1 for value in result),
            )
        ),
        ensure_09=(
            lambda trials, chunk, result: all(
                (value == chunk for value in result[:-1]),
            )
        ),
        ensure_11=(
            lambda trials, chunk, result: all(
                (value <= trials for value in result),
            )
        ),
    )
)


# Contract: Before call: (trials has the exact built-in integer type; and
#   trials lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: (chunk has the exact built-in integer type; and chunk
#   lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: Before call: (trials + chunk - 1) // chunk is at most 1024.
@deal.pre(_DEAL_POLICY_10.pre_03)
# Contract: On return: (result is an instance of list; and result is truthy
#   (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_10.post_04)
# Contract: On return: for every value in result, (value has the exact built-in
#   integer type; and value is at least 1).
@deal.post(_DEAL_POLICY_10_COLLECTION.post_05)
# Contract: Input/output relation: the sum of result equals trials.
@deal.ensure(_DEAL_POLICY_10.ensure_06)
# Contract: Input/output relation: max(result) is at most chunk.
@deal.ensure(_DEAL_POLICY_10.ensure_07)
# Contract: Input/output relation: the number of items in result equals (trials
#   + chunk - 1) // chunk.
@deal.ensure(_DEAL_POLICY_10.ensure_08)
# Contract: Input/output relation: for every value in result[:-1], value equals
#   chunk.
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_09)
# Contract: Input/output relation: result[-1] equals trials - chunk *
#   (len(result) - 1).
@deal.ensure(_DEAL_POLICY_10.ensure_10)
# Contract: Input/output relation: for every value in result, value is at most
#   trials.
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_11)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: Input/output relation: the number of items in result lies in [1,
#   1024].
@deal.ensure(_DEAL_POLICY_10.ensure_14)
# Contract: Input/output relation: result[-1] lies in [1, min(trials, chunk)].
@deal.ensure(_DEAL_POLICY_10.ensure_15)
def block_sizes(trials: int, chunk: int) -> list[int]:
    """Partition a single replicate into bounded-size, ordered sample blocks.

    Every sample contributes to exactly one block. Block index, not task
    completion order, addresses each independently seeded PRNG substream.
    """
    return [min(chunk, trials - start) for start in range(0, trials, chunk)]


# Typed predicates for graph_hoeflin_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphHoeflinBlocks:
    """Immutable named validators for graph hoeflin blocks."""

    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_06: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]
    ensure_08: Callable[[GraphConfig, Sequence[object]], bool | str]
    ensure_10: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_11: Final[DealPolicyGraphHoeflinBlocks] = (
    DealPolicyGraphHoeflinBlocks(
        pre_02=(
            lambda config: exact_python_int(config['trials'])
            and 2 <= config['trials'] <= 100000000
        ),
        pre_03=(
            lambda config: exact_python_int(config['chunk'])
            and 1 <= config['chunk'] <= 2000000
        ),
        pre_06=(
            lambda config: (config['trials'] + config['chunk'] - 1)
            // config['chunk']
            <= 1024
        ),
        ensure_07=(
            lambda config, result: isinstance(result, list)
            and len(cast(Sequence[object], result))
            == len(config['seeds']) * len(COUNTS)
        ),
        ensure_08=(
            lambda config, result: all(
                (isinstance(row, Delayed) for row in result),
            )
        ),
        ensure_10=(lambda config, result: all(row.key for row in result)),
        ensure_14=(
            lambda config, result: all(
                (isinstance(row.key, str) for row in result),
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_11.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_04.pre_09)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_11.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals len(config['seeds']) * len(COUNTS)).
@deal.ensure(_DEAL_POLICY_11.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_11.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_11.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError, KeyError, NotImplementedError.
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# Contract: Input/output relation: the number of items in result is at least
#   the number of items in COUNTS.
@deal.ensure(_DEAL_POLICY_04.ensure_15)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_11.ensure_14)
# Contract: Input/output relation: len(result) % len(COUNTS) equals 0.
@deal.ensure(_DEAL_POLICY_04.ensure_14)
def graph_hoeflin_blocks(config: GraphConfig) -> list[Delayed]:
    """Create one Dask task per common-random-number block and replicate.

    Create one Dask worker task per common-random-number block and
    replicate.

    A block evaluates all eight composite sizes, returns centered moments,
    MSEs and nested exceedance counts. Only scalar statistics cross worker
    boundaries; no per-sample or per-case scalar reduction is scheduled.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    cutoff = float(stats.norm.isf(1e-6))
    for replicate, seed in enumerate(config['seeds'], 1):
        raw_blocks: list[object] = [
            delayed(hoeflin_block)(seed, index, size, cutoff)
            for index, size in enumerate(sizes)
        ]
        if not all(isinstance(item, Delayed) for item in raw_blocks):
            raise TypeError('Dask block graph must contain Delayed nodes')
        blocks = cast(list[Delayed], raw_blocks)
        for battery in HOEFLIN_MODEL_COEFFICIENTS:
            count = battery.battery_size
            meta = {
                'project': PROJECTS[0],
                'replicate': replicate,
                'seed': seed,
                'n_samples': config['trials'],
                'n': count,
                'theory_mean': 0.0,
                'theory_variance': 1.0,
                'theory_sd': battery.sd,
                'theory_mse': battery.mse,
            }
            raw_row: object = delayed(finish_moment)(meta, blocks, count)
            if not isinstance(raw_row, Delayed):
                raise TypeError('Dask summary must be a Delayed node')
            rows.append(raw_row)
    return rows


# Typed predicates for graph_towers_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyGraphTowersBlocks(NamedTuple):
    """Immutable named validators for graph towers blocks."""

    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_02: _PolicyValidator9 = lambda config, reference: isinstance(
        reference, Delayed,
    )
    pre_03: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['trials'])
        and 2 <= config['trials'] <= 100000000
    )
    pre_04: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['chunk']) and 1 <= config['chunk'] <= 2000000
    )
    pre_06: _PolicyValidator11 = lambda config, reference: (
        (config['trials'] + config['chunk'] - 1) // config['chunk'] <= 1024
    )
    ensure_07: _PolicyValidator12 = lambda config, reference, result: (
        isinstance(result, list)
        and len(cast(Sequence[object], result)) == 5 * len(config['seeds'])
    )
    pre_13: _PolicyValidator11 = lambda config, reference: valid_seed_values(
        config['seeds'],
        offset=1000,
    )


_DEAL_POLICY_12: Final[DealPolicyGraphTowersBlocks] = (
    DealPolicyGraphTowersBlocks()
)


@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowersBlocksCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_08: Callable[[GraphConfig, Delayed, Sequence[object]], bool | str]
    ensure_10: _PolicyValidator13
    ensure_14: _PolicyValidator13


_DEAL_POLICY_12_COLLECTION: Final[
    DealPolicyGraphTowersBlocksCollectionChecks
] = DealPolicyGraphTowersBlocksCollectionChecks(
    ensure_08=(
        lambda config, reference, result: all(
            (isinstance(row, Delayed) for row in result),
        )
    ),
    ensure_10=(
        lambda config, reference, result: all(row.key for row in result)
    ),
    ensure_14=(
        lambda config, reference, result: all(
            (isinstance(row.key, str) for row in result),
        )
    ),
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: Before call: reference is an instance of Delayed.
@deal.pre(_DEAL_POLICY_12.pre_02)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_12.pre_03)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_12.pre_04)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_06.pre_04)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_12.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals 5 * len(config['seeds'])).
@deal.ensure(_DEAL_POLICY_12.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_13)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, KeyError, NotImplementedError.
@deal.raises(
    ValueError, TypeError, OverflowError, KeyError, NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# The worker receives seed + 1000, not the unshifted base seed.
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_12.pre_13)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_14)
# Contract: Input/output relation: len(result) % 5 equals 0.
@deal.ensure(_DEAL_POLICY_06.ensure_14)
def graph_towers_blocks(
    config: GraphConfig, reference: Delayed,
) -> list[Delayed]:
    """Share one lazy cutoff and one Gaussian pair across five rules."""
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    for replicate, seed in enumerate(config['seeds'], 1):
        raw_blocks: list[object] = [
            delayed(towers_block)(seed + 1000, index, size, reference)
            for index, size in enumerate(sizes)
        ]
        if not all(isinstance(item, Delayed) for item in raw_blocks):
            raise TypeError('Dask block graph must contain Delayed nodes')
        blocks = cast(list[Delayed], raw_blocks)
        meta = {
            'project': PROJECTS[1],
            'replicate': replicate,
            'seed': seed + 1000,
            'n_samples': config['trials'],
        }
        for index in range(1, 6):
            raw_row: object = delayed(finish_event)(
                meta, blocks, index, reference,
            )
            if not isinstance(raw_row, Delayed):
                raise TypeError('Dask summary must be a Delayed node')
            rows.append(raw_row)
    return rows


# Typed predicates for graph_sequential_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphSequentialBlocks:
    """Immutable named validators for graph sequential blocks."""

    pre_05: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]


_DEAL_POLICY_13: Final[DealPolicyGraphSequentialBlocks] = (
    DealPolicyGraphSequentialBlocks(
        pre_05=(
            lambda config: valid_seed_values(config['seeds'], offset=2300)
        ),
        ensure_07=(
            lambda config, result: isinstance(result, list)
            and len(cast(Sequence[object], result))
            == 24 * len(config['seeds'])
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_11.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# The largest history offset is 2000 + 100 * 3.
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_13.pre_05)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_11.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals 24 * len(config['seeds'])).
@deal.ensure(_DEAL_POLICY_13.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_11.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_11.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError, KeyError, NotImplementedError.
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# Contract: Input/output relation: the number of items in result is at least
#   24.
@deal.ensure(_DEAL_POLICY_09.ensure_15)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_11.ensure_14)
# Contract: Input/output relation: len(result) % 24 equals 0.
@deal.ensure(_DEAL_POLICY_09.ensure_13)
def graph_sequential_blocks(config: GraphConfig) -> list[Delayed]:
    """Generate finite score vectors within each worker, never across workers.

    All four k configurations and both population/conditional modes reuse
    each block's latent and Gaussian residual draws. The last configuration
    samples the separately derived limiting law, not an empty test battery.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    for replicate, seed in enumerate(config['seeds'], 1):
        for initial in SEQUENTIAL_MODEL_COEFFICIENTS:
            block_seed = seed + 2000 + 100 * initial.r
            raw_blocks: list[object] = [
                delayed(sequential_block)(block_seed, index, size, initial.r)
                for index, size in enumerate(sizes)
            ]
            if not all(isinstance(item, Delayed) for item in raw_blocks):
                raise TypeError('Dask block graph must contain Delayed nodes')
            blocks = cast(list[Delayed], raw_blocks)
            for case in initial.cases:
                for mode, mean, variance in (
                    ('population', 0.0, case.population_variance),
                    ('conditional', case.mean, case.conditional_variance),
                ):
                    meta = {
                        'project': PROJECTS[2],
                        'replicate': replicate,
                        'seed': block_seed,
                        'n_samples': config['trials'],
                        'r': initial.r,
                        'k': case.k,
                        'mode': mode + ('_limit' if case.k == 0 else ''),
                        'theory_mean': mean,
                        'theory_variance': variance,
                    }
                    raw_row: object = delayed(finish_moment)(
                        meta, blocks, (case.k, mode),
                    )
                    if not isinstance(raw_row, Delayed):
                        raise TypeError('Dask summary must be a Delayed node')
                    rows.append(raw_row)
    return rows

"""Validate the high-throughput Dask block engine without a production run.

These tests distinguish lazy graph creation from executing seeded samples,
check stable centered moment aggregation, and compare synthetic outcomes
against independently derived Gaussian laws. The tracked publication
artifacts must remain unmodified by these checks.

Researcher/requester: Anders Hellström.
AI disclosure: OpenAI assisted the performance refactor and test construction.
"""

import hashlib
import math
from collections.abc import Callable, Sized
from dataclasses import dataclass
from enum import IntEnum
from typing import Final, NamedTuple, cast
from unittest import TestCase
from unittest.mock import patch

import deal
import numpy as np
import pytest
from conftest import (
    HOEFLIN_SYNTHETIC_MODEL,
    SCALAR_APPROX,
    protected_history_intact,
    reference_inputs_intact,
)
from dask.delayed import Delayed
from dask_reference_fixture import towers_reference_task

from library.python import moments
from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
    parse_random_seeds,
    valid_seed_values,
)
from reporting import block_finalization, block_simulations, simulate
from reporting.block_simulations import delayed

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyBlockMergeStreamChecks',
    'DealPolicyTestCenteredBlockMomentMergeAndSeededSubstreams',
    '_CHECK',
    '_DEAL_POLICY_01',
    'test_centered_block_moment_merge_and_seeded_substreams',
    'test_finalized_rare_count_contract_detects_corruption',
    'test_large_default_graph_has_fewer_tasks_than_recorded_small_graph',
    'test_model_coefficients_match_independent_scalar_derivations',
    'test_seed_catalog_order_hash_and_parser',
    'test_seed_numeric_boundary_rejects_non_native_integers',
    'test_seeded_worker_substreams_and_case_finalization',
]

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyTestCenteredBlockMomentMergeAndSeededSubstreams(NamedTuple):
    """Immutable named validators for the following callable boundary."""

    post_returns_none: Callable[[object], bool] = lambda result: result is None
    post_protected_history: Callable[[object], bool] = lambda result: (
        protected_history_intact()
    )
    post_reference_inputs: Callable[[object], bool] = lambda result: (
        reference_inputs_intact()
    )
    closed_eight_block_counts: Callable[[], bool] = lambda: (
        len(block_simulations.COUNTS) == 8
    )
    closed_three_projects: Callable[[], bool] = lambda: (
        len(simulate.PROJECTS) == 3
    )
    closed_trials_minimum: Callable[[], bool] = lambda: (
        simulate.DEFAULT_TRIALS >= 5_000_000
    )
    closed_unique_battery_counts: Callable[[], bool] = lambda: (
        len(block_simulations.COUNTS) == len(set(block_simulations.COUNTS))
    )
    closed_ordered_battery_counts: Callable[[], bool] = lambda: (
        tuple(block_simulations.COUNTS)
        == tuple(sorted(block_simulations.COUNTS))
    )
    closed_enough_base_seeds: Callable[[], bool] = lambda: (
        len(simulate.SEEDS) >= simulate.DEFAULT_REPLICATES
    )
    closed_distinct_base_seeds: Callable[[], bool] = lambda: (
        len(set(simulate.SEEDS)) == len(simulate.SEEDS)
    )
    closed_valid_default_chunk: Callable[[], bool] = lambda: (
        0 < simulate.DEFAULT_CHUNK <= simulate.DEFAULT_TRIALS
    )
    closed_eight_default_replicates: Callable[[], bool] = lambda: (
        simulate.DEFAULT_REPLICATES == 8
    )
    closed_minimum_default_chunk: Callable[[], bool] = lambda: (
        simulate.DEFAULT_CHUNK >= 250_000
    )
    closed_five_million_default_trials: Callable[[], bool] = lambda: (
        simulate.DEFAULT_TRIALS == 5_000_000
    )
    closed_half_million_default_chunk: Callable[[], bool] = lambda: (
        simulate.DEFAULT_CHUNK == 500_000
    )
    closed_one_hundred_base_seeds: Callable[[], bool] = lambda: (
        len(simulate.SEEDS) == 100
    )
    closed_one_hundred_distinct_seeds: Callable[[], bool] = lambda: (
        len(set(simulate.SEEDS)) == 100
    )
    closed_minimum_replicates: Callable[[], bool] = lambda: (
        simulate.DEFAULT_REPLICATES >= 4
    )
    closed_nonempty_seed_catalog: Callable[[], bool] = lambda: (
        len(simulate.SEEDS) >= 1
    )
    closed_first_seed_is_int: Callable[[], bool] = lambda: exact_python_int(
        simulate.SEEDS[0],
    )
    closed_first_seed_in_range: Callable[[], bool] = lambda: (
        0 <= simulate.SEEDS[0] < 2**32
    )
    closed_project_order: Callable[[], bool] = lambda: (
        tuple(simulate.PROJECTS)
        == (
            'hoeflin-ferguson',
            'towers-multiple-test-admissions',
            'sequential-conditional-means',
        )
    )
    closed_positive_default_chunk: Callable[[], bool] = lambda: (
        simulate.DEFAULT_CHUNK > 0
    )


_DEAL_POLICY_01: Final[
    DealPolicyTestCenteredBlockMomentMergeAndSeededSubstreams
] = DealPolicyTestCenteredBlockMomentMergeAndSeededSubstreams()


@dataclass(frozen=True, slots=True)
class DealPolicyBlockMergeStreamChecks:
    """Typed collection and nested-scope predicate checks."""

    closed_positive_battery_counts: Callable[[], bool]


_DEAL_POLICY_01_COLLECTION: Final[
    DealPolicyBlockMergeStreamChecks
] = DealPolicyBlockMergeStreamChecks(
    closed_positive_battery_counts=(
        lambda: all(
            exact_python_int(n) and n > 0 for n in block_simulations.COUNTS
        )
    ),
)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, random,
#   import, syscall, global.
@deal.has('network', 'read', 'random', 'import', 'syscall', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
# Contract: Before call: simulate.DEFAULT_TRIALS is at least 5000000.
@deal.pre(_DEAL_POLICY_01.closed_trials_minimum)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   the number of items in the set of block_simulations.COUNTS.
@deal.pre(
    _DEAL_POLICY_01.closed_unique_battery_counts,
)
# Contract: Before call: for every n in block_simulations.COUNTS, (n has the
#   exact built-in integer type; and n is greater than 0).
@deal.pre(
    _DEAL_POLICY_01_COLLECTION.closed_positive_battery_counts,
)
# Contract: Before call: tuple(block_simulations.COUNTS) equals
#   tuple(sorted(block_simulations.COUNTS)).
@deal.pre(
    _DEAL_POLICY_01.closed_ordered_battery_counts,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least
#   simulate.DEFAULT_REPLICATES.
@deal.pre(_DEAL_POLICY_01.closed_enough_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals the number of items in simulate.SEEDS.
@deal.pre(_DEAL_POLICY_01.closed_distinct_base_seeds)
# Contract: Before call: simulate.DEFAULT_CHUNK lies in (0,
#   simulate.DEFAULT_TRIALS].
@deal.pre(_DEAL_POLICY_01.closed_valid_default_chunk)
def test_centered_block_moment_merge_and_seeded_substreams() -> None:
    """Check both moment-merging algorithms and exact raw-sample counts."""
    left = np.array([1_000_001.0, 1_000_003.0])
    right = np.array([1_000_011.0, 1_000_013.0, 1_000_015.0])
    # Legacy worker imports must resolve to the canonical contracted functions.
    _CHECK.assertIs(block_simulations.partial_moment, moments.partial_moment)
    _CHECK.assertIs(block_simulations.merge_moments, moments.merge_moments)
    # Production and the independent test use the original public factory,
    # not a replacement scheduler or task-building wrapper.
    _CHECK.assertIs(simulate.delayed, delayed)
    partials = [
        block_simulations.partial_moment(values) for values in (left, right)
    ]
    merged = block_simulations.merge_moments(partials)
    combined = np.concatenate((left, right))
    _CHECK.assertEqual(merged['n'], len(combined))
    _CHECK.assertEqual(
        merged['mean'],
        SCALAR_APPROX(float(combined.mean()), abs=1e-10),
    )
    _CHECK.assertEqual(
        merged['m2'] / (merged['n'] - 1),
        SCALAR_APPROX(float(combined.var(ddof=1)), abs=1e-10),
    )
    # Check the second strategy against the independent raw-sample oracle,
    # including unequal block sizes, nonzero MSE and nested event counts.
    parts = [
        moments.partial_moment(
            values, mse=np.square(values - 1_000_000), rare_threshold=4.75,
        )
        for values in (left, right)
    ]
    for method in ('chan', 'two_pass'):
        summary = moments.merge_moments(parts, method=method)
        _CHECK.assertEqual(summary['n'], len(combined))
        _CHECK.assertEqual(
            summary['mean'],
            SCALAR_APPROX(float(combined.mean()), rel=0, abs=1e-09),
        )
        _CHECK.assertEqual(
            summary['m2'] / (summary['n'] - 1),
            SCALAR_APPROX(float(combined.var(ddof=1)), rel=1e-09, abs=1e-09),
        )
        raw_mse: object = cast(object, np.sum(np.square(combined - 1_000_000)))
        if not isinstance(raw_mse, (float, np.float64)):
            raise AssertionError
        _CHECK.assertEqual(summary['mse_sum'], float(raw_mse))
        _CHECK.assertEqual(summary['counts'], (5, 5, 5))
    _CHECK.assertEqual(
        moments.merge_moments(parts),
        moments.merge_moments(parts, method='chan'),
    )
    with pytest.raises(deal.PreContractError):
        moments.merge_moments(parts, method='unknown')


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, random,
#   import, syscall, global.
@deal.has('network', 'read', 'random', 'import', 'syscall', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
# Contract: Before call: simulate.DEFAULT_TRIALS is at least 5000000.
@deal.pre(_DEAL_POLICY_01.closed_trials_minimum)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   the number of items in the set of block_simulations.COUNTS.
@deal.pre(
    _DEAL_POLICY_01.closed_unique_battery_counts,
)
# Contract: Before call: for every n in block_simulations.COUNTS, (n has the
#   exact built-in integer type; and n is greater than 0).
@deal.pre(
    _DEAL_POLICY_01_COLLECTION.closed_positive_battery_counts,
)
# Contract: Before call: tuple(block_simulations.COUNTS) equals
#   tuple(sorted(block_simulations.COUNTS)).
@deal.pre(
    _DEAL_POLICY_01.closed_ordered_battery_counts,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least
#   simulate.DEFAULT_REPLICATES.
@deal.pre(_DEAL_POLICY_01.closed_enough_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals the number of items in simulate.SEEDS.
@deal.pre(_DEAL_POLICY_01.closed_distinct_base_seeds)
# Contract: Before call: simulate.DEFAULT_CHUNK lies in (0,
#   simulate.DEFAULT_TRIALS].
@deal.pre(_DEAL_POLICY_01.closed_valid_default_chunk)
def test_seeded_worker_substreams_and_case_finalization() -> None:
    """Check repeatable streams, corrupted summaries, and case selection."""
    threshold = 4.753424308822899
    first = block_simulations.hoeflin_block(20261114, 0, 1000, threshold)
    second = block_simulations.hoeflin_block(20261114, 0, 1000, threshold)
    third = block_simulations.hoeflin_block(20261114, 1, 1000, threshold)
    _CHECK.assertEqual(first, second)
    _CHECK.assertNotEqual(first, third)
    _CHECK.assertTrue(all(entry['n'] == 1000 for entry in first.values()))

    # Inject malformed summaries at the worker boundary rather than
    # relying on the inner partial_moment contracts to reject them.
    # Each mutation preserves the other fields of a legitimate summary.
    for corrupted in (
        dict(first[1], m2=float('inf')),
        dict(first[1], counts=(0, 0, -1)),
        dict(first[1], counts=(0.0, 0, 0)),
    ):
        with patch.object(
            block_simulations, 'partial_moment', return_value=corrupted,
        ), pytest.raises(deal.PostContractError):
            block_simulations.hoeflin_block(20261114, 0, 1000, threshold)
    # A Boolean n compares equal to one, and Boolean/float tail cells
    # compare equal to integer zero. Exact storage types must still hold.
    one = block_simulations.sequential_block(20261114, 0, 1, 1)[
        1, 'population',
    ]
    for malformed in (dict(one, n=True), dict(one, counts=(False, 0.0, 0))):
        with patch.object(
            block_simulations, 'partial_moment', return_value=malformed,
        ), pytest.raises(deal.PostContractError):
            block_simulations.sequential_block(20261114, 0, 1, 1)
    # Finalization must agree with the declared sample size, including
    # between-block variation. A corrupted metadata count is not a
    # permissible denominator even when the underlying blocks are valid.
    meta = {
        'project': 'hoeflin-ferguson',
        'n_samples': 2000,
        'replicate': 1,
        'seed': 20261114,
        **HOEFLIN_SYNTHETIC_MODEL,
    }
    finalized = block_simulations.finish_moment(meta, [first, third], 2)
    _CHECK.assertEqual(finalized['n_samples'], 2000)
    _CHECK.assertEqual(
        finalized['count_rare'],
        first[2]['counts'][2] + third[2]['counts'][2],
    )
    with pytest.raises((ValueError, deal.PreContractError)):
        block_simulations.finish_moment(
            dict(meta, n_samples=2001), [first, third], 2,
        )

    # Exercise the other concrete key schema with exactly the same
    # summaries and one unrelated row per block. The generic finalizer
    # must not include adjacent keys or silently accept a missing key.
    selected = (2, 'population')
    other = (3, 'population')
    pair_first = {selected: first[2], other: first[3]}
    pair_third = {selected: third[2], other: third[3]}
    _CHECK.assertEqual(
        block_simulations.finish_moment(
            meta, [pair_first, pair_third], selected,
        ),
        finalized,
    )
    with pytest.raises(deal.PreContractError):
        block_simulations.finish_moment(
            meta, [pair_first, {other: third[3]}], selected,
        )
    with pytest.raises((ValueError, deal.PreContractError)):
        block_simulations.finish_moment(
            dict(meta, n_samples=2001), [pair_first, pair_third], selected,
        )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, random,
#   import, syscall, global.
@deal.has('network', 'read', 'random', 'import', 'syscall', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
# Contract: Before call: simulate.DEFAULT_TRIALS is at least 5000000.
@deal.pre(_DEAL_POLICY_01.closed_trials_minimum)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   the number of items in the set of block_simulations.COUNTS.
@deal.pre(
    _DEAL_POLICY_01.closed_unique_battery_counts,
)
# Contract: Before call: for every n in block_simulations.COUNTS, (n has the
#   exact built-in integer type; and n is greater than 0).
@deal.pre(
    _DEAL_POLICY_01_COLLECTION.closed_positive_battery_counts,
)
# Contract: Before call: tuple(block_simulations.COUNTS) equals
#   tuple(sorted(block_simulations.COUNTS)).
@deal.pre(
    _DEAL_POLICY_01.closed_ordered_battery_counts,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least
#   simulate.DEFAULT_REPLICATES.
@deal.pre(_DEAL_POLICY_01.closed_enough_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals the number of items in simulate.SEEDS.
@deal.pre(_DEAL_POLICY_01.closed_distinct_base_seeds)
# Contract: Before call: simulate.DEFAULT_CHUNK lies in (0,
#   simulate.DEFAULT_TRIALS].
@deal.pre(_DEAL_POLICY_01.closed_valid_default_chunk)
def test_finalized_rare_count_contract_detects_corruption() -> None:
    """Reject a rare count that differs from the exact worker count sum."""
    left = np.array([1_000_001.0, 1_000_003.0])
    right = np.array([1_000_011.0, 1_000_013.0, 1_000_015.0])
    parts = [
        moments.partial_moment(
            values, mse=np.square(values - 1_000_000), rare_threshold=4.75,
        )
        for values in (left, right)
    ]
    meta = {
        'project': 'hoeflin-ferguson',
        'n_samples': 2000,
        'replicate': 1,
        'seed': 20261114,
        **HOEFLIN_SYNTHETIC_MODEL,
    }
    selected = (2, 'population')
    # A separately corrupted returned rare count must fail its ensure even
    # when the total size, case selection and other counts remain correct.
    exact_meta = dict(meta, n_samples=5)
    exact_parts = [{selected: part} for part in parts]
    exact_finalized = block_simulations.finish_moment(
        exact_meta, exact_parts, selected,
    )
    _CHECK.assertEqual(exact_finalized['count_rare'], 5)
    corrupt_finalized = dict(exact_finalized, count_rare=4)
    with patch.object(
        block_finalization, 'moment_result', return_value=corrupt_finalized,
    ), pytest.raises(deal.PostContractError):
        block_simulations.finish_moment(exact_meta, exact_parts, selected)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_default_replicates)
# Contract: Before call: simulate.DEFAULT_CHUNK is at least 250000.
@deal.pre(_DEAL_POLICY_01.closed_minimum_default_chunk)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   syscall, random, global.
@deal.has('network', 'read', 'import', 'syscall', 'random', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   NotImplementedError, ImportError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    NotImplementedError,
    ImportError,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(_DEAL_POLICY_01.closed_five_million_default_trials)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(_DEAL_POLICY_01.closed_half_million_default_chunk)
# Contract: Before call: the number of items in simulate.SEEDS equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_distinct_seeds)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
def test_large_default_graph_has_fewer_tasks_than_recorded_small_graph() -> (
    None
):
    """Check the enlarged lazy graph budget and boundary seed handling."""
    config: simulate.PlanConfig = {
        'trials': simulate.DEFAULT_TRIALS,
        'chunk': simulate.DEFAULT_CHUNK,
        'seeds': list(simulate.SEEDS[: simulate.DEFAULT_REPLICATES]),
        'workers': 4,
        'engine': 'blocks',
        'scheduler': 'processes',
    }
    ref = towers_reference_task('towers-multiple-test-admissions')
    graphs = [
        simulate.graph_hoeflin_blocks(config),
        simulate.graph_towers_blocks(config, ref),
        simulate.graph_sequential_blocks(config),
    ]
    # The terminal counts the same completed rows, not the number of graph
    # layers. Keep their dependencies in one list and verify the graph's
    # size without accepting arbitrary untyped attributes.
    raw_terminal: object = delayed(len)(
        [row for group in graphs for row in group],
    )
    if not isinstance(raw_terminal, Delayed):
        raise AssertionError
    graph: object = cast(object, raw_terminal.dask)
    _CHECK.assertIsInstance(graph, Sized)
    tasks = len(cast(Sized, graph))
    _CHECK.assertEqual(len(graphs[0]), 8 * 8)
    _CHECK.assertEqual(len(graphs[1]), 5 * 8)
    _CHECK.assertEqual(len(graphs[2]), 24 * 8)
    _CHECK.assertTrue(tasks < 5000, tasks)
    _CHECK.assertLess(tasks, 31254)  # Former recorded 4x1M/50k Dask Array run.

    # These are lazy graph operations: no samples or production assets change.
    boundary: simulate.GraphConfig = {
        'trials': 2,
        'chunk': 2,
        'seeds': [2**32 - 1001],
    }
    _CHECK.assertEqual(len(simulate.graph_towers_blocks(boundary, ref)), 5)
    with pytest.raises(deal.PreContractError):
        simulate.graph_towers_blocks(
            {'trials': 2, 'chunk': 2, 'seeds': [2**32 - 1000]}, ref,
        )
    boundary = {'trials': 2, 'chunk': 2, 'seeds': [2**32 - 2301]}
    _CHECK.assertEqual(len(simulate.graph_sequential_blocks(boundary)), 24)
    with pytest.raises(deal.PreContractError):
        simulate.graph_sequential_blocks(
            {'trials': 2, 'chunk': 2, 'seeds': [2**32 - 2300]},
        )

    _CHECK.assertEqual(config['trials'] * len(config['seeds']), 40000000)
    plan = simulate.execution_plan(config, tasks)
    # Retain the complete configuration and measured lazy graph size.
    _CHECK.assertIs(plan['config'], config)
    _CHECK.assertEqual(plan['graph_tasks'], tasks)
    _CHECK.assertEqual(plan['samples_per_case'], 40000000)
    _CHECK.assertEqual(plan['expected_rare_events_per_case'], 40.0)
    _CHECK.assertEqual(plan['blocks_per_replicate'], 10)
    _CHECK.assertEqual(
        plan['estimated_gaussian_input_bytes_per_sequential_block'],
        96000000,
    )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_default_replicates)
# Contract: Before call: simulate.DEFAULT_CHUNK is at least 250000.
@deal.pre(_DEAL_POLICY_01.closed_minimum_default_chunk)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   syscall, random, global.
@deal.has('network', 'read', 'import', 'syscall', 'random', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   NotImplementedError, ImportError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    NotImplementedError,
    ImportError,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(_DEAL_POLICY_01.closed_five_million_default_trials)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(_DEAL_POLICY_01.closed_half_million_default_chunk)
# Contract: Before call: the number of items in simulate.SEEDS equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_distinct_seeds)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
def test_model_coefficients_match_independent_scalar_derivations() -> (
    None
):
    """Check ordered model coefficients against independent scalar formulas."""
    # Independently reconstruct the scalar coefficients for every ordered
    # report case. Exact equality protects both graph engines' metadata
    # against rounding or accidental changes to the shared model tables.
    batteries = simulate.HOEFLIN_MODEL_COEFFICIENTS
    _CHECK.assertEqual(
        tuple(battery.battery_size for battery in batteries),
        block_simulations.COUNTS,
    )
    for battery in batteries:
        residual_variance = 0.4 / battery.battery_size
        variance = 0.6 + residual_variance
        _CHECK.assertEqual(battery.variance, variance)
        _CHECK.assertEqual(
            battery.residual_weight,
            math.sqrt(residual_variance),
        )
        _CHECK.assertEqual(battery.sd, math.sqrt(variance))
        _CHECK.assertEqual(battery.mse, 1 - 0.6 / variance)
    initials = simulate.SEQUENTIAL_MODEL_COEFFICIENTS
    _CHECK.assertEqual(tuple(initial.r for initial in initials), (1, 2, 3))
    _CHECK.assertEqual(simulate.STANDARDIZED_INITIAL_SCORE, 10.0 / 3.0)
    for initial in initials:
        r = initial.r
        dr = 1 + (r - 1) * 0.6
        _CHECK.assertEqual(
            initial.posterior_mean,
            r * math.sqrt(0.6) * (10.0 / 3.0) / dr,
        )
        _CHECK.assertEqual(initial.posterior_sd, math.sqrt(0.4 / dr))
        _CHECK.assertEqual(
            tuple(case.k for case in initial.cases),
            (1, 2, 10, 0),
        )
        for case in initial.cases:
            k = case.k
            if k:
                total = r + k
                dn = 1 + (total - 1) * 0.6
                _CHECK.assertEqual(
                    case.mean,
                    r * dn * (10.0 / 3.0) / (total * dr),
                )
                _CHECK.assertEqual(case.population_variance, dn / total)
                _CHECK.assertEqual(
                    case.conditional_variance,
                    k * 0.4 * dn / (total * total * dr),
                )
            else:
                _CHECK.assertEqual(case.mean, r * 0.6 * (10.0 / 3.0) / dr)
                _CHECK.assertEqual(case.population_variance, 0.6)
                _CHECK.assertEqual(case.conditional_variance, 0.24 / dr)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_default_replicates)
# Contract: Before call: simulate.DEFAULT_CHUNK is at least 250000.
@deal.pre(_DEAL_POLICY_01.closed_minimum_default_chunk)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   syscall, random, global.
@deal.has('network', 'read', 'import', 'syscall', 'random', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   NotImplementedError, ImportError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    NotImplementedError,
    ImportError,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(_DEAL_POLICY_01.closed_five_million_default_trials)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(_DEAL_POLICY_01.closed_half_million_default_chunk)
# Contract: Before call: the number of items in simulate.SEEDS equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_distinct_seeds)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
def test_seed_catalog_order_hash_and_parser() -> (
    None
):
    """Check catalog order, root offsets and malformed input rejection."""
    # Verify the ordered catalog and its hash independently from the
    # graph. Preserve the original eight-replicate default workload.
    raw_catalog = RANDOM_SEED_PATH.read_bytes()
    catalog = parse_random_seeds(raw_catalog)
    expected_roots = tuple(
        int(token)
        for token in ' '.join(
            raw_catalog.decode('ascii').splitlines()[1:],
        ).split()
    )
    _CHECK.assertTrue(catalog.seeds == expected_roots == simulate.SEEDS)
    _CHECK.assertEqual(catalog.sha256, hashlib.sha256(raw_catalog).hexdigest())
    _CHECK.assertEqual(
        catalog.seeds[:8],
        (
            279356035,
            238969418,
            591556508,
            956554283,
            276455876,
            941625465,
            287950918,
            669225339,
        ),
    )
    _CHECK.assertTrue(valid_seed_values(catalog.seeds, offset=2300))
    # All legacy model-specific generator offsets are distinct for this
    # supplied catalog, including between different roots.
    derived = [
        seed + offset
        for seed in catalog.seeds
        for offset in (0, 1000, 2100, 2200, 2300)
    ]
    _CHECK.assertTrue(len(set(derived)) == len(derived) == 500)
    first = str(catalog.seeds[0]).encode('ascii')
    second = str(catalog.seeds[1]).encode('ascii')
    for malformed in (
        b'',
        b'\xff',
        raw_catalog.replace(b'random.org', b'unknown', 1),
        raw_catalog.replace(first, second, 1),
        raw_catalog.replace(first, b'-1', 1),
        raw_catalog.replace(first, str((1 << 32) - 2300).encode('ascii'), 1),
        raw_catalog.replace(first, b'nan', 1),
        raw_catalog + b' 1',
        raw_catalog.replace(first, b'', 1),
    ):
        with pytest.raises(ValueError):
            parse_random_seeds(malformed)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_default_replicates)
# Contract: Before call: simulate.DEFAULT_CHUNK is at least 250000.
@deal.pre(_DEAL_POLICY_01.closed_minimum_default_chunk)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   syscall, random, global.
@deal.has('network', 'read', 'import', 'syscall', 'random', 'global')
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   NotImplementedError, ImportError.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    NotImplementedError,
    ImportError,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(_DEAL_POLICY_01.closed_five_million_default_trials)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(_DEAL_POLICY_01.closed_half_million_default_chunk)
# Contract: Before call: the number of items in simulate.SEEDS equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_base_seeds)
# Contract: Before call: the number of items in the set of simulate.SEEDS
#   equals 100.
@deal.pre(_DEAL_POLICY_01.closed_one_hundred_distinct_seeds)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
def test_seed_numeric_boundary_rejects_non_native_integers() -> (
    None
):
    """Reject non-native integers and verify exact offset endpoints."""
    # Independently exercise the exact built-in boundary, including integer
    # subclasses and NumPy scalars that mere isinstance checks could accept.
    class SeedExample(IntEnum):
        """An integer subclass that must not become a persisted root."""

        ROOT = 1

    for value in (-2**100, -1, 0, 1, 2**100):
        _CHECK.assertTrue(exact_python_int(value))
    # The test covers deliberately heterogeneous, including empty, values.
    invalid_values: tuple[object, ...] = (
        True, False, 1.0, np.int64(1), np.uint64(1), SeedExample.ROOT,
        '1', b'1', None, list[object](), dict[object, object](), 1j,
    )
    for invalid_value in invalid_values:
        _CHECK.assertFalse(exact_python_int(invalid_value))
    # Test seed validity independently of the graph and worker implementation.
    # Exact upper endpoints are legal; shifting by one more must fail early.
    _CHECK.assertTrue(valid_seed_values([], offset=2300))
    _CHECK.assertTrue(valid_seed_values([0, 2 ** 32 - 1]))
    _CHECK.assertFalse(valid_seed_values([True]))
    _CHECK.assertFalse(valid_seed_values([1.0]))
    _CHECK.assertFalse(valid_seed_values([np.int64(1)]))
    _CHECK.assertFalse(valid_seed_values(['1']))
    _CHECK.assertFalse(valid_seed_values([-1]))
    _CHECK.assertTrue(valid_seed_values([2 ** 32 - 1001], offset=1000))
    _CHECK.assertFalse(valid_seed_values([2 ** 32 - 1000], offset=1000))
    _CHECK.assertTrue(valid_seed_values([2 ** 32 - 2301], offset=2300))
    _CHECK.assertFalse(valid_seed_values([2 ** 32 - 2300], offset=2300))

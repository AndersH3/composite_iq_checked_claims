"""Validate the high-throughput Dask block engine without a production run.

These tests distinguish lazy graph creation from executing seeded samples,
check stable centered moment aggregation, and compare synthetic outcomes
against independently derived Gaussian laws. The tracked publication
artifacts must remain unmodified by these checks.

Researcher/requester: Anders Hellström.
AI disclosure: OpenAI assisted the performance refactor and test construction.
"""

import csv
import hashlib
import json
import math
import runpy
from collections.abc import Callable, Mapping, Sized
from dataclasses import dataclass
from enum import IntEnum
from functools import partial
from json import JSONDecodeError
from typing import Final, NamedTuple, TypedDict, cast
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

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
from dask.distributed import Future
from distributed import LocalCluster

from library.python import moments
from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
    parse_random_seeds,
    valid_seed_values,
)
from reporting import block_finalization, block_simulations, simulate
from reporting.block_simulations import compute, delayed
from reporting.provenance import (
    CalledProcessError,
    SubprocessError,
    TimeoutExpired,
)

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
    raw_reference: object = delayed(simulate.reference_data)(
        'towers-multiple-test-admissions',
    )
    if not isinstance(raw_reference, Delayed):
        raise AssertionError
    ref = raw_reference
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


# These test helpers use the already resolved rows, never another simulation
# or the production numeric projection. Assertions below remain independent.
type _BlockRows = tuple[dict[str, object], ...]
type _BlockRowsCheck = Callable[[_BlockRows], bool]


class DealPolicyBlockRowOracle(NamedTuple):
    """Preserve row and sample domains for the independent block oracles."""

    rows: Callable[[object], bool]
    cardinality: _BlockRowsCheck
    mappings: _BlockRowsCheck
    named_fields: _BlockRowsCheck
    sample_counts: _BlockRowsCheck
    metadata: _BlockRowsCheck
    input_history: _BlockRowsCheck
    input_reference: _BlockRowsCheck
    seed_catalog: _BlockRowsCheck
    project_count: _BlockRowsCheck
    returns_none: Callable[[object], bool]
    history: Callable[[object], bool]
    reference: Callable[[object], bool]


_DEAL_ARGS_ROW_ORACLE: Final[
    tuple[
        Callable[[object], bool],
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        _BlockRowsCheck,
        Callable[[object], bool],
        Callable[[object], bool],
        Callable[[object], bool],
    ]
] = (
    # rows
    lambda rows: isinstance(rows, tuple),
    # cardinality
    lambda rows: len(rows) == 37,
    # mappings
    lambda rows: all(
        isinstance(cast(object, row), dict) for row in rows
    ),
    # named_fields
    lambda rows: all(
        all(isinstance(cast(object, key), str) for key in row) for row in rows
    ),
    # sample_counts
    lambda rows: all(
        row['n_samples'] == 12000 for row in rows
    ),
    # metadata
    lambda rows: all(
        row['project'] in simulate.PROJECTS for row in rows
    ),
    # input_history
    lambda rows: protected_history_intact(),
    # input_reference
    lambda rows: reference_inputs_intact(),
    # seed_catalog
    lambda rows: bool(simulate.SEEDS),
    # project_count
    lambda rows: len(simulate.PROJECTS) == 3,
    # returns_none
    lambda result: result is None,
    # history
    lambda result: (
        protected_history_intact()
    ),
    # reference
    lambda result: (
        reference_inputs_intact()
    ),
)


_DEAL_POLICY_ROW_ORACLE: Final[DealPolicyBlockRowOracle] = (
    DealPolicyBlockRowOracle(*_DEAL_ARGS_ROW_ORACLE)
)


# Contract: The resolved result is a tuple rather than an unresolved task.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.rows)
# Contract: Each of the 37 preregistered cases has a result.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.cardinality)
# Contract: Every outcome is a dictionary of recorded values.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.mappings)
# Contract: Every recorded field has a string key.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.named_fields)
# Contract: Each case has exactly 12000 simulated samples.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.sample_counts)
# Contract: Each outcome uses one of the three maintained project labels.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.metadata)
# Contract: Protected historical data must be intact before comparisons.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.input_history)
# Contract: Reference values must be intact before independent comparisons.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.input_reference)
# Contract: The existing seed catalog remains nonempty.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.seed_catalog)
# Contract: The project inventory still contains all three studies.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.project_count)
# Contract: Assert outcomes without returning a replacement dataset.
@deal.post(_DEAL_POLICY_ROW_ORACLE.returns_none)
# Contract: Historical data must remain intact after comparisons.
@deal.post(_DEAL_POLICY_ROW_ORACLE.history)
# Contract: Reference inputs must remain intact after comparisons.
@deal.post(_DEAL_POLICY_ROW_ORACLE.reference)
# Contract: Preserve failures from the original independent checks.
@deal.raises(
    AssertionError, ValueError, TypeError, KeyError, ZeroDivisionError,
)
# Contract: Independent value checks must not write publication data.
@deal.has('read', 'import', 'network')
def _check_block_row_invariants(rows: _BlockRows) -> None:
    """Check sample partitions and moment intervals independently per case."""
    for row in rows:
        if 'variance' in row:
            variance, theory, error = (
                row['variance'],
                row['theory_variance'],
                row['mean_error_se'],
            )
            if not (
                isinstance(variance, float)
                and isinstance(theory, float)
                and theory > 0
            ):
                raise AssertionError
            _CHECK.assertIsInstance(error, float)
            error = cast(float, error)
            _CHECK.assertTrue(0.8 <= variance / theory <= 1.2)
            _CHECK.assertLess(error, 6)
        else:
            cells: list[int] = []
            for key in ('neither', 'a_only', 'b_only', 'both'):
                cell = row[key]
                _CHECK.assertIs(type(cell), int)
                cells.append(cast(int, cell))
            _CHECK.assertEqual(sum(cells), 12000)
            low, joint, high = (
                row['joint_low'],
                row['joint'],
                row['joint_high'],
            )
            # The stdlib assertions enforce the original type predicates
            # before the static narrowing, including under Python -O.
            _CHECK.assertIsInstance(low, float)
            _CHECK.assertIsInstance(joint, float)
            _CHECK.assertIsInstance(high, float)
            _CHECK.assertTrue(
                cast(float, low) <= cast(float, joint) <= cast(float, high),
            )


# Contract: The resolved result is a tuple rather than an unresolved task.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.rows)
# Contract: Each of the 37 preregistered cases has a result.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.cardinality)
# Contract: Every outcome is a dictionary of recorded values.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.mappings)
# Contract: Every recorded field has a string key.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.named_fields)
# Contract: Each case has exactly 12000 simulated samples.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.sample_counts)
# Contract: Each outcome uses one of the three maintained project labels.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.metadata)
# Contract: Protected historical data must be intact before comparisons.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.input_history)
# Contract: Reference values must be intact before independent comparisons.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.input_reference)
# Contract: The existing seed catalog remains nonempty.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.seed_catalog)
# Contract: The project inventory still contains all three studies.
@deal.pre(_DEAL_POLICY_ROW_ORACLE.project_count)
# Contract: Assert outcomes without returning a replacement dataset.
@deal.post(_DEAL_POLICY_ROW_ORACLE.returns_none)
# Contract: Historical data must remain intact after comparisons.
@deal.post(_DEAL_POLICY_ROW_ORACLE.history)
# Contract: Reference inputs must remain intact after comparisons.
@deal.post(_DEAL_POLICY_ROW_ORACLE.reference)
# Contract: Preserve failures from the original independent checks.
@deal.raises(
    AssertionError, ValueError, TypeError, KeyError, ZeroDivisionError,
)
# Contract: Independent value checks must not write publication data.
@deal.has('read', 'import', 'network')
def _check_block_project_laws(rows: _BlockRows) -> None:
    """Check project case inventory and selected analytic Gaussian laws."""
    ho = [row for row in rows if row['project'] == 'hoeflin-ferguson']
    tw = [
        row
        for row in rows
        if row['project'] == 'towers-multiple-test-admissions'
    ]
    sq = [
        row for row in rows if row['project'] == 'sequential-conditional-means'
    ]
    _CHECK.assertTrue(len(ho) == 8 and len(tw) == 5 and (len(sq) == 24))
    for row in ho:
        c2, c3, rare_count = row['count2'], row['count3'], row['count_rare']
        _CHECK.assertIs(type(c2), int)
        _CHECK.assertIs(type(c3), int)
        _CHECK.assertIs(type(rare_count), int)
        _CHECK.assertTrue(
            cast(int, c2) >= cast(int, c3) >= cast(int, rare_count),
        )
    example = next(
        row
        for row in sq
        if (row['r'], row['k'], row['mode']) == (2, 10, 'conditional')
    )
    _CHECK.assertEqual(example['theory_mean_iq'], SCALAR_APPROX(1675 / 12))
    theory_sd = example['theory_sd_iq']
    _CHECK.assertIsInstance(theory_sd, float)
    theory_sd = cast(float, theory_sd)
    _CHECK.assertEqual(theory_sd ** 2, SCALAR_APPROX(475 / 16))


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES is at least 4.
@deal.pre(_DEAL_POLICY_01.closed_minimum_replicates)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random, global, syscall.
@deal.has('network', 'read', 'import', 'random', 'global', 'syscall')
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
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: the number of items in simulate.SEEDS is at least 1.
@deal.pre(_DEAL_POLICY_01.closed_nonempty_seed_catalog)
# Contract: Before call: simulate.SEEDS[0] has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_01.closed_first_seed_is_int)
# Contract: Before call: simulate.SEEDS[0] lies in [0, 2 ** 32).
@deal.pre(_DEAL_POLICY_01.closed_first_seed_in_range)
# Contract: Before call: tuple(simulate.PROJECTS) equals ('hoeflin-ferguson',
#   'towers-multiple-test-admissions', 'sequential-conditional-means').
@deal.pre(
    _DEAL_POLICY_01.closed_project_order,
)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
# Contract: Before call: simulate.DEFAULT_CHUNK is greater than 0.
@deal.pre(_DEAL_POLICY_01.closed_positive_default_chunk)
def test_seeded_block_simulations_match_analytic_reference_laws() -> None:
    """Compare seeded block results with independent analytic laws."""
    config: simulate.GraphConfig = {
        'trials': 12000,
        'chunk': 3000,
        'seeds': [simulate.SEEDS[0]],
    }
    raw_reference: object = delayed(simulate.reference_data)(
        'towers-multiple-test-admissions',
    )
    if not isinstance(raw_reference, Delayed):
        raise AssertionError
    ref = raw_reference
    groups = [
        simulate.graph_hoeflin_blocks(config),
        simulate.graph_towers_blocks(config, ref),
        simulate.graph_sequential_blocks(config),
    ]
    execute = cast(
        Callable[..., object], partial(compute, scheduler='single-threaded'),
    )
    raw_resolved = execute(*(row for group in groups for row in group))
    if not isinstance(raw_resolved, tuple):
        raise AssertionError
    resolved = cast(tuple[object, ...], raw_resolved)
    if len(resolved) != 37:
        raise AssertionError
    _CHECK.assertTrue(
        all(
            (
                isinstance(item, dict)
                and all(
                    (
                        isinstance(key, str)
                        for key in cast(Mapping[object, object], item)
                    ),
                )
                for item in resolved
            ),
        ),
    )
    # Checked container/key schema only; each arithmetic operand is
    # independently narrowed rather than reusing production projections.
    rows = cast(tuple[dict[str, object], ...], resolved)
    _CHECK.assertTrue(all(row['n_samples'] == 12000 for row in rows))
    _check_block_row_invariants(rows)
    _check_block_project_laws(rows)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: Before call: simulate.DEFAULT_REPLICATES is at least 4.
@deal.pre(_DEAL_POLICY_01.closed_minimum_replicates)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random, global, syscall.
@deal.has('network', 'read', 'import', 'random', 'global', 'syscall')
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
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: the number of items in simulate.SEEDS is at least 1.
@deal.pre(_DEAL_POLICY_01.closed_nonempty_seed_catalog)
# Contract: Before call: simulate.SEEDS[0] has the exact built-in integer type.
@deal.pre(_DEAL_POLICY_01.closed_first_seed_is_int)
# Contract: Before call: simulate.SEEDS[0] lies in [0, 2 ** 32).
@deal.pre(_DEAL_POLICY_01.closed_first_seed_in_range)
# Contract: Before call: tuple(simulate.PROJECTS) equals ('hoeflin-ferguson',
#   'towers-multiple-test-admissions', 'sequential-conditional-means').
@deal.pre(
    _DEAL_POLICY_01.closed_project_order,
)
# Contract: Before call: the number of items in block_simulations.COUNTS equals
#   8.
@deal.pre(_DEAL_POLICY_01.closed_eight_block_counts)
# Contract: Before call: simulate.DEFAULT_CHUNK is greater than 0.
@deal.pre(_DEAL_POLICY_01.closed_positive_default_chunk)
def test_worker_event_finalization_rejects_invalid_individual_blocks() -> None:
    """Reject corrupt worker cells even when aggregate partitions agree."""
    # A valid final partition is insufficient when an individual worker
    # emits a negative cell or an empty block. Exercise actual worker
    # finalization, with independent small exact-count oracles.
    reference = simulate.reference_data('towers-multiple-test-admissions')
    meta = {
        'project': 'towers-multiple-test-admissions',
        'n_samples': 10,
        'replicate': 1,
        'seed': 20261114,
    }
    good: list[dict[int, block_simulations.EventCounts]] = [
        {1: (4, 1, 0, 0)},
        {1: (3, 0, 1, 1)},
    ]
    finished = block_simulations.finish_event(meta, good, 1, reference)
    _CHECK.assertEqual(
        tuple(
            (
                finished[name]
                for name in ('neither', 'a_only', 'b_only', 'both')
            ),
        ),
        (7, 1, 1, 1),
    )
    _CHECK.assertEqual(finished['joint'], SCALAR_APPROX(0.1))
    _CHECK.assertEqual(finished['union'], SCALAR_APPROX(0.3))
    # Both corruptions retain the same aggregate cells and nominal size.
    negative: list[dict[int, block_simulations.EventCounts]] = [
        {1: (4, -1, 0, 0)},
        {1: (3, 2, 1, 1)},
    ]
    empty: list[dict[int, block_simulations.EventCounts]] = [
        {1: (0, 0, 0, 0)},
        {1: (7, 1, 1, 1)},
    ]
    for damaged in (negative, empty):
        with pytest.raises(ValueError, match='event block'):
            block_simulations.finish_event(meta, damaged, 1, reference)
    with pytest.raises((ValueError, deal.PreContractError)):
        block_simulations.finish_event(
            dict(meta, n_samples=11), good, 1, reference,
        )


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[pytest.CaptureFixture[str]], bool | str]


# Typed predicates for
# test_dry_run_reports_scaling_without_touching_published_results; input
# and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyTestDryRunReportsScalingWithoutTouchingPublis2(NamedTuple):
    """Immutable named validators for the following callable boundary."""

    pre_01: _PolicyValidator1 = lambda capsys: protected_history_intact()
    pre_02: _PolicyValidator1 = lambda capsys: reference_inputs_intact()
    pre_03: Callable[[object], bool | str] = lambda capsys: capsys is not None
    pre_09: _PolicyValidator1 = lambda capsys: (
        simulate.DEFAULT_TRIALS > 1000000
    )
    pre_10: _PolicyValidator1 = lambda capsys: simulate.DEFAULT_REPLICATES == 8
    pre_11: _PolicyValidator1 = lambda capsys: simulate.DEFAULT_CHUNK == 500000
    pre_12: _PolicyValidator1 = lambda capsys: (
        simulate.DEFAULT_TRIALS == 5000000
    )
    pre_13: _PolicyValidator1 = lambda capsys: len(simulate.SEEDS) >= 8
    pre_14: _PolicyValidator1 = lambda capsys: (
        len(set(simulate.SEEDS[:8])) == 8
    )
    pre_15: _PolicyValidator1 = lambda capsys: len(simulate.PROJECTS) == 3


_DEAL_POLICY_02: Final[
    DealPolicyTestDryRunReportsScalingWithoutTouchingPublis2
] = DealPolicyTestDryRunReportsScalingWithoutTouchingPublis2()


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(
    _DEAL_POLICY_02.pre_01,
)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(
    _DEAL_POLICY_02.pre_02,
)
# Contract: Before call: capsys is not identical to None.
@deal.pre(
    _DEAL_POLICY_02.pre_03,
)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, time, import, syscall, random, global.
@deal.has(
    'network',
    'read',
    'write',
    'stdout',
    'stderr',
    'time',
    'import',
    'syscall',
    'random',
    'global',
)
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   ImportError, RuntimeError, JSONDecodeError, NotImplementedError, csv.Error,
#   SubprocessError, CalledProcessError, TimeoutExpired, SystemExit.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    ImportError,
    RuntimeError,
    JSONDecodeError,
    NotImplementedError,
    csv.Error,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    SystemExit,
)
# Contract: Before call: simulate.DEFAULT_TRIALS is greater than 1000000.
@deal.pre(
    _DEAL_POLICY_02.pre_09,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_10,
)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(
    _DEAL_POLICY_02.pre_11,
)
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(
    _DEAL_POLICY_02.pre_12,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least 8.
@deal.pre(
    _DEAL_POLICY_02.pre_13,
)
# Contract: Before call: the number of items in the set of simulate.SEEDS[:8]
#   equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_14,
)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(
    _DEAL_POLICY_02.pre_15,
)
def test_dry_run_reports_scaling_without_touching_published_results(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check dry-run budgets and all catalog roots without publication."""
    manifest = simulate.ROOT.joinpath('reporting', 'run.json')
    original_manifest = manifest.read_bytes()
    _CHECK.assertEqual(
        simulate.main(
            [
                '--plan',
                '--trials',
                '5000000',
                '--chunk',
                '500000',
                '--workers',
                '4',
            ],
        ),
        0,
    )
    raw_report: object = cast(object, json.loads(capsys.readouterr().out))
    if not isinstance(raw_report, dict):
        raise AssertionError
    report = cast(dict[object, object], raw_report)
    _CHECK.assertEqual(report['samples_per_case'], 40000000)
    _CHECK.assertEqual(report['blocks_per_replicate'], 10)
    graph_tasks = report['graph_tasks']
    if not (exact_python_int(graph_tasks) and graph_tasks < 5_000):
        raise AssertionError
    raw_config = report['config']
    if not isinstance(raw_config, dict):
        raise AssertionError
    config = cast(dict[object, object], raw_config)
    _CHECK.assertEqual(config['engine'], 'blocks')
    _CHECK.assertEqual(config['scheduler'], 'processes')
    _CHECK.assertEqual(config['replicates'], 8)
    _CHECK.assertEqual(config['seeds'], list(simulate.SEEDS[:8]))
    expected_source = {
        'path': 'random_seeds.txt',
        'sha256': hashlib.sha256(RANDOM_SEED_PATH.read_bytes()).hexdigest(),
    }
    _CHECK.assertEqual(config['seed_source'], expected_source)

    # All 100 roots must be accepted without a production run. A tiny
    # lazy graph exercises the expanded CLI limit without sampling.
    _CHECK.assertEqual(
        simulate.main(
            ['--plan', '--trials', '2', '--chunk', '2', '--replicates', '100'],
        ),
        0,
    )
    raw_full_plan: object = cast(object, json.loads(capsys.readouterr().out))
    if not isinstance(raw_full_plan, dict):
        raise AssertionError
    full_plan = cast(dict[object, object], raw_full_plan)
    _CHECK.assertEqual(full_plan['samples_per_case'], 200)
    raw_full_config = full_plan['config']
    if not isinstance(raw_full_config, dict):
        raise AssertionError
    full_config = cast(dict[object, object], raw_full_config)
    _CHECK.assertEqual(full_config['seeds'], list(simulate.SEEDS))
    _CHECK.assertEqual(full_config['seed_source'], expected_source)
    with pytest.raises(SystemExit) as invalid_replicates:
        simulate.main(['--plan', '--replicates', '101'])
    _CHECK.assertEqual(invalid_replicates.value.code, 2)
    _CHECK.assertIn('invalid choice', capsys.readouterr().err)
    _CHECK.assertEqual(manifest.read_bytes(), original_manifest)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(
    _DEAL_POLICY_02.pre_01,
)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(
    _DEAL_POLICY_02.pre_02,
)
# Contract: Before call: capsys is not identical to None.
@deal.pre(
    _DEAL_POLICY_02.pre_03,
)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, time, import, syscall, random, global.
@deal.has(
    'network',
    'read',
    'write',
    'stdout',
    'stderr',
    'time',
    'import',
    'syscall',
    'random',
    'global',
)
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   ImportError, RuntimeError, JSONDecodeError, NotImplementedError, csv.Error,
#   SubprocessError, CalledProcessError, TimeoutExpired, SystemExit.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    ImportError,
    RuntimeError,
    JSONDecodeError,
    NotImplementedError,
    csv.Error,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    SystemExit,
)
# Contract: Before call: simulate.DEFAULT_TRIALS is greater than 1000000.
@deal.pre(
    _DEAL_POLICY_02.pre_09,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_10,
)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(
    _DEAL_POLICY_02.pre_11,
)
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(
    _DEAL_POLICY_02.pre_12,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least 8.
@deal.pre(
    _DEAL_POLICY_02.pre_13,
)
# Contract: Before call: the number of items in the set of simulate.SEEDS[:8]
#   equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_14,
)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(
    _DEAL_POLICY_02.pre_15,
)
def test_cli_rejects_invalid_tasks_and_optional_diagnostics(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Reject bad factories, scalar references, and impossible rates."""
    # Both explicit diagnostics options require the same optional import
    # before graph construction. Keep the manifest byte-for-byte unchanged.
    manifest = simulate.ROOT.joinpath('reporting', 'run.json')
    original_manifest = manifest.read_bytes()
    # Malformed external factories must be rejected before starting graphs
    # or writing a report, even in the no-execution planning mode.
    invalid_task_factory = Mock(return_value=Mock(return_value=object()))
    with patch.object(simulate, 'delayed', new=invalid_task_factory):
        with pytest.raises(
            TypeError, match='reference graph must contain Delayed',
        ):
            simulate.main(
                [
                    '--plan',
                    '--trials',
                    '12',
                    '--chunk',
                    '6',
                    '--replicates',
                    '1',
                ],
            )
        with pytest.raises(
            TypeError, match='block graph must contain Delayed',
        ):
            simulate.graph_hoeflin_blocks(
                {'trials': 12, 'chunk': 6, 'seeds': [simulate.SEEDS[0]]},
            )
    _CHECK.assertEqual(manifest.read_bytes(), original_manifest)
    # Reject a malformed dynamic numerical-export schema before any
    # integration or production graph construction takes place.
    for exports in (
        {},
        {'joint_tail': None, 'CASES': ()},
        {'joint_tail': Mock()},
        {'joint_tail': Mock(), 'CASES': (('invalid', True, 0.1),)},
    ):
        with (
            patch.object(runpy, 'run_path', return_value=exports),
            pytest.raises((TypeError, ValueError)),
        ):
            simulate.reference_data('towers-multiple-test-admissions')
    # The scalar adapter must reject malformed outputs before the solver
    # receives them; no string coercion, missing-key exception or silently
    # accepted impossible probability is permitted.
    for invalid_scalar in (None, True, '0.1', float('nan'), float('inf')):
        with pytest.raises(TypeError, match='finite real number'):
            simulate.checked_reference_joint(
                Mock(return_value=invalid_scalar), 0.0, 0.0, 0.7,
            )
    for impossible_probability in (-0.1, 0.6):
        with pytest.raises(ValueError, match='probability bounds'):
            simulate.checked_reference_joint(
                Mock(return_value=impossible_probability), 0.0, 0.0, 0.7,
            )
    valid_scalar = Mock(return_value=0.25)
    _CHECK.assertEqual(
        simulate.checked_reference_joint(valid_scalar, 0.0, 0.0, 0.7),
        0.25,
    )
    valid_scalar.assert_called_once_with(0.0, 0.0, 0.7)
    _CHECK.assertEqual(manifest.read_bytes(), original_manifest)
    _CHECK.assertEqual(capsys.readouterr().out, '')


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(
    _DEAL_POLICY_02.pre_01,
)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(
    _DEAL_POLICY_02.pre_02,
)
# Contract: Before call: capsys is not identical to None.
@deal.pre(
    _DEAL_POLICY_02.pre_03,
)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, time, import, syscall, random, global.
@deal.has(
    'network',
    'read',
    'write',
    'stdout',
    'stderr',
    'time',
    'import',
    'syscall',
    'random',
    'global',
)
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   ImportError, RuntimeError, JSONDecodeError, NotImplementedError, csv.Error,
#   SubprocessError, CalledProcessError, TimeoutExpired, SystemExit.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    ImportError,
    RuntimeError,
    JSONDecodeError,
    NotImplementedError,
    csv.Error,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    SystemExit,
)
# Contract: Before call: simulate.DEFAULT_TRIALS is greater than 1000000.
@deal.pre(
    _DEAL_POLICY_02.pre_09,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_10,
)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(
    _DEAL_POLICY_02.pre_11,
)
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(
    _DEAL_POLICY_02.pre_12,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least 8.
@deal.pre(
    _DEAL_POLICY_02.pre_13,
)
# Contract: Before call: the number of items in the set of simulate.SEEDS[:8]
#   equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_14,
)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(
    _DEAL_POLICY_02.pre_15,
)
def test_cli_diagnostics_preflight_and_dry_run(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check Bokeh preflight and dry-run behavior without executing a graph."""
    # Both explicit diagnostics options require the same optional import
    # before graph construction. Keep the manifest byte-for-byte unchanged.
    manifest = simulate.ROOT.joinpath('reporting', 'run.json')
    original_manifest = manifest.read_bytes()
    with patch.object(
        simulate,
        'import_module',
        side_effect=ModuleNotFoundError("No module named 'bokeh'"),
    ) as missing:
        with patch.object(simulate, 'graph_hoeflin_blocks') as graph:
            for flag, value in (
                ('--performance-report', 'unused.html'),
                ('--dashboard-address', 'localhost:8787'),
            ):
                with pytest.raises(SystemExit) as error:
                    simulate.main(['--scheduler', 'distributed', flag, value])
                _CHECK.assertEqual(error.value.code, 2)
                _CHECK.assertIn('requires Bokeh', capsys.readouterr().err)
            _CHECK.assertEqual(missing.call_count, 2)
            graph.assert_not_called()
        # A dry run does not need the optional package, even when the
        # requested eventual execution would generate a performance report.
        missing.reset_mock()
        _CHECK.assertEqual(
            simulate.main(
                [
                    '--plan',
                    '--scheduler',
                    'distributed',
                    '--performance-report',
                    'unused.html',
                    '--trials',
                    '12000',
                    '--chunk',
                    '3000',
                    '--replicates',
                    '2',
                    '--workers',
                    '2',
                ],
            ),
            0,
        )
        missing.assert_not_called()
        raw_plan: object = cast(object, json.loads(capsys.readouterr().out))
        _CHECK.assertIsInstance(raw_plan, dict)
        plan = cast(dict[object, object], raw_plan)
        _CHECK.assertEqual(plan['samples_per_case'], 24000)
        raw_plan_config = plan['config']
        _CHECK.assertIsInstance(raw_plan_config, dict)
        plan_config = cast(dict[object, object], raw_plan_config)
        _CHECK.assertEqual(plan_config['scheduler'], 'distributed')
    _CHECK.assertEqual(manifest.read_bytes(), original_manifest)


class SchedulerMocks(TypedDict):
    """Direct mock references for the independent Dask lifecycle test."""

    compute_call: Mock
    result_call: Mock
    future: Mock
    cluster: Mock
    client: Mock
    cluster_enter: Mock
    client_enter: Mock
    cluster_exit: Mock
    client_exit: Mock
    cluster_context: MagicMock
    client_context: MagicMock
    cluster_constructor: Mock
    client_constructor: Mock


type _MockPost = Callable[[SchedulerMocks], bool]


class DealPolicySchedulerMocks(NamedTuple):
    """Require fresh, linked mocks representing the public Dask handles."""

    result_type: Callable[[object], bool]
    nominal_future: _MockPost
    nominal_cluster: _MockPost
    nominal_context: _MockPost
    fresh_calls: _MockPost
    distinct: _MockPost
    cluster_entry: _MockPost
    client_entry: _MockPost
    cluster_factory: _MockPost
    client_factory: _MockPost
    cluster_exit: _MockPost
    client_exit: _MockPost
    history: _MockPost
    reference: _MockPost


_DEAL_ARGS_SCHEDULER_MOCKS: Final[
    tuple[
        Callable[[object], bool],
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
        _MockPost,
    ]
] = (
    # result_type
    lambda result: isinstance(
        result, dict,
    ),
    # nominal_future
    lambda result: isinstance(
        cast(object, result['future']), Future,
    ),
    # nominal_cluster
    lambda result: isinstance(
        cast(object, result['cluster']), LocalCluster,
    ),
    # nominal_context
    lambda result: isinstance(
        cast(object, result['cluster_context']), LocalCluster,
    ),
    # fresh_calls
    lambda result: all(
        mock.call_count == 0
        for mock in (
            result['compute_call'],
            result['result_call'],
            result['future'],
            result['cluster'],
            result['client'],
            result['cluster_enter'],
            result['client_enter'],
            result['cluster_exit'],
            result['client_exit'],
            result['cluster_context'],
            result['client_context'],
            result['cluster_constructor'],
            result['client_constructor'],
        )
    ),
    # distinct
    lambda result: (
        len(
            {
                id(mock)
                for mock in (
                    result['compute_call'],
                    result['result_call'],
                    result['future'],
                    result['cluster'],
                    result['client'],
                    result['cluster_enter'],
                    result['client_enter'],
                    result['cluster_exit'],
                    result['client_exit'],
                    result['cluster_context'],
                    result['client_context'],
                    result['cluster_constructor'],
                    result['client_constructor'],
                )
            },
        )
        == 13
    ),
    # cluster_entry
    lambda result: (
        cast(object, result['cluster_enter'].return_value) is result['cluster']
    ),
    # client_entry
    lambda result: (
        cast(object, result['client_enter'].return_value) is result['client']
    ),
    # cluster_factory
    lambda result: (
        cast(object, result['cluster_constructor'].return_value)
        is result['cluster_context']
    ),
    # client_factory
    lambda result: (
        cast(object, result['client_constructor'].return_value)
        is result['client_context']
    ),
    # cluster_exit
    lambda result: (
        cast(object, result['cluster_exit'].return_value) is False
    ),
    # client_exit
    lambda result: (
        cast(object, result['client_exit'].return_value) is False
    ),
    # history
    lambda result: protected_history_intact(),
    # reference
    lambda result: reference_inputs_intact(),
)


_DEAL_POLICY_SCHEDULER_MOCKS: Final[DealPolicySchedulerMocks] = (
    DealPolicySchedulerMocks(*_DEAL_ARGS_SCHEDULER_MOCKS)
)


# Contract: Return the typed inventory of observable mock handles.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.result_type)
# Contract: The Future mock has the public Future specification.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.nominal_future)
# Contract: The cluster mock has the canonical LocalCluster specification.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.nominal_cluster)
# Contract: The cluster context has the canonical LocalCluster specification.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.nominal_context)
# Contract: No observed operation is called during fixture construction.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.fresh_calls)
# Contract: All thirteen observed operations remain separately identifiable.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.distinct)
# Contract: Cluster entry returns the intended nominal cluster.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.cluster_entry)
# Contract: Client entry returns the intended client handle.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.client_entry)
# Contract: The cluster constructor returns the intended context.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.cluster_factory)
# Contract: The client constructor returns the intended context.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.client_factory)
# Contract: The cluster exit does not suppress exceptions.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.cluster_exit)
# Contract: The client exit does not suppress exceptions.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.client_exit)
# Contract: Protected historical evidence remains intact.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.history)
# Contract: The recorded reference inputs remain intact.
@deal.post(_DEAL_POLICY_SCHEDULER_MOCKS.reference)
# Contract: Construct mock handles without changing physical report files.
@deal.has('read', 'import', 'network')
def _scheduler_handles() -> SchedulerMocks:
    """Build fresh nominal mock handles without launching Dask workers."""
    # Keep direct references to every observed operation rather than
    # recovering dynamically created Any attributes from nested mocks.
    # The separate exit mocks still test the actual context lifetimes.
    compute_call = Mock(return_value=[])
    result_call = Mock(return_value=['not a manifest'])
    future = Mock(spec=Future, result=result_call)
    cluster = Mock(spec=LocalCluster)
    client = Mock(compute=compute_call)
    cluster_enter = Mock(return_value=cluster)
    client_enter = Mock(return_value=client)
    cluster_exit = Mock(return_value=False)
    client_exit = Mock(return_value=False)
    cluster_context = MagicMock(
        spec=LocalCluster, __enter__=cluster_enter, __exit__=cluster_exit,
    )
    client_context = MagicMock(__enter__=client_enter, __exit__=client_exit)
    cluster_constructor = Mock(return_value=cluster_context)
    client_constructor = Mock(return_value=client_context)
    return SchedulerMocks(
        compute_call=compute_call,
        result_call=result_call,
        future=future,
        cluster=cluster,
        client=client,
        cluster_enter=cluster_enter,
        client_enter=client_enter,
        cluster_exit=cluster_exit,
        client_exit=client_exit,
        cluster_context=cluster_context,
        client_context=client_context,
        cluster_constructor=cluster_constructor,
        client_constructor=client_constructor,
    )


type _DiagnosticsPre = Callable[[list[str], SchedulerMocks], bool]


class DealPolicyDiagnosticLifecycle(NamedTuple):
    """Guard the already-probed scheduler before the diagnostic lifecycle."""

    args: Callable[[object, SchedulerMocks], bool] = (
        lambda arguments, handles: isinstance(arguments, list)
    )
    handles: Callable[[list[str], object], bool] = (
        lambda arguments, handles: isinstance(handles, dict)
    )
    distributed: _DiagnosticsPre = lambda arguments, handles: (
        arguments[:2] == ['--scheduler', 'distributed']
    )
    trial_count: _DiagnosticsPre = lambda arguments, handles: (
        arguments[2:4] == ['--trials', '12']
    )
    chunk_count: _DiagnosticsPre = lambda arguments, handles: (
        arguments[4:6] == ['--chunk', '6']
    )
    replicates: _DiagnosticsPre = lambda arguments, handles: (
        arguments[6:8] == ['--replicates', '1']
    )
    workers: _DiagnosticsPre = lambda arguments, handles: (
        arguments[8:10] == ['--workers', '1']
    )
    no_diagnostics: _DiagnosticsPre = lambda arguments, handles: (
        '--performance-report' not in arguments
        and '--dashboard-address' not in arguments
    )
    computed: _DiagnosticsPre = lambda arguments, handles: (
        handles['compute_call'].call_count == 1
    )
    resolved: _DiagnosticsPre = lambda arguments, handles: (
        handles['result_call'].call_count == 1
    )
    history: _DiagnosticsPre = lambda arguments, handles: (
        protected_history_intact()
    )
    references: _DiagnosticsPre = lambda arguments, handles: (
        reference_inputs_intact()
    )


_DEAL_POLICY_DIAGNOSTIC: Final[DealPolicyDiagnosticLifecycle] = (
    DealPolicyDiagnosticLifecycle()
)


# Contract: Require the original CLI argument list.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.args)
# Contract: Require the actual mock handle inventory.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.handles)
# Contract: Exercise only the distributed scheduler backend.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.distributed)
# Contract: Keep exactly twelve samples in the control graph.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.trial_count)
# Contract: Use the original six-sample block length.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.chunk_count)
# Contract: Keep one replicate in the control graph.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.replicates)
# Contract: Configure precisely one mock worker process.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.workers)
# Contract: The initial arguments must omit the optional diagnostic flags.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.no_diagnostics)
# Contract: The prior success control submitted exactly one terminal.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.computed)
# Contract: The prior success control resolved exactly one Future.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.resolved)
# Contract: Protected historical artifacts remain intact before diagnostics.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.history)
# Contract: Retain the reference input evidence.
@deal.pre(_DEAL_POLICY_DIAGNOSTIC.references)
# Contract: The diagnostic check returns no replacement manifest.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: Preserve the historical artifacts after diagnostics.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: Preserve input references after the diagnostic check.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
def _check_diagnostic_lifecycle(
    arguments: list[str], handles: SchedulerMocks,
) -> None:
    """Independently verify the diagnostic context entry and exit order."""
    # Exercise the optional diagnostic factory without launching workers
    # or writing an actual HTML report. It must receive the supplied
    # filename and surround the computation inside both outer contexts.
    diagnostic_enter = Mock(return_value=None)
    diagnostic_exit = Mock(return_value=False)
    diagnostic_context = MagicMock(
        __enter__=diagnostic_enter, __exit__=diagnostic_exit,
    )
    diagnostic_constructor = Mock(return_value=diagnostic_context)
    lifecycle = Mock()
    lifecycle.attach_mock(handles['cluster_enter'], 'enter_cluster')
    lifecycle.attach_mock(handles['client_enter'], 'enter_client')
    lifecycle.attach_mock(diagnostic_constructor, 'open_diagnostic')
    lifecycle.attach_mock(diagnostic_enter, 'enter_diagnostic')
    lifecycle.attach_mock(handles['compute_call'], 'compute')
    lifecycle.attach_mock(handles['result_call'], 'result')
    lifecycle.attach_mock(diagnostic_exit, 'exit_diagnostic')
    lifecycle.attach_mock(handles['client_exit'], 'exit_client')
    lifecycle.attach_mock(handles['cluster_exit'], 'exit_cluster')
    with (
        patch.object(simulate, 'import_module', return_value=Mock()),
        patch(
            'dask.distributed.performance_report',
            new=diagnostic_constructor,
        ),
    ):
        _CHECK.assertEqual(
            simulate.main(
                arguments
                + [
                    '--dashboard-address',
                    'localhost:8787',
                    '--performance-report',
                    'unused.html',
                ],
            ),
            0,
        )
    diagnostic_constructor.assert_called_once_with(filename='unused.html')
    handles['cluster_constructor'].assert_called_with(
        n_workers=1,
        threads_per_worker=1,
        processes=True,
        memory_limit='2GiB',
        dashboard_address='localhost:8787',
    )
    _CHECK.assertEqual(
        [entry[0] for entry in lifecycle.mock_calls],
        [
            'enter_cluster',
            'enter_client',
            'open_diagnostic',
            'enter_diagnostic',
            'compute',
            'result',
            'exit_diagnostic',
            'exit_client',
            'exit_cluster',
        ],
    )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(
    _DEAL_POLICY_02.pre_01,
)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(
    _DEAL_POLICY_02.pre_02,
)
# Contract: Before call: capsys is not identical to None.
@deal.pre(
    _DEAL_POLICY_02.pre_03,
)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, time, import, syscall, random, global.
@deal.has(
    'network',
    'read',
    'write',
    'stdout',
    'stderr',
    'time',
    'import',
    'syscall',
    'random',
    'global',
)
# Contract: Permit only these exception types to escape: AssertionError,
#   ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError, OSError,
#   ImportError, RuntimeError, JSONDecodeError, NotImplementedError, csv.Error,
#   SubprocessError, CalledProcessError, TimeoutExpired, SystemExit.
@deal.raises(
    AssertionError,
    ValueError,
    TypeError,
    OverflowError,
    KeyError,
    ZeroDivisionError,
    OSError,
    ImportError,
    RuntimeError,
    JSONDecodeError,
    NotImplementedError,
    csv.Error,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    SystemExit,
)
# Contract: Before call: simulate.DEFAULT_TRIALS is greater than 1000000.
@deal.pre(
    _DEAL_POLICY_02.pre_09,
)
# Check the independent seed, model and block-budget assumptions.
# Contract: Before call: simulate.DEFAULT_REPLICATES equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_10,
)
# Contract: Before call: simulate.DEFAULT_CHUNK equals 500000.
@deal.pre(
    _DEAL_POLICY_02.pre_11,
)
# Contract: Before call: simulate.DEFAULT_TRIALS equals 5000000.
@deal.pre(
    _DEAL_POLICY_02.pre_12,
)
# Contract: Before call: the number of items in simulate.SEEDS is at least 8.
@deal.pre(
    _DEAL_POLICY_02.pre_13,
)
# Contract: Before call: the number of items in the set of simulate.SEEDS[:8]
#   equals 8.
@deal.pre(
    _DEAL_POLICY_02.pre_14,
)
# Contract: Before call: the number of items in simulate.PROJECTS equals 3.
@deal.pre(
    _DEAL_POLICY_02.pre_15,
)
def test_distributed_scheduler_validates_handles_and_lifecycle(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check distributed handle types and ordered diagnostic context exits."""
    manifest = simulate.ROOT.joinpath('reporting', 'run.json')
    original_manifest = manifest.read_bytes()
    # Use the actual public Future and LocalCluster classes as the
    # nominal mock specifications. Patch the Dask reexported constructor,
    # not the canonical distributed class used for runtime validation.
    # Graph construction is real; no workers or terminal task are started.

    arguments = [
        '--scheduler',
        'distributed',
        '--trials',
        '12',
        '--chunk',
        '6',
        '--replicates',
        '1',
        '--workers',
        '1',
    ]
    handles = _scheduler_handles()
    with (
        patch(
            'dask.distributed.LocalCluster',
            new=handles['cluster_constructor'],
        ),
        patch('dask.distributed.Client', new=handles['client_constructor']),
    ):
        # An invalid constructor result is rejected before entering a
        # context or constructing a client; an invalid entered value still
        # unwinds the cluster context. Neither is allowed to submit work.
        handles['cluster_constructor'].return_value = object()
        with pytest.raises(
            TypeError, match='cluster factory must return a LocalCluster',
        ):
            simulate.main(arguments)
        handles['cluster_enter'].assert_not_called()
        handles['cluster_exit'].assert_not_called()
        handles['client_constructor'].assert_not_called()
        handles['compute_call'].assert_not_called()

        handles['cluster_constructor'].return_value = handles[
            'cluster_context'
        ]
        handles['cluster_enter'].return_value = object()
        with pytest.raises(
            TypeError, match='cluster context must enter a LocalCluster',
        ):
            simulate.main(arguments)
        handles['cluster_enter'].assert_called_once_with()
        handles['cluster_exit'].assert_called_once()
        handles['client_constructor'].assert_not_called()
        handles['compute_call'].assert_not_called()
        _CHECK.assertEqual(manifest.read_bytes(), original_manifest)

        # Isolate the subsequent lifecycle counts without losing the
        # existing malformed-Future, invalid-manifest and success controls.
        handles['cluster_enter'].reset_mock()
        handles['cluster_exit'].reset_mock()
        handles['cluster_enter'].return_value = handles['cluster']
        with pytest.raises(RuntimeError, match='single distributed Future'):
            simulate.main(arguments)
        handles['compute_call'].assert_called_once()

        # A correctly shaped Future can still resolve to invalid data.
        # Keep that check independent of the scheduler-handle check.
        handles['compute_call'].reset_mock()
        handles['compute_call'].return_value = handles['future']
        with pytest.raises(RuntimeError, match='completed report manifest'):
            simulate.main(arguments)
        handles['result_call'].assert_called_once_with()
        handles['compute_call'].assert_called_once()

        # Verify success propagates exactly the returned manifest and
        # still waits for the single Future before leaving the contexts.
        handles['result_call'].reset_mock()
        handles['compute_call'].reset_mock()
        returned_manifest = {'test_only': True}
        handles['result_call'].return_value = returned_manifest
        _CHECK.assertEqual(simulate.main(arguments), 0)
        handles['result_call'].assert_called_once_with()
        handles['compute_call'].assert_called_once()
        raw_output: object = cast(object, json.loads(capsys.readouterr().out))
        _CHECK.assertIsInstance(raw_output, dict)
        _CHECK.assertEqual(
            cast(dict[object, object], raw_output)['report_manifest'],
            returned_manifest,
        )
        _CHECK.assertEqual(
            cast(dict[object, object], raw_output)['samples_per_case'], 12,
        )
        _CHECK.assertTrue(
            handles['cluster_enter'].call_count
            == handles['client_enter'].call_count == 3,
        )
        _CHECK.assertTrue(
            handles['cluster_exit'].call_count
            == handles['client_exit'].call_count == 3,
        )
        handles['cluster_constructor'].assert_called_with(
            n_workers=1,
            threads_per_worker=1,
            processes=True,
            memory_limit='2GiB',
            dashboard_address=None,
        )

        _check_diagnostic_lifecycle(arguments, handles)
    _CHECK.assertEqual(manifest.read_bytes(), original_manifest)

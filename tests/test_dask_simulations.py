"""Independently test Dask report moments, rates, and artifact boundaries.

Independent checks of Dask report moments, event rates and artifact
boundaries.

The fixtures use deliberately different replicate centres and denominators so
incorrect averaging or conditional-rate bookkeeping cannot pass by symmetry.
All files written by these tests are disposable scratch artifacts.  Published
reports and historical scientific evidence remain protected by explicit frames.
"""

import copy
import csv
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from json import JSONDecodeError
from operator import getitem, methodcaller
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast
from unittest import TestCase
from unittest.mock import Mock, patch

import dask.array as da
import deal
import numpy as np
import pytest
from conftest import (
    HOEFLIN_SYNTHETIC_MODEL,
    ROOT,
    SCALAR_APPROX,
    SIMULATION_SOURCE_PATH,
    protected_history_intact,
    reference_inputs_intact,
)
from dask.delayed import Delayed
from scipy.stats import binomtest

from library.python.numeric import exact_python_int
from library.python.statistics import (
    MomentEstimateRequest,
    event_estimates,
    moment_estimates,
    sample_identifiers,
)
from reporting import assets, simulate, statistics
from reporting.block_simulations import compute, delayed
from reporting.simulate import GraphConfig

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


HOEFLIN = 'hoeflin-ferguson'
TOWERS = 'towers-multiple-test-admissions'
SEQUENTIAL = 'sequential-conditional-means'


class GraphConfigOverride(TypedDict, total=False):
    """Single-field negative-test overrides with the original sampling types.

    Values deliberately violate the graph domain rather than its static
    types, for example a zero chunk or duplicate integer seeds.
    """

    trials: int
    chunk: int
    seeds: list[int]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]
type _PolicyValidator2 = Callable[[object], bool | str]


# Fixed repository paths used by zero-argument filesystem guards.
# Only paths are bound here; each Deal call still checks the
# current filesystem state through the bound pathlib method.
_BLOCK_SOURCE_PATH: Final[Path] = ROOT.joinpath(
    'reporting',
    'block_simulations.py',
)
_ASSET_SOURCE_PATH: Final[Path] = ROOT.joinpath(
    'reporting',
    'assets.py',
)


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyMomentMeta(NamedTuple):
    """Immutable named validators for moment meta."""

    guard_post_protected_history: _PolicyValidator1 = lambda result: (
        protected_history_intact()
    )
    guard_post_reference_inputs: _PolicyValidator1 = lambda result: (
        reference_inputs_intact()
    )
    guard_post_returns_none: _PolicyValidator1 = lambda result: result is None
    guard_pre_three_distinct_projects: _PolicyValidator1 = lambda _: (
        len({HOEFLIN, TOWERS, SEQUENTIAL}) == 3
    )
    guard_pre_reporting_block_simulations_py_file: _PolicyValidator1 = (
        lambda _: ROOT.joinpath('reporting', 'block_simulations.py').is_file()
    )
    guard_pre_reporting_simulate_py_file: _PolicyValidator1 = lambda _: (
        SIMULATION_SOURCE_PATH.is_file()
    )
    guard_pre_reporting_assets_py_file: _PolicyValidator1 = lambda _: (
        ROOT.joinpath('reporting', 'assets.py').is_file()
    )
    guard_pre_moment_result_callable: _PolicyValidator1 = lambda _: (
        callable(statistics.moment_result)
    )
    guard_pre_statistics_event_result_callable: _PolicyValidator1 = lambda _: (
        callable(statistics.event_result)
    )
    guard_pre_statistics_pool_rows_callable: _PolicyValidator1 = lambda _: (
        callable(statistics.pool_rows)
    )
    guard_pre_assets_write_assets_callable: _PolicyValidator1 = lambda _: (
        callable(assets.write_assets)
    )
    guard_pre_protected_history: _PolicyValidator1 = lambda _: (
        protected_history_intact()
    )
    guard_pre_reference_inputs: _PolicyValidator1 = lambda _: (
        reference_inputs_intact()
    )
    guard_pre_asset_root_matches: _PolicyValidator1 = lambda _: (
        assets.ROOT == ROOT
    )
    # Typed predicates for moment_meta; input and result types mirror its

    # signature.

    # Preserve the complete original lambda and its runtime argument names.
    check_moment_meta_post_04: _PolicyValidator2 = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['project'] == HOEFLIN
    )
    check_moment_meta_post_05: Callable[
        [dict[str, str | int | float]],
        bool | str,
    ] = lambda result: result['n_samples'] == 3 and result['n'] == 2
    closed_three_projects: Callable[[], bool] = lambda: (
        len({HOEFLIN, TOWERS, SEQUENTIAL}) == 3
    )
    closed_statistics_moment_result_callable: Callable[[], bool] = lambda: (
        callable(statistics.moment_result)
    )
    closed_statistics_event_result_callable: Callable[[], bool] = lambda: (
        callable(statistics.event_result)
    )
    closed_statistics_pool_rows_callable: Callable[[], bool] = lambda: (
        callable(statistics.pool_rows)
    )
    closed_assets_write_assets_callable: Callable[[], bool] = lambda: callable(
        assets.write_assets,
    )


_DEAL_POLICY_01: Final[DealPolicyMomentMeta] = DealPolicyMomentMeta()


@pytest.fixture(name='moment_meta')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['project'] equals HOEFLIN).
@deal.post(_DEAL_POLICY_01.check_moment_meta_post_04)
# Contract: On return: (result['n_samples'] equals 3; and result['n'] equals
#   2).
@deal.post(_DEAL_POLICY_01.check_moment_meta_post_05)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: _BLOCK_SOURCE_PATH is an existing file.
@deal.pre(_BLOCK_SOURCE_PATH.is_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(SIMULATION_SOURCE_PATH.is_file)
# Contract: Before call: _ASSET_SOURCE_PATH is an existing file.
@deal.pre(_ASSET_SOURCE_PATH.is_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.closed_assets_write_assets_callable)
def _moment_meta_fixture() -> dict[str, str | int | float]:
    """Supply standardized-composite metadata independently of simulation."""
    return {
        'project': HOEFLIN,
        'n_samples': 3,
        'replicate': 0,
        'seed': 11,
        **HOEFLIN_SYNTHETIC_MODEL,
    }


class DealPolicyDaskMetadataAndDomains(NamedTuple):
    """Validate the small synthetic metadata and numerical test domains."""

    event_fixture_post_04: Callable[[object], bool | str] = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['project'] == TOWERS
    )
    event_fixture_post_05: Callable[
        [dict[str, str | int | float]], bool | str,
    ] = lambda result: (
        result['n_samples'] == 1000 and result['p_a'] != result['p_b']
    )
    moment_pool_pre_03: Callable[[object], bool | str] = lambda moment_meta: (
        isinstance(moment_meta, dict)
        and cast(Mapping[object, object], moment_meta)['n_samples'] == 3
    )
    conditional_interval_pre_03: Callable[[object], bool | str] = (
        lambda event_meta: (
            isinstance(event_meta, dict)
            and cast(Mapping[object, object], event_meta)['n_samples'] == 1000
        )
    )
    zero_event_pre_03: Callable[[dict[str, str | int | float]], bool | str] = (
        lambda event_meta: (
            isinstance(cast(object, event_meta), dict)
            and exact_python_int(event_meta['n_samples'])
            and (event_meta['n_samples'] >= 2)
        )
    )
    nonfinite_display_pre_04: Callable[[float], bool | str] = lambda value: (
        isinstance(value, float)
    )
    small_graph_post_04: Callable[[object], bool | str] = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['trials'] == 2000
    )
    small_graph_post_05: Callable[[GraphConfig], bool | str] = lambda result: (
        result['chunk'] == 500 and len(result['seeds']) == 1
    )


_DEAL_POLICY_02: Final[DealPolicyDaskMetadataAndDomains] = (
    DealPolicyDaskMetadataAndDomains()
)


@pytest.fixture(name='event_meta')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['project'] equals TOWERS).
@deal.post(_DEAL_POLICY_02.event_fixture_post_04)
# Contract: On return: (result['n_samples'] equals 1000; and result['p_a']
#   differs from result['p_b']).
@deal.post(_DEAL_POLICY_02.event_fixture_post_05)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: _BLOCK_SOURCE_PATH is an existing file.
@deal.pre(_BLOCK_SOURCE_PATH.is_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(SIMULATION_SOURCE_PATH.is_file)
# Contract: Before call: _ASSET_SOURCE_PATH is an existing file.
@deal.pre(_ASSET_SOURCE_PATH.is_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.closed_assets_write_assets_callable)
def _event_meta_fixture() -> dict[str, str | int | float]:
    """Use unequal marginals to reveal denominator substitutions."""
    return {
        'project': TOWERS,
        'n_samples': 1000,
        'replicate': 0,
        'seed': 13,
        'case_index': 0,
        'label': 'synthetic_asymmetric',
        'p_a': 0.2,
        'p_b': 0.3,
        'theory_joint': 0.1,
        'cutoff_a': 0.0,
        'cutoff_b': 0.0,
    }


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (moment_meta is an instance of dict; and
#   cast(Mapping[object, object], moment_meta)['n_samples'] equals 3).
@deal.pre(
    _DEAL_POLICY_02.moment_pool_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, random,
#   global, import, syscall.
@deal.has('network', 'read', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_moment_pool_matches_combined_sample_not_average_of_variances(
    moment_meta: dict[str, str | int | float],
) -> None:
    """Include between-replicate displacement in pooled sample variance."""
    first = statistics.moment_result(moment_meta, -1.0, 1.0, 0.2)
    second = statistics.moment_result(
        dict(moment_meta, n_samples=2, replicate=1, seed=17), 5.0, 8.0, 0.7,
    )
    untouched = copy.deepcopy([first, second])
    pooled = statistics.pool_rows(HOEFLIN, [first, second])[0]
    # [-2,-1,0] and [3,7] have the moments supplied above. Dask's reduction
    # supplies an independent combined-array calculation with ddof=1.
    # Use the documented integer chunk size even though the pinned Dask
    # signature infers chunks as str. Check the actual lazy array class.
    from_array = cast(Callable[..., object], da.from_array)
    combined = from_array([-2.0, -1.0, 0.0, 3.0, 7.0], chunks=2)
    if not isinstance(combined, da.Array):
        raise AssertionError
    _CHECK.assertEqual(cast(object, combined.chunks), ((2, 2, 1),))
    execute = cast(
        Callable[[da.Array, da.Array], object],
        partial(compute, scheduler='single-threaded'),
    )
    # The inferred reduction results reference a different internal
    # Array class. Check the actual public lazy arrays, independently
    # retaining the sample variance and one shared compute call.
    reduce_mean = cast(Callable[[], object], combined.mean)
    reduce_variance = cast(
        Callable[[da.Array], object], methodcaller('var', ddof=1),
    )
    mean_array, variance_array = reduce_mean(), reduce_variance(combined)
    if not isinstance(mean_array, da.Array):
        raise AssertionError
    if not isinstance(variance_array, da.Array):
        raise AssertionError
    raw_moments = execute(mean_array, variance_array)
    if not isinstance(raw_moments, tuple):
        raise AssertionError
    expected_mean, expected_variance = cast(tuple[object, ...], raw_moments)
    if not isinstance(expected_mean, (float, np.float64)):
        raise AssertionError
    if not isinstance(expected_variance, (float, np.float64)):
        raise AssertionError
    _CHECK.assertEqual(pooled['n_samples'], 5)
    _CHECK.assertEqual(pooled['mean'], SCALAR_APPROX(float(expected_mean)))
    _CHECK.assertEqual(
        pooled['variance'],
        SCALAR_APPROX(float(expected_variance)),
    )
    _CHECK.assertNotEqual(pooled['variance'], SCALAR_APPROX((1.0 + 8.0) / 2))
    _CHECK.assertEqual(pooled['mse'], SCALAR_APPROX((3 * 0.2 + 2 * 0.7) / 5))
    _CHECK.assertEqual([first, second], untouched)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (moment_meta is an instance of dict; and
#   cast(Mapping[object, object], moment_meta)['n_samples'] equals 3).
@deal.pre(
    _DEAL_POLICY_02.moment_pool_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, random,
#   global, import, syscall.
@deal.has('network', 'read', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_moment_pool_preserves_seed_order_and_legacy_record_schema(
    moment_meta: dict[str, str | int | float],
) -> None:
    """Check legacy normalization and exact pooled seed order."""
    first = statistics.moment_result(moment_meta, -1.0, 1.0, 0.2)
    second = statistics.moment_result(
        dict(moment_meta, n_samples=2, replicate=1, seed=17), 5.0, 8.0, 0.7,
    )
    pooled = statistics.pool_rows(HOEFLIN, [first, second])[0]
    # Seed ordering is independent of the supplied replicate order.
    reversed_pool = statistics.pool_rows(HOEFLIN, [second, first])[0]
    _CHECK.assertTrue(reversed_pool['seeds'] == pooled['seeds'] == [11, 17])
    # Legacy flat records retain the same sufficient statistics and theory
    # when their original metadata must be reconstructed from public keys.
    legacy = [
        {name: value for name, value in row.items() if name != '_meta'}
        for row in (first, second)
    ]
    _CHECK.assertEqual(statistics.pool_rows(HOEFLIN, legacy)[0], pooled)
    # Mixed NumPy integer cells normalize to the identical canonical pool.
    integral = dict(
        first, count2=np.uint64(0), count3=np.int64(0), count_rare=np.int64(0),
    )
    _CHECK.assertEqual(
        statistics.pool_rows(HOEFLIN, [integral, second])[0],
        pooled,
    )

    # A single two-observation replicate is the smallest legal pool.
    # Its unbiased variance and MSE must survive division unchanged.
    minimum = statistics.pool_rows(HOEFLIN, [second])[0]
    _CHECK.assertEqual(minimum['n_samples'], 2)
    _CHECK.assertEqual(minimum['mean'], second['mean'])
    _CHECK.assertEqual(minimum['variance'], second['variance'])
    _CHECK.assertEqual(minimum['mse'], second['mse'])


# Typed predicates for
# test_pool_rejects_duplicate_or_incompatible_replicates; input and
# result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The shared fixture returns the checked, ordered tuple of resolved rows.
type _MomentGraphRows = tuple[dict[str, object], ...]


class DealPolicyDaskTestDomains(NamedTuple):
    """Retain the distinct domain predicates for Dask regression scenarios."""

    duplicate_replicates_pre: Callable[
        [dict[str, str | int | float], str],
        bool | str,
    ] = lambda moment_meta, damage: (
        damage
        in {
            'duplicate',
            'duplicate_seed',
            'boolean_replicate',
            'negative_seed',
            'theory',
            'project',
            'zero_size',
            'one_size',
        }
    )
    invalid_moments_pre: Callable[
        [dict[str, str | int | float], str, float],
        bool | str,
    ] = lambda moment_meta, field, value: field in {'mean', 'variance', 'mse'}
    event_partition_pre: Callable[
        [dict[str, str | int | float], object],
        bool | str,
    ] = lambda event_meta, counts: (
        isinstance(
            counts,
            tuple,
        )
        and len(cast(Sequence[object], counts)) == 4
    )
    csv_schema_pre: Callable[
        [object, int | None | tuple[str, ...]],
        bool | str,
    ] = lambda tmp_path, invalid_key: (
        isinstance(tmp_path, Path) and tmp_path.is_dir()
    )
    towers_pairs_pre: Callable[
        [object, Path, list[dict[str, object]]],
        bool | str,
    ] = lambda small_config, tmp_path, towers_rows: (
        (isinstance(small_config, dict))
        and cast(Mapping[object, object], small_config)['trials'] == 2000
    )
    invalid_domains_pre: Callable[[GraphConfig, object], bool | str] = (
        lambda small_config, change: (
            isinstance(
                change,
                dict,
            )
            and len(cast(Mapping[object, object], change)) == 1
        )
    )
    pooled_corruption_pre: Callable[
        [dict[str, str | int | float], dict[str, str | int | float], str],
        bool | str,
    ] = lambda moment_meta, event_meta, project: project in {HOEFLIN, TOWERS}
    # The fixture retains the original domain; its result boundary checks

    # the ordered tuple's cardinality and declared sample size.
    moment_graph_project: Callable[[GraphConfig, str], bool] = (
        lambda small_config, project: project in {HOEFLIN, SEQUENTIAL}
    )
    moment_graph_result: Callable[[object], bool] = lambda result: isinstance(
        result, tuple,
    )
    moment_graph_count: Callable[
        [GraphConfig, str, _MomentGraphRows],
        bool,
    ] = lambda small_config, project, result: (
        len(result) == (8 if project == HOEFLIN else 24)
    )
    moment_report_project: Callable[
        [GraphConfig, str, Path, _MomentGraphRows],
        bool,
    ] = lambda small_config, project, tmp_path, moment_rows: (
        project in {HOEFLIN, SEQUENTIAL}
    )
    # Check the exact same trial count without unneeded fixture arguments.
    towers_graph_config: Callable[[GraphConfig], bool] = lambda small_config: (
        isinstance(cast(object, small_config), dict)
        and cast(Mapping[object, object], small_config)['trials'] == 2000
    )
    towers_count_config: Callable[
        [GraphConfig, list[dict[str, object]]], bool,
    ] = lambda small_config, towers_rows: (
        isinstance(
            cast(object, small_config),
            dict,
        )
        and cast(Mapping[object, object], small_config)['trials'] == 2000
    )


_DEAL_POLICY_TEST_DOMAINS: Final[DealPolicyDaskTestDomains] = (
    DealPolicyDaskTestDomains()
)


@dataclass(frozen=True, slots=True)
class DealPolicyDaskTestDomainsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    moment_graph_samples: Callable[
        [GraphConfig, str, _MomentGraphRows],
        bool,
    ]


_DEAL_POLICY_TEST_DOMAINS_COLLECTION: Final[
    DealPolicyDaskTestDomainsCollectionChecks
] = DealPolicyDaskTestDomainsCollectionChecks(
    moment_graph_samples=(
        lambda small_config, project, result: all(
            row['n_samples'] == small_config['trials'] for row in result
        )
    ),
)


@pytest.mark.parametrize(
    'damage',
    [
        'duplicate',
        'duplicate_seed',
        'boolean_replicate',
        'negative_seed',
        'theory',
        'project',
        'zero_size',
        'one_size',
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: damage belongs to {'duplicate', 'duplicate_seed',
#   'boolean_replicate', 'negative_seed', 'theory', 'project', 'zero_size',
#   'one_size'}.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.duplicate_replicates_pre)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_pool_rejects_duplicate_or_incompatible_replicates(
    moment_meta: dict[str, str | int | float],
    damage: str,
) -> None:
    """Reject duplicate streams and incompatible pooling targets.

    One stream cannot be counted twice, and incompatible targets
    cannot pool.
    """
    first = statistics.moment_result(moment_meta, 0.0, 1.0)
    second = copy.deepcopy(first)
    if damage == 'duplicate_seed':
        # A different replicate index cannot legitimize identical streams.
        second.update(replicate=1)
    elif damage == 'boolean_replicate':
        second.update(replicate=True, seed=17)
    elif damage == 'negative_seed':
        second.update(replicate=1, seed=-1)
    elif damage == 'theory':
        second.update(replicate=1, seed=17, theory_variance=2.0)
    elif damage == 'project':
        second.update(replicate=1, seed=17, project=SEQUENTIAL)
    elif damage in ('zero_size', 'one_size'):
        second.update(
            replicate=1, seed=17, n_samples=0 if damage == 'zero_size' else 1,
        )
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.pool_rows(HOEFLIN, [first, second])


# Typed predicates for test_invalid_moments_are_rejected; input and
# result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.mark.parametrize(
    'field,value', [('mean', float('nan')), ('variance', -0.1), ('mse', -0.1)],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: field belongs to {'mean', 'variance', 'mse'}.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.invalid_moments_pre)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_invalid_moments_are_rejected(
    moment_meta: dict[str, str | int | float],
    field: str,
    value: float,
) -> None:
    """Reject nonfinite observations and negative variances or MSEs."""
    arguments = {'mean': 0.0, 'variance': 1.0, 'mse': 0.1}
    arguments[field] = value
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.moment_result(
            moment_meta,
            arguments['mean'],
            arguments['variance'],
            arguments['mse'],
        )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (event_meta is an instance of dict; and
#   cast(Mapping[object, object], event_meta)['n_samples'] equals 1000).
@deal.pre(
    _DEAL_POLICY_02.conditional_interval_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, random,
#   global, import, syscall.
@deal.has('network', 'read', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_event_metadata_and_numerical_kernel_agree(
    event_meta: dict[str, str | int | float],
) -> None:
    """Preserve event metadata and validate the public numerical kernel."""
    row = statistics.event_result(event_meta, (600, 100, 200, 100))
    # The typed numerical kernel must retain every derived field of the
    # public flat record; metadata remains the caller's responsibility.
    estimates = event_estimates(1000, (600, 100, 200, 100), event_meta)
    _CHECK.assertEqual(len(estimates), 27)
    _CHECK.assertTrue(
        all((row[key] == value for key, value in estimates.items())),
    )
    _CHECK.assertNotIn('_meta', estimates)
    # Unknown JSON-compatible case annotations must survive the public
    # wrapper without becoming part of its numerical kernel.
    extended: dict[str, object] = dict(
        event_meta, annotation={'source': 'synthetic'},
    )
    before = copy.deepcopy(extended)
    annotated = statistics.event_result(extended, (600, 100, 200, 100))
    _CHECK.assertEqual(annotated['annotation'], extended['annotation'])
    _CHECK.assertEqual(annotated['_meta'], before)
    _CHECK.assertEqual(extended, before)
    for key, value in estimates.items():
        _CHECK.assertEqual(annotated[key], value)
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.event_result(
            dict(event_meta, project=HOEFLIN), (600, 100, 200, 100),
        )
    missing: dict[str, object] = dict(event_meta)
    del missing['label']
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.event_result(missing, (600, 100, 200, 100))
    # Never reinterpret text or Boolean model parameters as probabilities.
    for field in ('p_a', 'p_b', 'theory_joint'):
        for invalid in ('0.1', True, None, float('nan')):
            damaged: dict[str, object] = dict(event_meta)
            damaged[field] = invalid
            with pytest.raises(ValueError):
                statistics.event_result(damaged, (600, 100, 200, 100))


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (event_meta is an instance of dict; and
#   cast(Mapping[object, object], event_meta)['n_samples'] equals 1000).
@deal.pre(
    _DEAL_POLICY_02.conditional_interval_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, random,
#   global, import, syscall.
@deal.has('network', 'read', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_conditional_intervals_use_observed_marginal_denominators(
    event_meta: dict[str, str | int | float],
) -> None:
    """Condition on observed marginal counts rather than all trials."""
    row = statistics.event_result(event_meta, (600, 100, 200, 100))
    _CHECK.assertTrue(row['marginal_a'] == 200 and row['marginal_b'] == 300)
    _CHECK.assertEqual(row['union_count'], 400)
    _CHECK.assertEqual(row['joint'], SCALAR_APPROX(0.1))
    _CHECK.assertEqual(row['union'], SCALAR_APPROX(0.4))
    _CHECK.assertEqual(row['conditional_b_given_a'], SCALAR_APPROX(0.5))
    _CHECK.assertEqual(row['conditional_a_given_b'], SCALAR_APPROX(1 / 3))
    # Keep both original SciPy method arguments on the independent
    # reference DAG. Check the lazy receiver and returned task explicitly.
    binomial: object = delayed(binomtest)(100, 200)
    if not isinstance(binomial, Delayed):
        raise AssertionError
    interval_task = cast(
        Callable[[Delayed], object],
        methodcaller('proportion_ci', confidence_level=0.95, method='wilson'),
    )
    reference = interval_task(binomial)
    if not isinstance(reference, Delayed):
        raise AssertionError
    execute = cast(
        Callable[[object], object],
        partial(compute, scheduler='single-threaded'),
    )
    raw_interval = execute(reference)
    if not isinstance(raw_interval, tuple):
        raise AssertionError
    (interval,) = cast(tuple[object, ...], raw_interval)
    # SciPy returns a two-field ConfidenceInterval named tuple. Check the
    # resolved endpoints rather than trusting an untyped attribute access.
    if not isinstance(interval, tuple):
        raise AssertionError
    endpoints = cast(Sequence[object], interval)
    if len(endpoints) != 2:
        raise AssertionError
    interval_low, interval_high = endpoints
    _CHECK.assertIsInstance(interval_low, (float, np.floating))
    _CHECK.assertIsInstance(interval_high, (float, np.floating))
    _CHECK.assertEqual(
        row['conditional_b_given_a_low'],
        SCALAR_APPROX(interval_low),
    )
    _CHECK.assertEqual(
        row['conditional_b_given_a_high'],
        SCALAR_APPROX(interval_high),
    )
    low, high = (
        row['conditional_b_given_a_low'],
        row['conditional_b_given_a_high'],
    )
    _CHECK.assertIsInstance(low, float)
    _CHECK.assertIsInstance(high, float)
    # Cast only after the explicit runtime class checks above.
    _CHECK.assertTrue(cast(float, low) < 0.5 < cast(float, high))
    reverse = binomtest(100, 300).proportion_ci(method='wilson')
    _CHECK.assertEqual(
        row['conditional_a_given_b_low'],
        SCALAR_APPROX(reverse.low),
    )
    _CHECK.assertEqual(
        row['conditional_a_given_b_high'],
        SCALAR_APPROX(reverse.high),
    )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (event_meta is an instance of dict; and
#   cast(Mapping[object, object], event_meta)['n_samples'] equals 1000).
@deal.pre(
    _DEAL_POLICY_02.conditional_interval_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, random,
#   global, import, syscall.
@deal.has('network', 'read', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_conditional_intervals_include_zero_and_full_success(
    event_meta: dict[str, str | int | float],
) -> None:
    """Check Wilson intervals at both nonempty conditioning endpoints."""
    # Zero and full successes with a nonempty conditioning denominator
    # must differ from an undefined conditional with no selected trials.
    no_overlap = statistics.event_result(event_meta, (800, 100, 100, 0))
    full_selection = statistics.event_result(event_meta, (900, 0, 0, 100))
    for direction in ('conditional_b_given_a', 'conditional_a_given_b'):
        _CHECK.assertTrue(
            no_overlap[direction] == no_overlap[direction + '_low'] == 0,
        )
        upper = no_overlap[direction + '_high']
        _CHECK.assertTrue(isinstance(upper, float) and upper > 0)
        _CHECK.assertTrue(
            full_selection[direction]
            == full_selection[direction + '_high']
            == 1,
        )
        lower = full_selection[direction + '_low']
        _CHECK.assertTrue(isinstance(lower, float) and lower < 1)


# Typed predicates for test_event_partition_corruption_is_rejected;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.mark.parametrize(
    'counts',
    [
        (600, 100, 200, 99),
        (600, 100, 200, 101),
        (600, -1, 301, 100),
        (600, 100, 200, True),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (counts is an instance of tuple; and the number of
#   items in counts equals 4).
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.event_partition_pre)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_event_partition_corruption_is_rejected(
    event_meta: dict[str, str | int | float],
    counts: tuple[int, int, int, int],
) -> None:
    """Require nonnegative integer cells partitioning the sample exactly.

    Cells must be integer nonnegative counts partitioning the sample
    exactly.
    """
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.event_result(event_meta, counts)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (event_meta is an instance of dict; and
#   event_meta['n_samples'] has the exact built-in integer type; and
#   event_meta['n_samples'] is at least 2).
@deal.pre(
    _DEAL_POLICY_02.zero_event_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_zero_events_retain_upper_uncertainty_and_undefined_conditionals(
    event_meta: dict[str, str | int | float],
) -> None:
    """No observed joint event does not imply zero theoretical probability."""
    row = statistics.event_result(event_meta, (1000, 0, 0, 0))
    # NumPy integer reductions must conserve exactly the same event cells
    # as Python integers, including an unsigned count.
    _CHECK.assertEqual(
        statistics.event_result(
            event_meta,
            (np.uint64(1000), np.int64(0), np.int64(0), np.int64(0)),
        ),
        row,
    )
    # At the binary64 integer-precision boundary, mixed NumPy signed and
    # unsigned scalars can conceal one excess observation in a rounded sum.
    # This invalid partition must fail before any SciPy interval evaluation.
    huge_meta = dict(event_meta, n_samples=2**53)
    with pytest.raises(ValueError, match='integer partition'):
        statistics.event_result(
            huge_meta, (np.uint64(2**53), np.int64(1), 0, 0),
        )
    # An event replicate relabeled with a distinct ID still uses the same
    # seed; reject before pooling its counts a second time.
    duplicate_stream = dict(row, replicate=1)
    with pytest.raises(ValueError, match='duplicate stream seeds'):
        statistics.pool_rows(TOWERS, [row, duplicate_stream])
    _CHECK.assertEqual(row['joint'], 0.0)
    joint_high, exact_high = row['joint_high'], row['exact_joint_high']
    if not (isinstance(joint_high, float) and joint_high > 0.0):
        raise AssertionError
    _CHECK.assertEqual(row['exact_joint_low'], 0.0)
    if not (isinstance(exact_high, float) and exact_high > 0.0):
        raise AssertionError
    _CHECK.assertTrue(row['conditional_b_given_a'] is None)
    _CHECK.assertTrue(row['conditional_a_given_b'] is None)
    _CHECK.assertTrue(row['phi'] is None)
    for direction in ('conditional_b_given_a', 'conditional_a_given_b'):
        _CHECK.assertTrue(row[direction + '_low'] is None)
        _CHECK.assertTrue(row[direction + '_high'] is None)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (moment_meta is an instance of dict; and
#   cast(Mapping[object, object], moment_meta)['n_samples'] equals 3).
@deal.pre(
    _DEAL_POLICY_02.moment_pool_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_nested_hoeflin_tail_counts_and_observation_domains_are_enforced(
    moment_meta: dict[str, str | int | float],
) -> None:
    """Check normalized moment metadata and exact nested tail counts."""
    # Exact integer bounds must not accept Boolean or overflowing unsigned
    # counts, while ordinary NumPy integral reductions remain admissible.
    expected = statistics.moment_result(
        moment_meta, 0.0, 1.0, counts=(2, 1, 0),
    )
    estimates = moment_estimates(
        MomentEstimateRequest(3, 0.0, 1.0, 0.0, (2, 1, 0), moment_meta),
    )
    _CHECK.assertEqual(len(estimates), 21)
    scale = moment_meta['theory_sd']
    _CHECK.assertIsInstance(scale, float)
    scale = cast(float, scale)
    for key, value in estimates.items():
        if key == 'observed_sd':
            _CHECK.assertEqual(expected[key], estimates['observed_sd'] * scale)
        else:
            _CHECK.assertEqual(expected[key], value)
    # Preserve the historical defaults and arbitrary JSON-compatible metadata.
    annotated_meta: dict[str, object] = dict(
        moment_meta, annotation={'source': 'synthetic'},
    )
    before = copy.deepcopy(annotated_meta)
    annotated = statistics.moment_result(annotated_meta, 0.0, 1.0)
    _CHECK.assertEqual(
        annotated,
        statistics.moment_result(annotated_meta, 0.0, 1.0, 0.0, (0, 0, 0)),
    )
    _CHECK.assertEqual(annotated['_meta'], before)
    _CHECK.assertEqual(annotated['annotation'], before['annotation'])
    _CHECK.assertEqual(annotated_meta, before)
    _CHECK.assertEqual(
        statistics.moment_result(
            moment_meta,
            0.0,
            1.0,
            counts=(np.int64(2), np.uint64(1), np.int64(0)),
        ),
        expected,
    )
    for counts in (
        (1, 2, 0),
        (2, 1, 2),
        (4, 0, 0),
        (True, 0, 0),
        (cast(object, np.uint64(np.iinfo(np.uint64).max)), 0, 0),
    ):
        with pytest.raises((ValueError, deal.PreContractError)):
            statistics.moment_result(moment_meta, 0.0, 1.0, counts=counts)
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.moment_result(dict(moment_meta, n_samples=1), 0.0, 1.0)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (moment_meta is an instance of dict; and
#   cast(Mapping[object, object], moment_meta)['n_samples'] equals 3).
@deal.pre(
    _DEAL_POLICY_02.moment_pool_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_moment_summary_rejects_invalid_scales_and_original_real_domains(
    moment_meta: dict[str, str | int | float],
) -> None:
    """Reject invalid model parameters and out-of-domain real values."""
    # Public summary identity and project-specific scales are independently
    # checked; do not silently coerce text or Boolean theoretical values.
    with pytest.raises((ValueError, deal.PreContractError)):
        statistics.moment_result(dict(moment_meta, project=TOWERS), 0.0, 1.0)
    for scale_field in ('theory_sd', 'theory_mse'):
        for invalid_scale in ('0.5', True, None, float('inf')):
            damaged_scale: dict[str, object] = dict(moment_meta)
            damaged_scale[scale_field] = invalid_scale
            with pytest.raises(ValueError):
                statistics.moment_result(damaged_scale, 0.0, 1.0)
    # Test the original real domain rather than merely its rounded image.
    tiny_negative = Fraction(-1, 10**400)
    _CHECK.assertEqual(float(tiny_negative), 0.0)
    with pytest.raises(ValueError, match='nonnegative'):
        moment_estimates(
            MomentEstimateRequest(
                3, 0.0, tiny_negative, 0.0, (0, 0, 0), moment_meta,
            ),
        )
    # Check both signed endpoints: rounding outside either endpoint must
    # not admit an observation. The closed interval admits exact endpoints.
    beyond_bound = Fraction(10**12) + Fraction(1, 10**20)
    for sign in (-1, 1):
        outside = sign * beyond_bound
        _CHECK.assertEqual(float(outside), sign * 1000000000000.0)
        with pytest.raises(ValueError, match='bounded real'):
            moment_estimates(
                MomentEstimateRequest(
                    3, outside, 1.0, 0.0, (0, 0, 0), moment_meta,
                ),
            )
        endpoint = Fraction(sign * 10**12)
        at_bound = moment_estimates(
            MomentEstimateRequest(
                3, endpoint, 1.0, 0.0, (0, 0, 0), moment_meta,
            ),
        )
        _CHECK.assertEqual(at_bound['mean'], sign * 1000000000000.0)
    # Boolean and text-valued estimates are not mathematical observations.
    for invalid in (True, '0.0', None, float('inf')):
        with pytest.raises(ValueError):
            moment_estimates(
                MomentEstimateRequest(
                    3, invalid, 1.0, 0.0, (0, 0, 0), moment_meta,
                ),
            )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (moment_meta is an instance of dict; and
#   cast(Mapping[object, object], moment_meta)['n_samples'] equals 3).
@deal.pre(
    _DEAL_POLICY_02.moment_pool_pre_03,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_sample_identifier_native_and_numpy_integral_domains(
    moment_meta: dict[str, str | int | float],
) -> None:
    """Preserve exact stream identifiers and reject invalid metadata."""
    # The statistical boundary accepts NumPy Integral inputs, unlike the
    # serialized report count boundary, and preserves large IDs exactly.
    metadata: dict[str, object] = dict(
        moment_meta,
        n_samples=np.uint64(3),
        replicate=np.int64(2),
        seed=np.uint64(2**53 + 1),
    )
    exact = sample_identifiers(metadata)
    _CHECK.assertEqual(exact, (3, 2, 2 ** 53 + 1))
    _CHECK.assertTrue(all(exact_python_int(value) for value in exact))
    for field, invalid in (
        ('n_samples', True),
        ('n_samples', 1.0),
        ('replicate', False),
        ('replicate', -1),
        ('seed', '11'),
        ('seed', -1),
    ):
        damaged = dict(metadata)
        damaged[field] = invalid
        with pytest.raises(ValueError):
            sample_identifiers(damaged)
        with pytest.raises(ValueError):
            statistics.moment_result(damaged, 0.0, 1.0)
    # Every required identifier must be present; an absent key is a
    # rejected domain, never an invented default or an accepted stream.
    for field in ('n_samples', 'replicate', 'seed'):
        missing = dict(metadata)
        del missing[field]
        with pytest.raises((ValueError, deal.PreContractError)):
            sample_identifiers(missing)


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: value is an instance of float.
@deal.pre(
    _DEAL_POLICY_02.nonfinite_display_pre_04,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_nonfinite_numbers_cannot_be_formatted_as_report_evidence(
    value: float,
) -> None:
    """Formatting must fail rather than conceal NaN or infinity in a table."""
    with pytest.raises((ValueError, deal.PreContractError)):
        assets.format_number(value)


# Typed predicates for
# test_csv_writer_preserves_numeric_rows_and_rejects_heterogeneous_schema;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# These independent projection checks require no temporary file or key fixture.
class DealPolicyProjection(NamedTuple):
    """Guard the public scalar and exact-count projection boundaries."""

    available: Callable[[], bool] = lambda: (
        callable(assets.numeric_fields) and callable(assets.count_fields)
    )


_DEAL_POLICY_PROJECTION: Final[DealPolicyProjection] = DealPolicyProjection()


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: The numeric and exact-count projection APIs are callable.
@deal.pre(_DEAL_POLICY_PROJECTION.available)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_count_and_numeric_projection_preserve_exact_domains() -> None:
    """Check ordered scalar projections without converting integer counts."""
    # Numeric calculations must not coerce an exact count into binary64,
    # confuse a Boolean with an integer, or discard the chosen field order.
    numeric_source: dict[str, object] = {
        'count': 2**53 + 1,
        'rate': 0.125,
        'label': 'case',
        'missing': None,
    }
    numeric_before = copy.deepcopy(numeric_source)
    selected = assets.numeric_fields(numeric_source, ('rate', 'count'))
    _CHECK.assertEqual(tuple(selected), ('rate', 'count'))
    _CHECK.assertEqual(selected['count'], 2 ** 53 + 1)
    if not exact_python_int(selected['count']):
        raise AssertionError
    _CHECK.assertEqual(selected['rate'], 0.125)
    _CHECK.assertIsNot(selected, numeric_source)
    _CHECK.assertEqual(numeric_source, numeric_before)
    # The count projection is stricter than the real-valued projection.
    # In particular, a representable float is not evidence of an exact count.
    count_source: dict[str, object] = {'count': 2**53 + 1, 'zero': 0}
    counts = assets.count_fields(count_source, ('zero', 'count'))
    _CHECK.assertEqual(tuple(counts), ('zero', 'count'))
    _CHECK.assertEqual(counts, {'zero': 0, 'count': 2 ** 53 + 1})
    _CHECK.assertIs(counts['count'], count_source['count'])
    _CHECK.assertIsNot(counts, count_source)
    _CHECK.assertEqual(
        assets.format_number(counts['count']),
        '$9007199254740993$',
    )
    for invalid_count in (0.5, 1.0, -1, True, '1', None, float('inf')):
        with pytest.raises((TypeError, ValueError, deal.PreContractError)):
            assets.count_fields({'count': invalid_count}, ('count',))
    for malformed in ('0.125', True, None, float('nan'), float('inf')):
        invalid_row = dict(numeric_source, rate=malformed)
        with pytest.raises((TypeError, deal.PreContractError)):
            assets.numeric_fields(invalid_row, ('rate',))
    for invalid_fields in ((), ('rate', 'rate'), ('absent',), ('_meta',)):
        with pytest.raises((KeyError, ValueError, deal.PreContractError)):
            assets.numeric_fields(numeric_source, invalid_fields)


@pytest.mark.parametrize('invalid_key', [1, None, ('column',)])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (tmp_path is an instance of Path; and tmp_path is an
#   existing directory).
@deal.pre(
    _DEAL_POLICY_TEST_DOMAINS.csv_schema_pre,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_csv_writer_preserves_numeric_rows_and_rejects_heterogeneous_schema(
    tmp_path: Path,
    invalid_key: int | None | tuple[str, ...],
) -> None:
    """Preserve scalar CSV rows and reject invalid keys or schemas.

    Preserve scalar CSV records and reject invalid keys or differing
    schemas.
    """
    destination = tmp_path.joinpath('numeric.csv')
    rows = [{'count': 0, 'rate': 0.0}, {'count': 3, 'rate': 0.125}]
    untouched = copy.deepcopy(rows)
    # The CSV projection must not mutate full JSON records or drop zero,
    # False, None, or the empty string merely because they are falsey.
    source = [
        {
            'count': 0,
            '_meta': {'seed': 42},
            'rate': 0.0,
            'flag': False,
            'missing': None,
            'label': '',
            'nested': [1, 2],
        },
        {'label': 'next', 'count': 3},
    ]
    original = copy.deepcopy(source)
    projected = assets.public_scalar_rows(source)
    _CHECK.assertTrue(
        projected == [
            {
                'count': 0, 'rate': 0.0, 'flag': False, 'missing': None,
                'label': '',
            },
            {'label': 'next', 'count': 3},
        ],
    )
    _CHECK.assertEqual(
        list(projected[0]),
        ['count', 'rate', 'flag', 'missing', 'label'],
    )
    _CHECK.assertTrue(
        projected is not source and projected[0] is not source[0],
    )
    _CHECK.assertEqual(source, original)
    _CHECK.assertEqual(assets.public_scalar_rows([]), [])
    _CHECK.assertEqual(assets.public_scalar_rows([{'_hidden': 1}]), [{}])
    # Parameterized negative cases exercise the runtime precondition, just
    # as the numeric domain tests do, without a statically invalid literal
    # call in the positive Deal lint inventory.
    with pytest.raises(deal.PreContractError):
        # Deliberately violate the static string-key interface to exercise
        # its runtime precondition. cast does not transform the invalid key.
        assets.public_scalar_rows(
            [{cast(str, invalid_key): 'not a CSV column name'}],
        )
    assets.write_csv(destination, rows)
    with destination.open(newline='', encoding='utf-8') as stream:
        observed = list(csv.DictReader(stream))
    if len(observed) != 2:
        raise AssertionError
    _CHECK.assertEqual(int(observed[1]['count']), 3)
    _CHECK.assertEqual(float(observed[1]['rate']), SCALAR_APPROX(0.125))
    _CHECK.assertEqual(rows, untouched)
    with pytest.raises((ValueError, deal.PreContractError)):
        assets.write_csv(
            tmp_path.joinpath('bad.csv'), [{'count': 1}, {'rate': 0.1}],
        )


@pytest.fixture(name='small_config')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(reference_inputs_intact)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['trials'] equals 2000).
@deal.post(_DEAL_POLICY_02.small_graph_post_04)
# Contract: On return: (result['chunk'] equals 500; and the number of items in
#   result['seeds'] equals 1).
@deal.post(_DEAL_POLICY_02.small_graph_post_05)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.closed_three_projects)
# Contract: Before call: _BLOCK_SOURCE_PATH is an existing file.
@deal.pre(_BLOCK_SOURCE_PATH.is_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(SIMULATION_SOURCE_PATH.is_file)
# Contract: Before call: _ASSET_SOURCE_PATH is an existing file.
@deal.pre(_ASSET_SOURCE_PATH.is_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.closed_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.closed_assets_write_assets_callable)
def _small_config_fixture() -> GraphConfig:
    """Retain multiple blocks while making the numerical smoke tests cheap."""
    return {'trials': 2000, 'chunk': 500, 'seeds': [20261114]}


@pytest.fixture(name='moment_rows')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: project belongs to {HOEFLIN, SEQUENTIAL}.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.moment_graph_project)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is an instance of tuple.
@deal.post(_DEAL_POLICY_TEST_DOMAINS.moment_graph_result)
# Contract: Input/output relation: the number of items in result equals 8 if
#   project == HOEFLIN else 24.
@deal.ensure(_DEAL_POLICY_TEST_DOMAINS.moment_graph_count)
# Contract: Input/output relation: for every row in result, row['n_samples']
#   equals small_config['trials'].
@deal.ensure(_DEAL_POLICY_TEST_DOMAINS_COLLECTION.moment_graph_samples)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def _moment_rows_fixture(
    small_config: GraphConfig,
    project: str,
) -> _MomentGraphRows:
    """Run both fixed-seed graphs and check independent numerical bounds."""
    builder = (
        simulate.graph_hoeflin
        if project == HOEFLIN
        else simulate.graph_sequential
    )
    # Independently reject a missing operation or an eager/non-array
    # return before real graph construction proceeds. These controls use
    # the actual production graph builder, not a mock of its validation.
    with (
        patch.object(simulate, '_NEW_GENERATOR', return_value=object()),
        pytest.raises(TypeError, match='must expose standard_normal'),
    ):
        builder(small_config)
    invalid_draw = Mock(return_value=object())
    with patch.object(
        simulate,
        '_NEW_GENERATOR',
        return_value=Mock(standard_normal=invalid_draw),
    ), pytest.raises(TypeError, match='must return public Array'):
        builder(small_config)
    _CHECK.assertEqual(invalid_draw.call_count, 2 if project == HOEFLIN else 3)
    # Dask's elementwise division must return an actual lazy Array, not
    # an eager or opaque placeholder that would fail later in reductions.
    with (
        patch.object(da, 'divide', return_value=object()),
        pytest.raises(TypeError, match='public Array objects'),
    ):
        builder(small_config)
    # An opaque result from the reduction operation must also fail during
    # construction, rather than resolve an invalid summary on a worker.
    with (
        patch.object(simulate, '_ARRAY_MEAN', return_value=object()),
        pytest.raises(
            TypeError,
            match='Dask reductions must return public Array objects',
        ),
    ):
        builder(small_config)
    first_graph = builder(small_config)
    if not (
        first_graph and all(
            isinstance(row, Delayed)
            for row in cast(Sequence[object], first_graph)
        )
    ):
        raise AssertionError
    # Resolve each graph once with the same scheduler and result order.
    # Callable's ellipsis describes Dask's variadic input convention;
    # the dynamic result values remain objects until checked below.
    execute = cast(
        Callable[..., object], partial(compute, scheduler='single-threaded'),
    )
    raw_resolved = execute(*first_graph)
    second = execute(*builder(small_config))
    if not (isinstance(raw_resolved, tuple) and isinstance(second, tuple)):
        raise AssertionError
    resolved = cast(tuple[object, ...], raw_resolved)
    _CHECK.assertEqual(resolved, second)
    if len(resolved) != (8 if project == HOEFLIN else 24):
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
    # The preceding complete key/container check justifies this schema
    # cast; numerical cells are checked individually before arithmetic.
    first = cast(tuple[dict[str, object], ...], resolved)
    for row in first:
        _CHECK.assertEqual(row['n_samples'], small_config['trials'])
        error, variance, theory = (
            row['mean_error_se'],
            row['variance'],
            row['theory_variance'],
        )
        _CHECK.assertIsInstance(error, float)
        _CHECK.assertIsInstance(variance, float)
        _CHECK.assertIsInstance(theory, float)
        _CHECK.assertGreater(cast(float, theory), 0)
        _CHECK.assertLess(abs(cast(float, error)), 8)
        # These broad fixed-seed smoke bounds detect missing square roots,
        # variance scaling mistakes and forgotten conditioned starting terms.
        _CHECK.assertTrue(
            0.65 < cast(float, variance) / cast(float, theory) < 1.35,
        )
    return first


@pytest.mark.parametrize('project', [HOEFLIN])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: project belongs to {HOEFLIN, SEQUENTIAL}.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.moment_report_project)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_hoeflin_graph_rows_render_correct_report_tables(
    small_config: GraphConfig,
    project: str,
    tmp_path: Path,
    moment_rows: _MomentGraphRows,
) -> None:
    """Check Hoeflin tables and malformed scalar or count rejection."""
    first = moment_rows
    pooled = assets.public_scalar_rows(
        statistics.pool_rows(project, list(first)),
    )
    replicas = assets.public_scalar_rows(list(first))
    before = copy.deepcopy((pooled, replicas, small_config))
    assets.write_hoeflin_tables(tmp_path, pooled, replicas, small_config)
    _CHECK.assertEqual(
        {path.name for path in tmp_path.iterdir()},
        {
            'moments.csv',
            'tails.csv',
            'moments.tex',
            'tails.tex',
            'rare.tex',
            'replicates.tex',
        },
    )
    _CHECK.assertEqual(
        tmp_path.joinpath('moments.csv').read_bytes(),
        tmp_path.joinpath('tails.csv').read_bytes(),
    )
    # The shared renderer must explicitly terminate its longtable
    # head/foot control words, without changing the generated cells.
    rendered = tmp_path.joinpath('moments.tex').read_text(
        encoding='utf-8',
    )
    _CHECK.assertIn('\\midrule\n\\endfirsthead%\n', rendered)
    _CHECK.assertIn('\\midrule\n\\endhead%\n', rendered)
    _CHECK.assertIn('\\bottomrule\n\\endfoot%\n', rendered)
    with tmp_path.joinpath('moments.csv').open(
        encoding='utf-8', newline='',
    ) as stream:
        records = list(csv.DictReader(stream))
    _CHECK.assertEqual(
        [int(row['n']) for row in records],
        [row['n'] for row in pooled],
    )
    _CHECK.assertIn(
        '\\input{simulation-data/rare.tex}',
        tmp_path.joinpath('tails.tex').read_text(encoding='utf-8'),
    )
    _CHECK.assertEqual((pooled, replicas, small_config), before)
    # A text-valued number cannot become a reported numerical observation.
    malformed = copy.deepcopy(pooled)
    malformed[0]['mean'] = '0.125'
    scratch = tmp_path.joinpath('invalid-hoeflin')
    scratch.mkdir()
    with pytest.raises((TypeError, deal.PreContractError)):
        assets.write_hoeflin_tables(
            scratch, malformed, replicas, small_config,
        )
    malformed = copy.deepcopy(pooled)
    malformed[0]['count2'] = 1.5
    scratch = tmp_path.joinpath('invalid-hoeflin-count')
    scratch.mkdir()
    with pytest.raises((TypeError, deal.PreContractError)):
        assets.write_hoeflin_tables(
            scratch, malformed, replicas, small_config,
        )
    _CHECK.assertEqual((pooled, replicas, small_config), before)


@pytest.mark.parametrize('project', [SEQUENTIAL])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: project belongs to {HOEFLIN, SEQUENTIAL}.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.moment_report_project)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_sequential_graph_rows_match_laws_and_render_tables(
    small_config: GraphConfig,
    project: str,
    tmp_path: Path,
    moment_rows: _MomentGraphRows,
) -> None:
    """Check sequential law identities, IQ scale and report assets."""
    first = moment_rows
    # Each finite or limiting case contributes its two tasks in the
    # original population/conditional order and with the original seed
    # offset. This also checks that extracting the task construction
    # cannot silently drop, duplicate or reorder a mode.
    _CHECK.assertEqual(
        [
            (
                row['r'],
                row['k'],
                row['mode'],
                row['replicate'],
                row['seed'],
            )
            for row in first
        ],
        [
            (
                r,
                k,
                mode + suffix,
                1,
                small_config['seeds'][0] + 2000 + 100 * r,
            )
            for r in (1, 2, 3)
            for k, suffix in ((1, ''), (2, ''), (10, ''), (0, '_limit'))
            for mode in ('population', 'conditional')
        ],
    )
    specific = next(
        row
        for row in first
        if (row['r'], row['k'], row['mode']) == (2, 10, 'conditional')
    )
    _CHECK.assertEqual(
        specific['theory_mean_iq'],
        SCALAR_APPROX(1675 / 12),
    )
    theory_sd = specific['theory_sd_iq']
    _CHECK.assertIsInstance(theory_sd, float)
    theory_sd = cast(float, theory_sd)
    _CHECK.assertEqual(theory_sd ** 2, SCALAR_APPROX(475 / 16))
    # Check the observed IQ scale using independent numerical operands.
    for row in first:
        mean, variance, se = row['mean'], row['variance'], row['mean_se']
        sd, low_sd, high_sd = (
            row['sd_iq'],
            row['sd_low_iq'],
            row['sd_high_iq'],
        )
        _CHECK.assertIsInstance(mean, float)
        _CHECK.assertIsInstance(variance, float)
        _CHECK.assertIsInstance(se, float)
        _CHECK.assertIsInstance(sd, float)
        _CHECK.assertIsInstance(low_sd, float)
        _CHECK.assertIsInstance(high_sd, float)
        _CHECK.assertEqual(
            row['mean_iq'], SCALAR_APPROX(100 + 15 * cast(float, mean)),
        )
        _CHECK.assertEqual(
            cast(float, sd) ** 2,
            SCALAR_APPROX(225 * cast(float, variance)),
        )
        _CHECK.assertEqual(
            row['mean_se_iq'], SCALAR_APPROX(15 * cast(float, se)),
        )
        _CHECK.assertTrue(
            cast(float, low_sd) <= cast(float, sd) <= cast(float, high_sd),
        )
    _CHECK.assertTrue(all(isinstance(row['mode'], str) for row in first))
    populations = [
        row
        for row in first
        if isinstance(row['mode'], str)
        and row['mode'].startswith('population')
    ]
    _CHECK.assertTrue(
        all(row['theory_mean_iq'] == 100.0 for row in populations),
    )
    # Render the real small Dask result into disposable test assets.
    # The complete pooled CSV retains all laws; each finite subset
    # contains only its specified history size and conditioning mode.
    pooled = assets.public_scalar_rows(
        statistics.pool_rows(project, list(first)),
    )
    replicas = assets.public_scalar_rows(list(first))
    before = copy.deepcopy((pooled, replicas, small_config))
    assets.write_sequential_tables(
        tmp_path, pooled, replicas, small_config,
    )
    expected = {
        'moments.csv',
        'means.tex',
        'population-means.tex',
        'sds.tex',
        'population-sds.tex',
        'limits.tex',
        'replicates.tex',
    }
    expected.update(
        f'{mode}-r{r}.csv'
        for mode in ('population', 'conditional')
        for r in (1, 2, 3)
    )
    _CHECK.assertEqual(
        {path.name for path in tmp_path.iterdir()},
        expected,
    )
    with tmp_path.joinpath('moments.csv').open(
        encoding='utf-8', newline='',
    ) as stream:
        _CHECK.assertEqual(len(list(csv.DictReader(stream))), len(pooled))
    for mode in ('population', 'conditional'):
        for r in (1, 2, 3):
            path = tmp_path.joinpath(f'{mode}-r{r}.csv')
            with path.open(encoding='utf-8', newline='') as stream:
                records = list(csv.DictReader(stream))
            _CHECK.assertEqual(
                len(records),
                sum(
                    (
                        row['mode'] == mode and row['r'] == r
                        for row in pooled
                    ),
                ),
            )
            _CHECK.assertTrue(
                all(
                    (
                        row['mode'] == mode and int(row['r']) == r
                        for row in records
                    ),
                ),
            )
    _CHECK.assertIn(
        '\\input{simulation-data/population-means.tex}',
        tmp_path.joinpath('means.tex').read_text(encoding='utf-8'),
    )
    _CHECK.assertEqual((pooled, replicas, small_config), before)
    # Unknown law tags must not silently vanish from the
    # finite/limit views.
    malformed = copy.deepcopy(pooled)
    malformed[0]['mode'] = 'unknown-law'
    scratch = tmp_path.joinpath('invalid-sequential')
    scratch.mkdir()
    with pytest.raises(ValueError, match='maintained law'):
        assets.write_sequential_tables(
            scratch, malformed, replicas, small_config,
        )
    _CHECK.assertEqual((pooled, replicas, small_config), before)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator3 = Callable[[GraphConfig], bool | str]
type _PolicyValidator4 = Callable[[list[dict[str, object]]], bool | str]
type _PolicyValidator5 = (
    Callable[[GraphConfig, list[dict[str, object]]], bool | str]
)


# Separate the actual Dask execution boundary from consumers of its resolved
# records. Pytest supplies the records to tests as a normal fixture argument;
# the static Deal evaluator need not approximate the lazy graph as an
# empty list.
# Typed predicates for towers_rows; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyTowersRows(NamedTuple):
    """Immutable named validators for towers rows."""

    pre_02: _PolicyValidator2 = lambda small_config: isinstance(
        small_config, dict,
    )
    pre_03: _PolicyValidator3 = lambda small_config: (
        {'trials', 'chunk', 'seeds'} <= small_config.keys()
    )
    pre_04: _PolicyValidator3 = lambda small_config: (
        small_config['trials'] == 2000
    )
    pre_05: _PolicyValidator3 = lambda small_config: (
        0 < small_config['chunk'] <= small_config['trials']
    )
    pre_06: _PolicyValidator3 = lambda small_config: (
        len(small_config['seeds']) == 1
    )
    pre_07: _PolicyValidator3 = lambda small_config: protected_history_intact()
    pre_08: _PolicyValidator3 = lambda small_config: reference_inputs_intact()
    post_09: _PolicyValidator2 = lambda result: (
        isinstance(result, list)
        and (
            not cast(Sequence[object], result)
            or len(cast(Sequence[object], result)) == 5
        )
    )


_DEAL_POLICY_09: Final[DealPolicyTowersRows] = DealPolicyTowersRows()


@dataclass(frozen=True, slots=True)
class DealPolicyTowersRowsCaseAndSeedIdentity:
    """Typed case and seed identity predicates."""

    post_10: Callable[[Sequence[object]], bool | str]
    post_11: _PolicyValidator4
    post_12: _PolicyValidator4
    ensure_13: _PolicyValidator5
    post_14: _PolicyValidator4
    ensure_15: _PolicyValidator5


_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY: Final[
    DealPolicyTowersRowsCaseAndSeedIdentity
] = DealPolicyTowersRowsCaseAndSeedIdentity(
    post_10=(lambda result: all(isinstance(row, dict) for row in result)),
    post_11=(
        lambda result: (
            not result
            or {row['case_index'] for row in result} == {1, 2, 3, 4, 5}
        )
    ),
    post_12=(lambda result: all(row['project'] == TOWERS for row in result)),
    ensure_13=(
        lambda small_config, result: all(
            (row['n_samples'] == small_config['trials'] for row in result),
        )
    ),
    post_14=(lambda result: all(row['replicate'] == 1 for row in result)),
    ensure_15=(
        lambda small_config, result: all(
            (row['seed'] == small_config['seeds'][0] + 1000 for row in result),
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyTowersRowsCounts:
    """Typed counts predicates."""

    post_16: _PolicyValidator4
    post_17: _PolicyValidator4


_DEAL_POLICY_09_COUNTS: Final[DealPolicyTowersRowsCounts] = (
    DealPolicyTowersRowsCounts(
        post_16=(
            lambda result: all(
                (
                    exact_python_int(row[key])
                    for row in result
                    for key in ('neither', 'a_only', 'b_only', 'both')
                ),
            )
        ),
        post_17=(
            lambda result: all(
                (
                    sum(
                        (
                            value
                            for value in (
                                row['neither'],
                                row['a_only'],
                                row['b_only'],
                                row['both'],
                            )
                            if isinstance(value, int)
                        ),
                    )
                    == row['n_samples']
                    for row in result
                ),
            )
        ),
    )
)


@pytest.fixture(name='towers_rows')
# Contract: Before call: small_config is an instance of dict.
@deal.pre(_DEAL_POLICY_09.pre_02)
# Contract: Before call: {'trials', 'chunk', 'seeds'} is at most the keys of
#   small_config.
@deal.pre(_DEAL_POLICY_09.pre_03)
# Contract: Before call: small_config['trials'] equals 2000.
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Before call: small_config['chunk'] lies in (0,
#   small_config['trials']].
@deal.pre(_DEAL_POLICY_09.pre_05)
# Contract: Before call: the number of items in small_config['seeds'] equals 1.
@deal.pre(_DEAL_POLICY_09.pre_06)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_09.pre_07)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_09.pre_08)
# Deal's static evaluator treats the dynamically populated graph as [].
# The explicit runtime checks below reject empty or incomplete results
# unconditionally (including when Python assertions are disabled).
# Contract: On return: (result is an instance of list; and if result is truthy,
#   then the number of items in result equals 5).
@deal.post(_DEAL_POLICY_09.post_09)
# Contract: On return: for every row in result, row is an instance of dict.
@deal.post(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.post_10)
# Contract: On return: if result is truthy, then {row['case_index'] for row in
#   result} equals {1, 2, 3, 4, 5}.
@deal.post(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.post_11)
# Contract: On return: for every row in result, row['project'] equals TOWERS.
@deal.post(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.post_12)
# Contract: Input/output relation: for every row in result, row['n_samples']
#   equals small_config['trials'].
@deal.ensure(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.ensure_13)
# Contract: On return: for every row in result, row['replicate'] equals 1.
@deal.post(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.post_14)
# Contract: Input/output relation: for every row in result, row['seed'] equals
#   small_config['seeds'][0] + 1000.
@deal.ensure(_DEAL_POLICY_09_CASE_AND_SEED_IDENTITY.ensure_15)
# Separate exact integer representation from partition conservation.
# Contract: On return: for every row in result, then key in ('neither',
#   'a_only', 'b_only', 'both'), row[key] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_09_COUNTS.post_16)
# Contract: On return: for every row in result, the sum of (value for value in
#   (row['neither'], row['a_only'], row['b_only'], row['both']) if
#   isinstance(value, int)) equals row['n_samples'].
@deal.post(_DEAL_POLICY_09_COUNTS.post_17)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
def _towers_rows_fixture(small_config: GraphConfig) -> list[dict[str, object]]:
    """Resolve the five Towers reference-engine cases once for runtime tests.

    Execute the actual seeded Dask Array graph, retaining its shared lazy
    reference task and delayed statistical summaries. Validate the resolved
    records rather than manufacturing mock results or bypassing contracts.
    No published simulation files are written.
    """
    raw_reference: object = delayed(simulate.reference_data)(TOWERS)
    if not isinstance(raw_reference, Delayed):
        raise AssertionError
    reference = raw_reference
    graph = simulate.graph_towers(small_config, reference)
    _CHECK.assertEqual(len(graph), 5)
    _CHECK.assertTrue(
        all(
            isinstance(item, Delayed)
            for item in cast(Sequence[object], graph)
        ),
    )
    # Bind scheduler options first; the supported Dask call returns one
    # resolved collection for this one input. Check its dynamic value below.
    execute = cast(
        Callable[[list[Delayed]], object],
        partial(compute, scheduler='single-threaded'),
    )
    resolved = execute(graph)
    if not isinstance(resolved, tuple):
        raise ValueError('Dask must return a tuple of resolved collections')
    (rows,) = cast(tuple[object, ...], resolved)
    if not isinstance(rows, list):
        raise ValueError(
            'Towers computation must resolve exactly five records',
        )
    records = cast(list[object], rows)
    if len(records) != 5:
        raise ValueError(
            'Towers computation must resolve exactly five records',
        )
    for item in records:
        if not isinstance(item, dict):
            raise ValueError('Towers computation returned a non-record value')
        if not all(
            isinstance(key, str) for key in cast(Mapping[object, object], item)
        ):
            raise ValueError(
                'Towers computation returned a non-string record key',
            )
    # Every concrete dictionary and key was inspected, so retain the
    # original list with the checked key/container schema.
    checked = cast(list[dict[str, object]], records)
    if {row['case_index'] for row in checked} != {1, 2, 3, 4, 5}:
        raise ValueError(
            'Towers computation returned incorrect case identities',
        )
    return checked


# Typed predicates for
# test_small_towers_graph_counts_every_pair_once_in_all_five_cases;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (small_config is an instance of dict; and
#   cast(Mapping[object, object], small_config)['trials'] equals 2000).
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.towers_graph_config)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_towers_graph_rejects_malformed_lazy_projection(
    small_config: GraphConfig,
) -> None:
    """Reject malformed labels before computing any lazy Towers task."""
    # Supply real lazy cutoffs and a single malformed label projection.
    # A wrong metadata node must fail during graph construction, before
    # execution or a summary graph can conceal the malformed dependency.
    reference = delayed(simulate.reference_data)(TOWERS)
    if not isinstance(reference, Delayed):
        raise AssertionError
    select = delayed(getitem, pure=True)
    cases = select(reference, 'cases')
    case = select(cases, 0)
    projections = [
        select(case, key)
        for key in (
            'case_index',
            'label',
            'p_a',
            'p_b',
            'theory_joint',
            'cutoff_a',
            'cutoff_b',
        )
    ]
    projections[1] = object()
    broken_select = Mock(
        side_effect=[
            cases,
            case,
            select(case, 'cutoff_a'),
            select(case, 'cutoff_b'),
            *projections,
        ],
    )
    with (
        patch.object(simulate, 'delayed', return_value=broken_select),
        pytest.raises(
            TypeError, match='case projections must be Delayed',
        ),
    ):
        simulate.graph_towers(small_config, reference)
    _CHECK.assertEqual(broken_select.call_count, 11)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (small_config is an instance of dict; and
#   cast(Mapping[object, object], small_config)['trials'] equals 2000).
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.towers_count_config)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_small_towers_graph_counts_every_pair_once_in_all_five_cases(
    small_config: GraphConfig,
    towers_rows: list[dict[str, object]],
) -> None:
    """Check exact event-cell conservation and independent interval bounds."""
    rows = towers_rows
    _CHECK.assertEqual({row['case_index'] for row in rows}, {1, 2, 3, 4, 5})
    _CHECK.assertEqual(len(rows), 5)
    for row in rows:
        # Independently validate exact integer cells before arithmetic;
        # do not reuse the production count projection in this oracle.
        cells: dict[str, int] = {}
        for key in ('neither', 'a_only', 'b_only', 'both'):
            cell = row[key]
            if not exact_python_int(cell):
                raise AssertionError
            cells[key] = cell
        _CHECK.assertEqual(sum(cells.values()), small_config['trials'])
        _CHECK.assertEqual(row['marginal_a'], cells['a_only'] + cells['both'])
        _CHECK.assertEqual(row['marginal_b'], cells['b_only'] + cells['both'])
        _CHECK.assertEqual(
            row['union_count'], small_config['trials'] - cells['neither'],
        )
        low, joint, high = row['joint_low'], row['joint'], row['joint_high']
        if not (
            isinstance(low, float)
            and isinstance(joint, float)
            and isinstance(high, float)
        ):
            raise AssertionError
        _CHECK.assertTrue(low <= joint <= high)
    calibrated = next(row for row in rows if row['case_index'] == 5)
    _CHECK.assertEqual(
        calibrated['theory_union'],
        SCALAR_APPROX(0.02, abs=1e-12),
    )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (small_config is an instance of dict; and
#   cast(Mapping[object, object], small_config)['trials'] equals 2000).
@deal.pre(
    _DEAL_POLICY_TEST_DOMAINS.towers_pairs_pre,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_towers_publication_matches_exact_event_assets(
    small_config: GraphConfig,
    tmp_path: Path,
    towers_rows: list[dict[str, object]],
) -> None:
    """Compare full publication with individually generated event tables."""
    rows = towers_rows
    # Fixture records are fully resolved before applying the real pool.
    pooled = assets.public_scalar_rows(statistics.pool_rows(TOWERS, rows))
    replicas = assets.public_scalar_rows(rows)
    _CHECK.assertTrue(len(pooled) == len(replicas) == 5)
    before = copy.deepcopy((pooled, replicas))
    selected, rare, minimum, maximum = assets.write_towers_tables(
        tmp_path, pooled, replicas,
    )
    _CHECK.assertEqual(
        selected['theory_union'],
        SCALAR_APPROX(0.02, abs=1e-12),
    )
    _CHECK.assertEqual(rare['label'], 'Rare')
    # Narrow count cells by independent runtime inspection in this oracle.
    rare_counts: list[int] = []
    # Scalar-projected records have a narrower value type than raw rows.
    for replica in replicas:
        if replica['label'] == 'Rare':
            count = replica['both']
            if not exact_python_int(count):
                raise AssertionError
            rare_counts.append(count)
    _CHECK.assertEqual(
        (minimum, maximum),
        (min(rare_counts), max(rare_counts)),
    )
    _CHECK.assertEqual(
        {path.name for path in tmp_path.iterdir()},
        {
            'events.csv',
            'events.tex',
            'joint.tex',
            'union.tex',
            'conditionals.tex',
            'reverse-conditionals.tex',
            'replicates.tex',
            'calibration.tex',
            'phi.tex',
            'rare-event.tex',
        },
    )
    with tmp_path.joinpath('events.csv').open(
        encoding='utf-8', newline='',
    ) as stream:
        records = list(csv.DictReader(stream))
    _CHECK.assertEqual(
        [row['label'] for row in records],
        [row['label'] for row in pooled],
    )
    _CHECK.assertEqual(
        [int(row['both']) for row in records],
        [row['both'] for row in pooled],
    )
    _CHECK.assertIn(
        '\\input{simulation-data/reverse-conditionals.tex}',
        tmp_path.joinpath('conditionals.tex').read_text(encoding='utf-8'),
    )
    _CHECK.assertEqual((pooled, replicas), before)

    # Exercise the complete publication branch as well as its table helper.
    # Retain the same resolved records and compare the actual generated
    # tables, rare-event denominator text, and count macros. The temporary
    # root prevents any changes to the recorded production campaign.
    publication_root = tmp_path.joinpath('publication')
    data: assets.AssetData = {
        'pooled': statistics.pool_rows(TOWERS, rows),
        'replicates': rows,
        'config': {
            'trials': small_config['trials'],
            'replicates': 1,
            'chunk': small_config['chunk'],
        },
    }
    data_before = copy.deepcopy(data)
    with pytest.MonkeyPatch.context() as patch_root:
        patch_root.setattr(assets, 'ROOT', publication_root)
        manifest = assets.write_assets(TOWERS, data)
    directory = publication_root.joinpath(
        'analyses', TOWERS, 'simulation-data',
    )
    _CHECK.assertEqual(Path(manifest['directory']), directory)
    _CHECK.assertEqual(manifest['project'], TOWERS)
    _CHECK.assertTrue(manifest['n_rows'] == manifest['n_replicates'] == 5)
    for name in (
        'events.csv',
        'events.tex',
        'joint.tex',
        'union.tex',
        'conditionals.tex',
        'reverse-conditionals.tex',
        'replicates.tex',
        'calibration.tex',
        'phi.tex',
        'rare-event.tex',
    ):
        _CHECK.assertEqual(
            directory.joinpath(name).read_bytes(),
            tmp_path.joinpath(name).read_bytes(),
            name,
        )
    discussion = directory.joinpath('results-discussion.tex').read_text(
        encoding='utf-8',
    )
    _CHECK.assertTrue(
        f"For Rare, {rare['both']} joint passes occur among "
        f"{rare['marginal_a']}"
        in discussion,
    )
    macros = directory.joinpath('macros.tex').read_text(encoding='utf-8')
    _CHECK.assertIn('\\newcommand{\\SimRareMin}{' + str(minimum) + '}', macros)
    _CHECK.assertIn('\\newcommand{\\SimRareMax}{' + str(maximum) + '}', macros)
    _CHECK.assertEqual(data, data_before)
    _CHECK.assertEqual(assets.ROOT, ROOT)

    # A numeric case label must not be stringified into a new report rule.
    malformed = copy.deepcopy(pooled)
    malformed[0]['label'] = 123
    scratch = tmp_path.joinpath('invalid-towers')
    scratch.mkdir()
    with pytest.raises(TypeError, match='nonempty strings'):
        assets.write_towers_tables(scratch, malformed, replicas)
    _CHECK.assertEqual((pooled, replicas), before)


# Typed predicates for
# test_invalid_dask_simulation_domains_are_rejected; input and result
# types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.mark.parametrize(
    'change', [{'trials': 1}, {'chunk': 0}, {'seeds': [1, 1]}],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: (change is an instance of dict; and the number of
#   items in change equals 1).
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.invalid_domains_pre)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   random, global, import, syscall.
@deal.has('network', 'read', 'write', 'random', 'global', 'import', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_invalid_dask_simulation_domains_are_rejected(
    small_config: GraphConfig,
    change: GraphConfigOverride,
) -> None:
    """A replicate needs two observations, valid chunks and distinct seeds."""
    # Preserve all required keys while overriding only the selected field.
    damaged: GraphConfig = {
        'trials': change.get('trials', small_config['trials']),
        'chunk': change.get('chunk', small_config['chunk']),
        'seeds': change.get('seeds', small_config['seeds']),
    }
    with pytest.raises((ValueError, deal.PreContractError)):
        simulate.graph_hoeflin(damaged)


# Typed predicates for
# test_pool_rejects_individual_corruption_even_if_aggregate_counts_cancel;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.mark.parametrize('project', [HOEFLIN, TOWERS])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: project belongs to {HOEFLIN, TOWERS}.
@deal.pre(
    _DEAL_POLICY_TEST_DOMAINS.pooled_corruption_pre,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: the number of items in {HOEFLIN, TOWERS, SEQUENTIAL}
#   equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_distinct_projects)
# Contract: Before call: ROOT.joinpath('reporting', 'block_simulations.py') is
#   an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_block_simulations_py_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_simulate_py_file)
# Contract: Before call: ROOT.joinpath('reporting', 'assets.py') is an existing
#   file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_assets_py_file)
# Contract: Before call: statistics.moment_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_moment_result_callable)
# Contract: Before call: statistics.event_result is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_event_result_callable)
# Contract: Before call: statistics.pool_rows is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_statistics_pool_rows_callable)
# Contract: Before call: assets.write_assets is callable.
@deal.pre(_DEAL_POLICY_01.guard_pre_assets_write_assets_callable)
def test_pool_rejects_individual_corruption_even_if_aggregate_counts_cancel(
    moment_meta: dict[str, str | int | float],
    event_meta: dict[str, str | int | float],
    project: str,
) -> None:
    """Reject invalid individual replicates despite valid-looking totals."""
    if project == TOWERS:
        first = statistics.event_result(event_meta, (600, 100, 200, 100))
        second = statistics.event_result(
            dict(event_meta, replicate=1, seed=17), (600, 100, 200, 100),
        )
        # The two damaged cell totals still sum to the pooled sample size.
        first_count, second_count = first['neither'], second['neither']
        if not (
            exact_python_int(first_count) and exact_python_int(second_count)
        ):
            raise AssertionError
        first['neither'] = first_count - 1
        second['neither'] = second_count + 1
    else:
        first = statistics.moment_result(moment_meta, 0.0, 1.0)
        second = statistics.moment_result(
            dict(moment_meta, replicate=1, seed=17), 0.0, 1.0,
        )
        # The pooled counts satisfy count2 >= count3, but the first row
        # does not.
        first['count3'] = 1
        second['count2'] = 1
        # Mixed signed/unsigned comparisons can round at the binary64
        # integer precision boundary. The invalid nesting must be detected
        # before any interval routine receives the enormous sample size.
        huge = dict(
            first,
            n_samples=2**53 + 1,
            count2=np.uint64(2**53),
            count3=np.int64(2**53 + 1),
            count_rare=0,
        )
        with pytest.raises(ValueError, match='invalid nested event counts'):
            statistics.pool_rows(project, [huge])
        # The pooling boundary consumes canonical published moment cells.
        # It must not reinterpret a malformed scalar or metadata container.
        with pytest.raises(ValueError, match='invalid moment summaries'):
            statistics.pool_rows(project, [dict(first, mean=Fraction(1, 3))])
    with pytest.raises(ValueError, match='metadata must be a dictionary'):
        statistics.pool_rows(project, [dict(first, _meta='not metadata')])
    with pytest.raises(ValueError):
        statistics.pool_rows(project, [first, second])


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator6 = Callable[[Path, pytest.MonkeyPatch], bool | str]
type _PolicyValidator7 = Callable[[Path, pytest.MonkeyPatch, None], bool | str]


type _RetainedPost = Callable[[assets.AssetData], bool]


class DealPolicyReadRetainedAssets(NamedTuple):
    """Verify the independent retained JSON schema before report generation."""

    path: Callable[[object], bool]
    directory: Callable[[Path], bool]
    exists: Callable[[Path], bool]
    mapping: Callable[[object], bool]
    fields: _RetainedPost
    pooled: _RetainedPost
    replicas: _RetainedPost
    pooled_schema: _RetainedPost
    replicas_schema: _RetainedPost
    config: _RetainedPost
    optional_sources: _RetainedPost
    history: _RetainedPost
    reference: _RetainedPost


_DEAL_ARGS_READ_RETAINED: Final[
    tuple[
        Callable[[object], bool],
        Callable[[Path], bool],
        Callable[[Path], bool],
        Callable[[object], bool],
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
        _RetainedPost,
    ]
] = (
    # path
    lambda retained: isinstance(
        retained, Path,
    ),
    # directory
    lambda retained: retained.is_dir(),
    # exists
    lambda retained: retained.joinpath(
        'summary.json',
    ).is_file(),
    # mapping
    lambda result: isinstance(result, dict),
    # fields
    lambda result: (
        {'pooled', 'replicates', 'config'} <= result.keys()
    ),
    # pooled
    lambda result: bool(result['pooled']),
    # replicas
    lambda result: bool(result['replicates']),
    # pooled_schema
    lambda result: all(
        isinstance(cast(object, row), dict) for row in result['pooled']
    ),
    # replicas_schema
    lambda result: all(
        isinstance(cast(object, row), dict) for row in result['replicates']
    ),
    # config
    lambda result: isinstance(
        cast(object, result['config']), dict,
    ),
    # optional_sources
    lambda result: (
        'sources' not in result
        or all(
            isinstance(cast(object, source), dict)
            for source in result['sources']
        )
    ),
    # history
    lambda result: protected_history_intact(),
    # reference
    lambda result: reference_inputs_intact(),
)


_DEAL_POLICY_READ_RETAINED: Final[DealPolicyReadRetainedAssets] = (
    DealPolicyReadRetainedAssets(*_DEAL_ARGS_READ_RETAINED)
)


# Contract: Require a path representing the retained evidence directory.
@deal.pre(_DEAL_POLICY_READ_RETAINED.path)
# Contract: The retained evidence directory must exist.
@deal.pre(_DEAL_POLICY_READ_RETAINED.directory)
# Contract: Its original summary JSON file must exist.
@deal.pre(_DEAL_POLICY_READ_RETAINED.exists)
# Contract: Decode a mapping, not a replacement observation.
@deal.post(_DEAL_POLICY_READ_RETAINED.mapping)
# Contract: Preserve the required top-level schema.
@deal.post(_DEAL_POLICY_READ_RETAINED.fields)
# Contract: The recorded pooled evidence is nonempty.
@deal.post(_DEAL_POLICY_READ_RETAINED.pooled)
# Contract: The recorded replicate evidence is nonempty.
@deal.post(_DEAL_POLICY_READ_RETAINED.replicas)
# Contract: Each pooled row is a mapping.
@deal.post(_DEAL_POLICY_READ_RETAINED.pooled_schema)
# Contract: Each replicate row is a mapping.
@deal.post(_DEAL_POLICY_READ_RETAINED.replicas_schema)
# Contract: The original configuration remains a mapping.
@deal.post(_DEAL_POLICY_READ_RETAINED.config)
# Contract: Optional source provenance remains a list of mappings.
@deal.post(_DEAL_POLICY_READ_RETAINED.optional_sources)
# Contract: Historical evidence must not change during decoding.
@deal.post(_DEAL_POLICY_READ_RETAINED.history)
# Contract: Reference inputs must remain intact after decoding.
@deal.post(_DEAL_POLICY_READ_RETAINED.reference)
# Contract: Permit the original decode and assertion failures.
@deal.raises(
    AssertionError, OSError, KeyError, ValueError, TypeError, JSONDecodeError,
)
# Contract: The retained data reader never writes simulation evidence.
@deal.has('read', 'import', 'network')
def _read_retained_asset_data(retained: Path) -> assets.AssetData:
    """Read and independently check the retained summary without mutation."""
    # Check the decoded input schema before supplying it to the actual
    # writer. Preserve every original field, including optional metadata.
    raw: object = cast(
        object,
        json.loads(
            retained.joinpath('summary.json').read_text(encoding='utf-8'),
        ),
    )
    if not isinstance(raw, dict):
        raise AssertionError
    record = cast(dict[object, object], raw)
    _CHECK.assertTrue(all(isinstance(key, str) for key in record))
    for field in ('pooled', 'replicates'):
        group = record[field]
        if not isinstance(group, list):
            raise AssertionError
        elements = cast(list[object], group)
        for element in elements:
            _CHECK.assertIsInstance(element, dict)
            row_mapping = cast(dict[object, object], element)
            _CHECK.assertTrue(
                all(isinstance(key, str) for key in row_mapping),
            )
    configuration = record['config']
    _CHECK.assertIsInstance(configuration, dict)
    config_mapping = cast(dict[object, object], configuration)
    _CHECK.assertTrue(all(isinstance(key, str) for key in config_mapping))
    if 'sources' in record:
        sources = record['sources']
        _CHECK.assertIsInstance(sources, list)
        entries = cast(list[object], sources)
        for entry in entries:
            _CHECK.assertIsInstance(entry, dict)
            source_mapping = cast(dict[object, object], entry)
            _CHECK.assertTrue(
                all(
                    (
                        isinstance(key, str) and isinstance(value, str)
                        for key, value in source_mapping.items()
                    ),
                ),
            )
    if 'diagnostics_passed' in record:
        _CHECK.assertIsInstance(record['diagnostics_passed'], bool)
    if 'diagnostic_tail' in record:
        _CHECK.assertIsInstance(record['diagnostic_tail'], (int, float))
    # The preceding checks cover the outer AssetData schema and its
    # nested mapping keys. Writer contracts still validate numeric cells.
    return cast(assets.AssetData, record)


# Regression for the retained campaign: no new random draws are needed
# to verify that its generated report text agrees with its observed counts.
# Typed predicates for test_hoeflin_retained_rare_count_range; input and
# result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyTestHoeflinRetainedRareCountRange(NamedTuple):
    """Immutable named validators for the following callable boundary."""

    pre_01: Callable[[object, pytest.MonkeyPatch], bool | str] = (
        lambda tmp_path, monkeypatch: isinstance(tmp_path, Path)
    )
    pre_02: _PolicyValidator6 = lambda tmp_path, monkeypatch: tmp_path.is_dir()
    pre_03: _PolicyValidator6 = lambda tmp_path, monkeypatch: (
        not any(tmp_path.iterdir())
    )
    pre_04: _PolicyValidator6 = lambda tmp_path, monkeypatch: (
        not tmp_path.is_relative_to(ROOT)
    )
    pre_08: _PolicyValidator6 = lambda tmp_path, monkeypatch: ROOT.joinpath(
        'analyses',
        HOEFLIN,
        'simulation-data',
        'summary.json',
    ).is_file()
    pre_09: _PolicyValidator6 = lambda tmp_path, monkeypatch: ROOT.joinpath(
        'analyses',
        HOEFLIN,
        'simulation-data',
        'moments.csv',
    ).is_file()
    ensure_14: _PolicyValidator7 = lambda tmp_path, monkeypatch, result: (
        tmp_path.joinpath(
            'analyses',
            HOEFLIN,
            'simulation-data',
            'results-discussion.tex',
        ).is_file()
    )
    ensure_15: _PolicyValidator7 = lambda tmp_path, monkeypatch, result: (
        tmp_path.joinpath(
            'analyses',
            HOEFLIN,
            'simulation-data',
            'macros.tex',
        ).is_file()
    )


_DEAL_POLICY_10: Final[DealPolicyTestHoeflinRetainedRareCountRange] = (
    DealPolicyTestHoeflinRetainedRareCountRange()
)


# Contract: Before call: tmp_path is an instance of Path.
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: tmp_path is an existing directory.
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: Before call: it is not the case that at least one item in
#   tmp_path.iterdir() is truthy.
@deal.pre(_DEAL_POLICY_10.pre_03)
# Contract: Before call: it is not the case that tmp_path lies within ROOT.
@deal.pre(_DEAL_POLICY_10.pre_04)
# Contract: Before call: assets.ROOT equals ROOT.
@deal.pre(_DEAL_POLICY_01.guard_pre_asset_root_matches)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Before call: ROOT.joinpath('analyses', HOEFLIN, 'simulation-data',
#   'summary.json') is an existing file.
@deal.pre(_DEAL_POLICY_10.pre_08)
# Contract: Before call: ROOT.joinpath('analyses', HOEFLIN, 'simulation-data',
#   'moments.csv') is an existing file.
@deal.pre(_DEAL_POLICY_10.pre_09)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   global, import.
@deal.has('network', 'read', 'write', 'global', 'import')
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Input/output relation: tmp_path.joinpath('analyses', HOEFLIN,
#   'simulation-data', 'results-discussion.tex') is an existing file.
@deal.ensure(_DEAL_POLICY_10.ensure_14)
# Contract: Input/output relation: tmp_path.joinpath('analyses', HOEFLIN,
#   'simulation-data', 'macros.tex') is an existing file.
@deal.ensure(_DEAL_POLICY_10.ensure_15)
def test_hoeflin_retained_rare_count_range(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rebuild the Hoeflin narrative from its original recorded observations.

    Check the actual pooled counts independently against the retained CSV
    and JSON. Exercise the production writer in a disposable root without
    changing the campaign manifest, drawing new samples, or writing to the
    maintained evidence directory. Compare the corrected derived files
    byte-for-byte with the checked-in versions.
    """
    retained = ROOT.joinpath('analyses', HOEFLIN, 'simulation-data')
    data = _read_retained_asset_data(retained)
    with retained.joinpath('moments.csv').open(
        encoding='utf-8', newline='',
    ) as stream:
        counts = [
            (int(row['n']), int(row['count_rare']))
            for row in csv.DictReader(stream)
        ]
    _CHECK.assertEqual(len(counts), 8)
    _CHECK.assertEqual(
        counts,
        [(row['n'], row['count_rare']) for row in data['pooled']],
    )
    minimum = min(count for _, count in counts)
    maximum = max(count for _, count in counts)
    before = copy.deepcopy(data)
    monkeypatch.setattr(assets, 'ROOT', tmp_path)
    manifest = assets.write_assets(HOEFLIN, data)
    generated = tmp_path.joinpath('analyses', HOEFLIN, 'simulation-data')
    _CHECK.assertEqual(Path(manifest['directory']), generated)
    discussion = generated.joinpath('results-discussion.tex')
    macros = generated.joinpath('macros.tex')
    _CHECK.assertIn(
        f'ranges from {minimum} to {maximum} across the eight coupled sizes',
        discussion.read_text(encoding='utf-8'),
    )
    _CHECK.assertIn(
        '\\newcommand{\\SimRareMin}{' + str(minimum) + '}',
        macros.read_text(encoding='utf-8'),
    )
    _CHECK.assertIn(
        '\\newcommand{\\SimRareMax}{' + str(maximum) + '}',
        macros.read_text(encoding='utf-8'),
    )
    _CHECK.assertEqual(
        discussion.read_bytes(),
        retained.joinpath(discussion.name).read_bytes(),
    )
    _CHECK.assertEqual(
        macros.read_bytes(),
        retained.joinpath(macros.name).read_bytes(),
    )
    for name in (
        'moments.csv',
        'tails.csv',
        'moments.tex',
        'tails.tex',
        'rare.tex',
        'replicates.tex',
    ):
        _CHECK.assertEqual(
            generated.joinpath(name).read_bytes(),
            retained.joinpath(name).read_bytes(),
            name,
        )
    _CHECK.assertEqual(data, before)

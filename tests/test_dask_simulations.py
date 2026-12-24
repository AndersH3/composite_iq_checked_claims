"""Independently test Dask report moments, rates, and artifact boundaries.

Independent checks of Dask report moments, event rates and artifact
boundaries.

The fixtures use deliberately different replicate centres and denominators so
incorrect averaging or conditional-rate bookkeeping cannot pass by symmetry.
All files written by these tests are disposable scratch artifacts.  Published
reports and historical scientific evidence remain protected by explicit frames.
"""

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from operator import methodcaller
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast
from unittest import TestCase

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

from library.python.numeric import exact_python_int
from reporting import assets, statistics
from reporting.block_simulations import compute
from reporting.simulate import GraphConfig

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyDaskMetadataAndDomains',
    'DealPolicyDaskTestDomains',
    'DealPolicyDaskTestDomainsCollectionChecks',
    'DealPolicyMomentMeta',
    'GraphConfigOverride',
    'HOEFLIN',
    'SEQUENTIAL',
    'TOWERS',
    '_ASSET_SOURCE_PATH',
    '_BLOCK_SOURCE_PATH',
    '_CHECK',
    '_DEAL_POLICY_01',
    '_DEAL_POLICY_02',
    '_DEAL_POLICY_TEST_DOMAINS',
    '_DEAL_POLICY_TEST_DOMAINS_COLLECTION',
    '_MomentGraphRows',
    '_PolicyValidator2',
    '_TowersTableResult',
    '_event_meta_fixture',
    '_moment_meta_fixture',
    'test_moment_pool_matches_combined_sample_not_average_of_variances',
    'test_moment_pool_preserves_seed_order_and_legacy_record_schema',
    'test_pool_rejects_duplicate_or_incompatible_replicates',
]

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


HOEFLIN = 'hoeflin-ferguson'
TOWERS = 'towers-multiple-test-admissions'
SEQUENTIAL = 'sequential-conditional-means'


class _TowersTableResult(NamedTuple):
    """Name the four values returned by the independent table writer."""

    selected: assets.ScalarRow
    rare: assets.ScalarRow
    minimum: int
    maximum: int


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
    towers_publication_config: Callable[
        [object, Path, list[dict[str, object]], _TowersTableResult], bool,
    ] = lambda small_config, tmp_path, towers_rows, expected: (
        isinstance(small_config, dict)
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
    # Separate numerical-law verification from report publication.
    sequential_law_project: Callable[
        [GraphConfig, str, _MomentGraphRows], bool,
    ] = lambda small_config, project, moment_rows: project == SEQUENTIAL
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

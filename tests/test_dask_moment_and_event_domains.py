"""Check Dask moment, event, interval, and observation domains.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import copy
from collections.abc import Callable, Sequence
from fractions import Fraction
from functools import partial
from operator import methodcaller
from typing import cast

import deal
import numpy as np
import pytest
from conftest import (
    SCALAR_APPROX,
)
from dask.delayed import Delayed
from scipy.stats import binomtest
from test_dask_simulations import (
    _CHECK,
    _DEAL_POLICY_01,
    _DEAL_POLICY_02,
    _DEAL_POLICY_TEST_DOMAINS,
    HOEFLIN,
    TOWERS,
    _event_meta_fixture,
    _moment_meta_fixture,
)

from library.python.numeric import exact_python_int
from library.python.statistics import (
    MomentEstimateRequest,
    event_estimates,
    moment_estimates,
    sample_identifiers,
)
from library.python.statistics_schema import sequential_case_key
from reporting import statistics
from reporting.block_simulations import compute, delayed

# Imported fixture definitions are exposed for pytest discovery.
__all__ = ['_event_meta_fixture', '_moment_meta_fixture']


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

    # Independent case-key examples cover the shared input domain without
    # deriving expected values from a production predicate or constructor.
    case: dict[str, object] = {
        'r': np.uint64(2), 'k': np.int64(0), 'mode': 'conditional',
    }
    case_key = sequential_case_key(case, 'invalid test case')
    _CHECK.assertEqual(case_key, (2, 0, 'conditional'))
    _CHECK.assertTrue(exact_python_int(case_key[0]))
    _CHECK.assertTrue(exact_python_int(case_key[1]))
    for field, bad_case_value in (
        ('r', True), ('r', 0), ('r', 2.0), ('r', '2'),
        ('k', False), ('k', -1), ('k', 0.0), ('k', '0'),
        ('mode', ''), ('mode', None), ('mode', 1),
    ):
        with pytest.raises(ValueError, match='^invalid test case$'):
            sequential_case_key(
                dict(case, **{field: bad_case_value}), 'invalid test case',
            )
    for field in case:
        absent = {key: value for key, value in case.items() if key != field}
        with pytest.raises(ValueError, match='^invalid test case$'):
            sequential_case_key(absent, 'invalid test case')

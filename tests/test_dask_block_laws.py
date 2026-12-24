"""Compare block simulation rows and event finalization with independent laws.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

from collections.abc import Callable, Mapping
from functools import partial
from typing import Final, NamedTuple, cast

import deal
import pytest
from conftest import (
    SCALAR_APPROX,
    protected_history_intact,
    reference_inputs_intact,
)
from dask_reference_fixture import towers_reference_task
from test_dask_block_scale import (
    _CHECK,
    _DEAL_POLICY_01,
)

from reporting import block_simulations, simulate
from reporting.block_simulations import compute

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
    ref = towers_reference_task('towers-multiple-test-admissions')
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

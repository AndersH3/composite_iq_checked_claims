"""Verify Towers simulation and report event assets.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import copy
import csv
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from operator import getitem
from pathlib import Path
from typing import Final, NamedTuple, cast
from unittest.mock import Mock, patch

import deal
import pytest
from conftest import (
    ROOT,
    SCALAR_APPROX,
    protected_history_intact,
    reference_inputs_intact,
)
from dask.delayed import Delayed
from test_dask_report_moments import (
    _small_config_fixture,
)
from test_dask_simulations import (
    _CHECK,
    _DEAL_POLICY_01,
    _DEAL_POLICY_TEST_DOMAINS,
    TOWERS,
    _PolicyValidator2,
    _TowersTableResult,
)

from library.python.numeric import exact_python_int
from library.python.statistics_schema import EVENT_CASE_FIELDS
from reporting import assets, simulate, simulation_towers_array, statistics
from reporting.block_simulations import compute, delayed
from reporting.simulate import GraphConfig

# Imported fixture definitions are exposed for pytest discovery.
__all__ = ['_small_config_fixture']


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
    # Corrupt the label by name; do not depend on its positional index.
    projections = [
        object() if key == 'label' else select(case, key)
        for key in EVENT_CASE_FIELDS
    ]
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
        patch.object(
            simulation_towers_array, 'delayed', return_value=broken_select,
        ),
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
    _DEAL_POLICY_TEST_DOMAINS.towers_publication_config,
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
def _check_towers_full_publication(
    small_config: GraphConfig,
    tmp_path: Path,
    towers_rows: list[dict[str, object]],
    expected: _TowersTableResult,
) -> None:
    """Compare full report publication with individually generated assets."""
    # Exercise the complete publication branch as well as its table helper.
    # Retain the same resolved records and compare the actual generated
    # tables, rare-event denominator text, and count macros. The temporary
    # root prevents any changes to the recorded production campaign.
    publication_root = tmp_path.joinpath('publication')
    data: assets.AssetData = {
        'pooled': statistics.pool_rows(TOWERS, towers_rows),
        'replicates': towers_rows,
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
        f"For Rare, {expected.rare['both']} joint passes occur among "
        f"{expected.rare['marginal_a']}"
        in discussion,
    )
    macros = directory.joinpath('macros.tex').read_text(encoding='utf-8')
    _CHECK.assertIn(
        '\\newcommand{\\SimRareMin}{' + str(expected.minimum) + '}', macros,
    )
    _CHECK.assertIn(
        '\\newcommand{\\SimRareMax}{' + str(expected.maximum) + '}', macros,
    )
    _CHECK.assertEqual(data, data_before)
    _CHECK.assertEqual(assets.ROOT, ROOT)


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
    # Fixture records are fully resolved before applying the real pool.
    pooled = assets.public_scalar_rows(
        statistics.pool_rows(TOWERS, towers_rows),
    )
    replicas = assets.public_scalar_rows(towers_rows)
    _CHECK.assertTrue(len(pooled) == len(replicas) == 5)
    before = copy.deepcopy((pooled, replicas))
    expected = _TowersTableResult(
        *assets.write_towers_tables(tmp_path, pooled, replicas),
    )
    _CHECK.assertEqual(
        expected.selected['theory_union'],
        SCALAR_APPROX(0.02, abs=1e-12),
    )
    _CHECK.assertEqual(expected.rare['label'], 'Rare')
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
        (expected.minimum, expected.maximum),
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
    _check_towers_full_publication(
        small_config, tmp_path, towers_rows, expected,
    )

    # A numeric case label must not be stringified into a new report rule.
    malformed = copy.deepcopy(pooled)
    malformed[0]['label'] = 123
    scratch = tmp_path.joinpath('invalid-towers')
    scratch.mkdir()
    with pytest.raises(TypeError, match='nonempty strings'):
        assets.write_towers_tables(scratch, malformed, replicas)
    _CHECK.assertEqual((pooled, replicas), before)

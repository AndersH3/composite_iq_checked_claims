"""Verify report moment tables and numeric projections.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import copy
import csv
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple, cast
from unittest.mock import Mock, patch

import dask.array as da
import deal
import pytest
from conftest import (
    SCALAR_APPROX,
    SIMULATION_SOURCE_PATH,
    protected_history_intact,
    reference_inputs_intact,
)
from dask.delayed import Delayed
from test_dask_simulations import (
    _ASSET_SOURCE_PATH,
    _BLOCK_SOURCE_PATH,
    _CHECK,
    _DEAL_POLICY_01,
    _DEAL_POLICY_02,
    _DEAL_POLICY_TEST_DOMAINS,
    _DEAL_POLICY_TEST_DOMAINS_COLLECTION,
    HOEFLIN,
    SEQUENTIAL,
    _MomentGraphRows,
)

from library.python.numeric import exact_python_int
from reporting import assets, simulate, statistics
from reporting.block_simulations import compute
from reporting.simulate import GraphConfig

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyProjection',
    'HOEFLIN_EXPECTED_ASSETS',
    '_small_config_fixture',
    'test_count_and_numeric_projection_preserve_exact_domains',
    'test_csv_writer_preserves_numeric_rows_and_rejects_heterogeneous_schema',
    'test_hoeflin_graph_rows_render_correct_report_tables',
    'test_nonfinite_numbers_cannot_be_formatted_as_report_evidence',
    'test_sequential_graph_rows_match_laws',
    'test_sequential_report_tables_preserve_law_subsets',
]

# Expected independent report output inventory.
HOEFLIN_EXPECTED_ASSETS: Final = (
    'moments.csv',
    'tails.csv',
    'moments.tex',
    'tails.tex',
    'rare.tex',
    'replicates.tex',
)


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
        set(HOEFLIN_EXPECTED_ASSETS),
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
# Contract: Before call: project is the maintained sequential analysis.
@deal.pre(_DEAL_POLICY_TEST_DOMAINS.sequential_law_project)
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
def test_sequential_graph_rows_match_laws(
    small_config: GraphConfig,
    project: str,
    moment_rows: _MomentGraphRows,
) -> None:
    """Check sequential law identities and IQ scale independently."""
    first = moment_rows
    _CHECK.assertTrue(all(row['project'] == project for row in first))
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
def test_sequential_report_tables_preserve_law_subsets(
    small_config: GraphConfig,
    project: str,
    tmp_path: Path,
    moment_rows: _MomentGraphRows,
) -> None:
    """Check sequential report assets and reject unknown law tags."""
    # Render the real small Dask result into disposable test assets.
    # The complete pooled CSV retains all laws; each finite subset
    # contains only its specified history size and conditioning mode.
    pooled = assets.public_scalar_rows(
        statistics.pool_rows(project, list(moment_rows)),
    )
    replicas = assets.public_scalar_rows(list(moment_rows))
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

"""Check Dask corruption rejection and retained evidence.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import copy
import csv
import json
from collections.abc import Callable
from fractions import Fraction
from json import JSONDecodeError
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal
import numpy as np
import pytest
from conftest import (
    ROOT,
    protected_history_intact,
    reference_inputs_intact,
)
from test_dask_report_moments import (
    HOEFLIN_EXPECTED_ASSETS,
    _small_config_fixture,
)
from test_dask_simulations import (
    _CHECK,
    _DEAL_POLICY_01,
    _DEAL_POLICY_TEST_DOMAINS,
    HOEFLIN,
    TOWERS,
    GraphConfigOverride,
    _event_meta_fixture,
    _moment_meta_fixture,
)

from library.python.numeric import exact_python_int
from reporting import assets, simulate, statistics
from reporting.simulate import GraphConfig

# Imported fixture definitions are exposed for pytest discovery.
__all__ = [
    '_event_meta_fixture', '_moment_meta_fixture', '_small_config_fixture',
]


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
    for name in HOEFLIN_EXPECTED_ASSETS:
        _CHECK.assertEqual(
            generated.joinpath(name).read_bytes(),
            retained.joinpath(name).read_bytes(),
            name,
        )
    _CHECK.assertEqual(data, before)

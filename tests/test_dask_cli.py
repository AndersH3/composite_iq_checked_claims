"""Validate Dask command-line preflight and publication protection.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import csv
import hashlib
import json
import runpy
from collections.abc import Callable
from json import JSONDecodeError
from typing import Final, NamedTuple, cast
from unittest.mock import Mock, patch

import deal
import pytest
from conftest import (
    protected_history_intact,
    reference_inputs_intact,
)
from test_dask_block_scale import (
    _CHECK,
    _DEAL_POLICY_01,
)

from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
)
from reporting import simulate, simulation_block_graphs
from reporting.provenance import (
    CalledProcessError,
    SubprocessError,
    TimeoutExpired,
)

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyTestDryRunReportsScalingWithoutTouchingPublis2',
    'TINY_CLI_WORKLOAD',
    '_DEAL_POLICY_02',
    'test_cli_diagnostics_preflight_and_dry_run',
    'test_cli_rejects_invalid_tasks_and_optional_diagnostics',
    'test_dry_run_reports_scaling_without_touching_published_results',
]

# Independent tiny workload used for command-line and scheduler tests.
TINY_CLI_WORKLOAD: Final = (
    '--trials', '12', '--chunk', '6', '--replicates', '1',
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
    with (
        patch.object(simulate, 'delayed', new=invalid_task_factory),
        patch.object(
            simulation_block_graphs, 'delayed', new=invalid_task_factory,
        ),
    ):
        with pytest.raises(
            TypeError, match='reference graph must contain Delayed',
        ):
            simulate.main(
                [
                    '--plan',
                    *TINY_CLI_WORKLOAD,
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

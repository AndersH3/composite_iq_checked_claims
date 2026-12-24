"""Check distributed scheduler and diagnostic lifetime boundaries.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import csv
import json
from collections.abc import Callable
from json import JSONDecodeError
from typing import Final, NamedTuple, TypedDict, cast
from unittest.mock import MagicMock, Mock, patch

import deal
import pytest
from conftest import (
    protected_history_intact,
    reference_inputs_intact,
)
from dask.distributed import Future
from distributed import LocalCluster
from test_dask_block_scale import (
    _CHECK,
    _DEAL_POLICY_01,
)
from test_dask_cli import (
    _DEAL_POLICY_02,
    TINY_CLI_WORKLOAD,
)

from reporting import simulate
from reporting.provenance import (
    CalledProcessError,
    SubprocessError,
    TimeoutExpired,
)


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
        *TINY_CLI_WORKLOAD,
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

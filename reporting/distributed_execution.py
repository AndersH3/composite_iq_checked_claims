"""Optional synchronous Dask distributed execution for a single terminal.

Keep LocalCluster, Client and performance-report contexts properly nested.
This module is loaded only for distributed runs, not for local workers or
dry-run graph planning. Researcher/requester: Anders Hellström.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from functools import partial
from operator import methodcaller
from typing import Final, NamedTuple, cast

import deal
from dask import distributed as dask_distributed
from dask.delayed import Delayed
from distributed import LocalCluster as LocalClusterType

from library.python.numeric import exact_python_int
from reporting.simulation_arguments import SimulationArguments

type _Input = Callable[[SimulationArguments, Delayed, int], bool]


class DealPolicyDistributedExecution(NamedTuple):
    """Check the preflight campaign domain before allocating workers."""

    terminal: Callable[[SimulationArguments, object, int], bool] = (
        lambda args, terminal, seed_count: isinstance(terminal, Delayed)
    )
    scheduler: _Input = lambda args, terminal, seed_count: (
        args.scheduler == 'distributed'
    )
    workers: _Input = lambda args, terminal, seed_count: (
        1 <= args.workers <= 32
    )
    real_run: _Input = lambda args, terminal, seed_count: not args.plan
    trials: _Input = lambda args, terminal, seed_count: (
        2 <= args.trials <= 100_000_000
    )
    chunk: _Input = lambda args, terminal, seed_count: (
        1 <= args.chunk <= 2_000_000
    )
    blocks: _Input = lambda args, terminal, seed_count: (
        (args.trials + args.chunk - 1) // args.chunk <= 1024
    )
    engine: _Input = lambda args, terminal, seed_count: (
        args.engine in ('blocks', 'arrays')
    )
    array_limit: _Input = lambda args, terminal, seed_count: (
        args.engine != 'arrays' or args.trials <= 1_000_000
    )
    catalog_count: _Input = lambda args, terminal, seed_count: (
        exact_python_int(seed_count)
    )
    catalog_nonempty: _Input = lambda args, terminal, seed_count: (
        seed_count > 0
    )
    replicates: _Input = lambda args, terminal, seed_count: (
        1 <= args.replicates <= seed_count
    )
    memory: _Input = lambda args, terminal, seed_count: isinstance(
        cast(object, args.memory_limit), str,
    )
    dashboard: _Input = lambda args, terminal, seed_count: (
        args.dashboard_address is None
        or isinstance(cast(object, args.dashboard_address), str)
    )
    performance: _Input = lambda args, terminal, seed_count: (
        args.performance_report is None
        or isinstance(cast(object, args.performance_report), str)
    )


_DEAL_POLICY_DISTRIBUTED: Final[DealPolicyDistributedExecution] = (
    DealPolicyDistributedExecution()
)


# Contract: Execute exactly one Dask delayed terminal.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.terminal)
# Contract: Use only the distributed scheduler backend here.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.scheduler)
# Contract: The requested worker count lies in the preflight resource range.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.workers)
# Contract: A dry-run plan must not create a worker cluster.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.real_run)
# Contract: Preserve the preflight trial-count bounds.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.trials)
# Contract: Preserve the accepted block-size bounds.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.chunk)
# Contract: Limit blocks per replicate to the original task budget.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.blocks)
# Contract: The graph uses a recognized sampling engine.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.engine)
# Contract: The array engine retains its tighter trial limit.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.array_limit)
# Contract: The catalog size is an exact Python integer.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.catalog_count)
# Contract: The actual seed catalog is nonempty.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.catalog_nonempty)
# Contract: Replicate count cannot exceed the actual catalog size.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.replicates)
# Contract: Memory limit is the original scheduler string.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.memory)
# Contract: Dashboard option remains None or a string.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.dashboard)
# Contract: Performance output option remains None or a string.
@deal.pre(_DEAL_POLICY_DISTRIBUTED.performance)
def execute_distributed(
    args: SimulationArguments, terminal: Delayed, seed_count: int,
) -> object:
    """Resolve one terminal before closing worker and diagnostic contexts.

    Keep arbitrary remote exceptions and result types for the calling
    scheduler guard. No new graph or nested Dask computation is created.
    """
    # Retain the catalog bound when runtime Deal checks are disabled.
    if not 1 <= args.replicates <= seed_count:
        raise ValueError('Replicate count exceeds the executed seed catalog')
    record: object = None
    # Dask reexports the public distributed constructor. Keep its
    # callable binding separate from the canonical runtime class so
    # substituting a factory cannot change what counts as a cluster.
    # Narrow the three unannotated external constructors to the
    # actual synchronous call signatures used by this CLI. Binding
    # options does not start workers or enter any context.
    # LocalCluster's documented dashboard_address accepts None
    # to disable the dashboard, despite the pinned inferred str
    # signature. Preserve None rather than substitute a port.
    cluster_handle = cast(
        Callable[..., object], dask_distributed.LocalCluster,
    )(
        n_workers=args.workers,
        threads_per_worker=1,
        processes=True,
        memory_limit=args.memory_limit,
        dashboard_address=args.dashboard_address,
    )
    # Keep the same lifetime nesting and wait for the terminal
    # result before closing diagnostics, client and cluster.
    if not isinstance(cluster_handle, LocalClusterType):
        raise TypeError(
            'Dask cluster factory must return a LocalCluster',
        )
    # The nominal check above establishes the actual cluster
    # context object. Its enter result is opaque until the second
    # nominal check; no asynchronous result is treated as a cluster.
    cluster_context = cast(
        AbstractContextManager[object], cluster_handle,
    )
    with cluster_context as cluster:
        if not isinstance(cluster, LocalClusterType):
            raise TypeError(
                'Dask cluster context must enter a LocalCluster',
            )
        # Bind the checked cluster to the public synchronous client factory.
        open_client: Callable[[], AbstractContextManager[object]] = partial(
            dask_distributed.Client, cluster,
        )
        with open_client() as client:
            diagnostic_context: AbstractContextManager[object]
            if args.performance_report:
                # Bind the documented filename on the untyped external
                # factory, then invoke the typed zero-argument
                # callable.
                # This retains the actual string-only branch and avoids
                # a direct untyped call in the strict Mypy scan.
                open_diagnostic: Callable[
                    [], AbstractContextManager[object],
                ] = partial(
                    dask_distributed.performance_report,
                    filename=args.performance_report,
                )
                diagnostic_context = open_diagnostic()
            else:
                diagnostic_context = nullcontext()
            with diagnostic_context:
                # Client.compute also supports collections and
                # asynchronous clients. This synchronous call has
                # exactly one Delayed input and must return one Future.
                # Validate the dynamic boundary before dereferencing;
                # never interpret a list or coroutine as a manifest.
                submit = cast(
                    Callable[[object], object],
                    methodcaller('compute', terminal),
                )
                future = submit(client)
                if not isinstance(future, dask_distributed.Future):
                    raise RuntimeError(
                        'Dask did not return a single distributed '
                        'Future',
                    )
                # The generic Future's payload is not yet a manifest.
                # The nominal guard establishes the receiver, while
                # the method adapter deliberately leaves its
                # result opaque.
                receive = cast(
                    Callable[[object], object], methodcaller('result'),
                )
                # The adapter keeps the generic payload type opaque.
                record = receive(cast(object, future))
    return record

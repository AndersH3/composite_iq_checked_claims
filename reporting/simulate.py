#!/usr/bin/env python3
"""Run the Dask simulation campaign with its public API and CLI.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import argparse
import importlib.metadata
import json
import os
import sys
import time
from collections.abc import (
    Callable,
    Mapping,
)
from dataclasses import dataclass
from functools import partial
from importlib import import_module
from pathlib import Path
from typing import (
    Final,
    NamedTuple,
    TypedDict,
    cast,
)

import deal
from dask.delayed import Delayed
from dask.highlevelgraph import HighLevelGraph
from dask.multiprocessing import RemoteException

# Preserve direct script execution without changing the package entry point.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[1])
_ORIGINAL_IMPORT_PATH = sys.path.copy()
try:
    if sys.path[:1] != [_REPOSITORY_PATH]:
        sys.path.insert(0, _REPOSITORY_PATH)
    from library.python.numeric import (
        RANDOM_SEED_PATH,
        exact_python_int,
        valid_seed_values,
    )
    from reporting.block_simulations import (
        COUNTS,
        ReferenceCase,
        ReferenceData,
    )
    from reporting.simulation_arguments import (
        _DEAL_POLICY_COMMAND_ARGUMENTS,
    )
    from reporting.simulation_arguments import (
        SimulationArguments as _SimulationArguments,
    )
    from reporting.simulation_block_graphs import (
        block_sizes,
        graph_hoeflin_blocks,
        graph_sequential_blocks,
        graph_towers_blocks,
    )
    from reporting.simulation_hoeflin_array import graph_hoeflin
    from reporting.simulation_model import (
        _SEED_CATALOG,
        DEFAULT_CHUNK,
        DEFAULT_REPLICATES,
        DEFAULT_TRIALS,
        HOEFLIN_MODEL_COEFFICIENTS,
        PROJECTS,
        ROOT,
        SEEDS,
        SEQUENTIAL_MODEL_COEFFICIENTS,
        STANDARDIZED_INITIAL_SCORE,
        ExecutionPlan,
        GraphConfig,
        HoeflinModelCoefficients,
        PlanConfig,
        SequentialCaseCoefficients,
        SequentialInitialCoefficients,
        SimulationConfig,
        SimulationPDF,
        SimulationRun,
        compute,
        delayed,
        execution_plan,
    )
    from reporting.simulation_publication import (
        analyze_and_write,
        build_report,
        finalize_run,
    )
    from reporting.simulation_reference import (
        _PolicyValidator2,
        checked_reference_joint,
        reference_data,
    )
    from reporting.simulation_sequential_array import graph_sequential
    from reporting.simulation_towers_array import graph_towers
except ImportError:
    # Restore the complete path if a transitive import failed.
    sys.path[:] = _ORIGINAL_IMPORT_PATH
    raise

# Stable public interface; the imported modules own implementation.
__all__ = [
    'COUNTS',
    'DEFAULT_CHUNK',
    'DEFAULT_REPLICATES',
    'DEFAULT_TRIALS',
    'ExecutionPlan',
    'GraphConfig',
    'HOEFLIN_MODEL_COEFFICIENTS',
    'HoeflinModelCoefficients',
    'PROJECTS',
    'PlanConfig',
    'ROOT',
    'ReferenceCase',
    'ReferenceData',
    'SEEDS',
    'SEQUENTIAL_MODEL_COEFFICIENTS',
    'STANDARDIZED_INITIAL_SCORE',
    'SequentialCaseCoefficients',
    'SequentialInitialCoefficients',
    'SimulationConfig',
    'SimulationPDF',
    'SimulationRun',
    'analyze_and_write',
    'block_sizes',
    'build_report',
    'checked_reference_joint',
    'compute',
    'delayed',
    'execution_plan',
    'finalize_run',
    'graph_hoeflin',
    'graph_hoeflin_blocks',
    'graph_sequential',
    'graph_sequential_blocks',
    'graph_towers',
    'graph_towers_blocks',
    'main',
    'reference_data',
]


# Typed predicates for main; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundMainPre:
    """Immutable named validators for R75Bound main pre."""

    post_03: Callable[[int], bool | str]
    post_07: Callable[[int], bool | str]
    post_09: Callable[[int], bool | str]


_DEAL_POLICY_18: Final[DealPolicyR75boundMainPre] = DealPolicyR75boundMainPre(
    post_03=(lambda result: result == 0),
    post_07=(
        lambda result: all(
            (
                ROOT.joinpath('analyses', project).is_dir()
                for project in PROJECTS
            ),
        )
    ),
    post_09=(lambda result: ROOT.is_dir()),
)


# Typed predicates for main; input and result types mirror its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundMainPre(TypedDict):
    """Exact bound pre argument record for main."""

    argv: list[str] | None


class _R75BoundMainEnsure(TypedDict):
    """Exact bound ensure argument record for main."""

    argv: list[str] | None
    result: int


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator25 = Callable[[_R75BoundMainPre], bool | str]


# Closed CLI frame checks remain independent of the supplied argument list.
type _MainValidator1 = Callable[[_R75BoundMainPre], bool | str]


class DealPolicyMain(NamedTuple):
    """Guard CLI arguments and the three-project report infrastructure."""

    argv_length: _MainValidator1 = lambda _: (
        _['argv'] is None or len(_['argv']) <= 128
    )
    repository_exists: _PolicyValidator2 = lambda _: ROOT.is_dir()
    project_inventory: _PolicyValidator2 = lambda _: (
        isinstance(cast(object, PROJECTS), tuple) and len(PROJECTS) == 3
    )
    unique_projects: _PolicyValidator2 = lambda _: (
        len(set(PROJECTS)) == len(PROJECTS)
    )
    absolute_root: _PolicyValidator2 = lambda _: ROOT.is_absolute()


_DEAL_POLICY_20: Final[DealPolicyMain] = DealPolicyMain()


@dataclass(frozen=True, slots=True)
class DealPolicyMainCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    nonempty_arguments: _MainValidator1
    argument_length: _MainValidator1
    no_literal_nul: Callable[[_R75BoundMainEnsure], bool | str]
    no_whitespace_arguments: _PolicyValidator25
    string_arguments: _PolicyValidator25
    project_directories: _PolicyValidator2


_DEAL_POLICY_20_COLLECTION: Final[DealPolicyMainCollectionChecks] = (
    DealPolicyMainCollectionChecks(
        nonempty_arguments=(
            lambda _: _['argv'] is None or all(bool(arg) for arg in _['argv'])
        ),
        argument_length=(
            lambda _: (
                _['argv'] is None or all(len(arg) <= 4096 for arg in _['argv'])
            )
        ),
        no_literal_nul=(
            lambda _: (
                _['argv'] is None
                or all('\\x00' not in arg for arg in _['argv'])
            )
        ),
        no_whitespace_arguments=(
            lambda _: (
                _['argv'] is None
                or not any(arg.isspace() for arg in _['argv'])
            )
        ),
        string_arguments=(
            lambda _: (
                _['argv'] is None
                or all(isinstance(cast(object, arg), str) for arg in _['argv'])
            )
        ),
        project_directories=(
            lambda _: all(
                (
                    ROOT.joinpath('analyses', project).is_dir()
                    for project in PROJECTS
                ),
            )
        ),
    )
)


# The parser owns command-line conversion and bounds. Keep its policies
# separate from the graph and execution stages, so no scheduler is started
# during argument validation or the dry-run path.
_CampaignArgsEnsure = Callable[
    [list[str] | None, _SimulationArguments], bool | str,
]


class DealPolicyCampaignArguments(NamedTuple):
    """Validate parsed resource bounds and scheduler compatibility."""

    trials: _CampaignArgsEnsure = lambda argv, result: (
        2 <= result.trials <= 100_000_000
    )
    chunk: _CampaignArgsEnsure = lambda argv, result: (
        1 <= result.chunk <= 2_000_000
    )
    workers: _CampaignArgsEnsure = lambda argv, result: (
        1 <= result.workers <= 32
    )
    replicates: _CampaignArgsEnsure = lambda argv, result: (
        1 <= result.replicates <= len(SEEDS)
    )
    blocks: _CampaignArgsEnsure = lambda argv, result: (
        (result.trials + result.chunk - 1) // result.chunk <= 1024
    )
    engine: _CampaignArgsEnsure = lambda argv, result: (
        result.engine in ('blocks', 'arrays')
    )
    scheduler: _CampaignArgsEnsure = lambda argv, result: (
        result.scheduler
        in (
            'processes',
            'distributed',
            'single-threaded',
        )
    )
    array_limit: _CampaignArgsEnsure = lambda argv, result: (
        result.engine != 'arrays' or result.trials <= 1_000_000
    )
    distributed_flags: _CampaignArgsEnsure = lambda argv, result: (
        result.scheduler == 'distributed'
        or not (result.dashboard_address or result.performance_report)
    )


_DEAL_POLICY_CAMPAIGN_ARGS: Final[DealPolicyCampaignArguments] = (
    DealPolicyCampaignArguments()
)


# Contract: Before call: if bound args['argv'] is not identical to None, then
#   (bound args['argv'] is an instance of list; and for every arg in bound
#   args['argv'], (arg is an instance of str; and '\x00' does not belong to
#   arg)).
@deal.pre(_DEAL_POLICY_COMMAND_ARGUMENTS.argv_strings)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   the number of items in bound args['argv'] is at most 128.
@deal.pre(_DEAL_POLICY_20.argv_length)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], arg is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_20_COLLECTION.nonempty_arguments)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], the number of items in arg is at most
#   4096.
@deal.pre(_DEAL_POLICY_20_COLLECTION.argument_length)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   it is not the case that for at least one arg in bound args['argv'], arg
#   consists only of whitespace.
@deal.pre(_DEAL_POLICY_20_COLLECTION.no_whitespace_arguments)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], arg is an instance of str.
@deal.pre(_DEAL_POLICY_20_COLLECTION.string_arguments)
# Contract: Input/output relation: result.trials lies in [2, 100000000].
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.trials)
# Contract: Input/output relation: result.chunk lies in [1, 2000000].
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.chunk)
# Contract: Input/output relation: result.workers lies in [1, 32].
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.workers)
# Contract: Input/output relation: result.replicates lies in [1, the number of
#   items in SEEDS].
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.replicates)
# Contract: Input/output relation: (result.trials + result.chunk - 1) //
#   result.chunk is at most 1024.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.blocks)
# Contract: Input/output relation: result.engine belongs to ('blocks',
#   'arrays').
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.engine)
# Contract: Input/output relation: result.scheduler belongs to ('processes',
#   'distributed', 'single-threaded').
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.scheduler)
# Contract: Input/output relation: if result.engine equals 'arrays', then
#   result.trials is at most 1000000.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.array_limit)
# Contract: Input/output relation: if result.scheduler differs from
#   'distributed', then it is not the case that (result.dashboard_address is
#   truthy; or result.performance_report is truthy).
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.distributed_flags)
def _campaign_arguments(argv: list[str] | None) -> _SimulationArguments:
    """Parse and validate campaign options before constructing any graph.

    Preserve argparse defaults, ordering, and the original diagnostic import
    check. Invalid options exit through parser.error; help exits normally.
    Do not attach effect patchers around the optional Bokeh import.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--trials',
        type=int,
        default=DEFAULT_TRIALS,
        help='Samples per replicate (default 5,000,000; max 100,000,000)',
    )
    parser.add_argument(
        '--chunk',
        type=int,
        default=DEFAULT_CHUNK,
        help='Samples in one bounded Dask worker task (default 500,000)',
    )
    parser.add_argument(
        '--replicates',
        type=int,
        choices=range(1, len(SEEDS) + 1),
        default=DEFAULT_REPLICATES,
        help=(
            'Take the first N roots from random_seeds.txt (default 8; max '
            '100)'
        ),
    )
    parser.add_argument(
        '--workers', type=int, default=min(4, os.cpu_count() or 1),
    )
    parser.add_argument(
        '--engine',
        choices=('blocks', 'arrays'),
        default='blocks',
        help=(
            'Block summaries reduce graph overhead; arrays retain the '
            'legacy cross-check'
        ),
    )
    parser.add_argument(
        '--scheduler',
        choices=('processes', 'distributed', 'single-threaded'),
        default='processes',
        help='Local process pool or distributed LocalCluster',
    )
    parser.add_argument(
        '--memory-limit',
        default='2GiB',
        help='Per-worker memory limit for the distributed scheduler',
    )
    parser.add_argument(
        '--dashboard-address',
        default=None,
        help='Optional distributed dashboard bind (for example :8787)',
    )
    parser.add_argument(
        '--performance-report',
        default=None,
        help='Optional distributed scheduler performance HTML output',
    )
    parser.add_argument(
        '--plan',
        action='store_true',
        help=(
            'Build and inspect the lazy task graph without drawing samples '
            'or writing files'
        ),
    )
    parser.add_argument(
        '--pdf',
        action='store_true',
        help='Build and render all three XeLaTeX reports after analysis',
    )
    args = _SimulationArguments()
    parser.parse_args(argv, namespace=args)
    if not 2 <= args.trials <= 100_000_000 or not 1 <= args.chunk <= 2_000_000:
        parser.error(
            'trials must be 2..100000000 and chunk must be 1..2000000',
        )
    if not 1 <= args.workers <= 32:
        parser.error('workers must be 1..32')
    if (args.trials + args.chunk - 1) // args.chunk > 1024:
        parser.error(
            'too many blocks per replicate (maximum 1024); increase --chunk',
        )
    if args.engine == 'arrays' and args.trials > 1_000_000:
        parser.error(
            'the reference Dask Array engine is limited to <=1 million '
            'trials per replicate; use --engine blocks for scale',
        )
    if args.scheduler != 'distributed' and (
        args.dashboard_address or args.performance_report
    ):
        parser.error(
            '--dashboard-address and --performance-report require '
            '--scheduler distributed',
        )
    # Optional diagnostic rendering happens at context exit, after graph
    # tasks may have written assets. Reject a missing/unimportable Bokeh
    # installation before constructing the graph or starting workers.
    # A pure --plan never renders diagnostics and needs no Bokeh import.
    if not args.plan and (args.dashboard_address or args.performance_report):
        try:
            import_module('bokeh.models')
        except ImportError as error:
            parser.error(
                'Dask dashboard/performance reporting requires Bokeh: '
                f'{error}. '
                'Install the matching dask[diagnostics] extra in this '
                'environment.',
            )
    return args


_CampaignGraph = tuple[list[Delayed], int]
_CampaignGraphPre = Callable[
    [SimulationConfig, _SimulationArguments], bool | str,
]
_CampaignGraphEnsure = Callable[
    [SimulationConfig, _SimulationArguments, _CampaignGraph], bool | str,
]


class DealPolicyCampaignGraph(NamedTuple):
    """Bind sampling configuration to its lazy terminal task graph."""

    trials: _CampaignGraphPre = lambda config, args: (
        config['trials'] == args.trials
    )
    chunk: _CampaignGraphPre = lambda config, args: (
        config['chunk'] == min(args.chunk, args.trials)
    )
    replicates: _CampaignGraphPre = lambda config, args: (
        config['replicates'] == args.replicates == len(config['seeds'])
    )
    seed_prefix: _CampaignGraphPre = lambda config, args: (
        config['seeds'] == list(SEEDS[: args.replicates])
    )
    engine: _CampaignGraphPre = lambda config, args: (
        args.engine == config['engine'] and args.engine in ('blocks', 'arrays')
    )
    scheduler: _CampaignGraphPre = lambda config, args: (
        args.scheduler == config['scheduler']
    )
    workers: _CampaignGraphPre = lambda config, args: (
        args.workers == config['workers']
    )
    seed_catalog: _CampaignGraphPre = lambda config, args: valid_seed_values(
        config['seeds'],
        offset=2300,
    )
    source: _CampaignGraphPre = lambda config, args: (
        config['seed_source']['sha256'] == _SEED_CATALOG.sha256
    )
    project_count: _CampaignGraphPre = lambda config, args: len(PROJECTS) == 3
    terminal_count: _CampaignGraphEnsure = lambda config, args, result: (
        len(result[0]) == len(PROJECTS)
    )
    task_type: _CampaignGraphEnsure = lambda config, args, result: (
        exact_python_int(result[1])
    )
    task_bound: _CampaignGraphEnsure = lambda config, args, result: (
        result[1] >= len(result[0]) + 1
    )
    unique_projects: _CampaignGraphPre = lambda config, args: (
        len(set(PROJECTS)) == len(PROJECTS)
    )


_DEAL_POLICY_CAMPAIGN_GRAPH: Final[DealPolicyCampaignGraph] = (
    DealPolicyCampaignGraph()
)


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignGraphCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    terminal_types: _CampaignGraphEnsure


_DEAL_POLICY_CAMPAIGN_GRAPH_COLLECTION: Final[
    DealPolicyCampaignGraphCollectionChecks
] = DealPolicyCampaignGraphCollectionChecks(
    terminal_types=(
        lambda config, args, result: all(
            isinstance(cast(object, item), Delayed) for item in result[0]
        )
    ),
)


# Contract: Before call: config['trials'] equals args.trials.
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.trials)
# Contract: Before call: config['chunk'] equals min(args.chunk, args.trials).
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.chunk)
# Contract: Before call: config['replicates'] equals args.replicates; and
#   args.replicates equals the number of items in config['seeds'].
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.replicates)
# Contract: Before call: config['seeds'] equals list(SEEDS[:args.replicates]).
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.seed_prefix)
# Contract: Before call: (args.engine equals config['engine']; and args.engine
#   belongs to ('blocks', 'arrays')).
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.engine)
# Contract: Before call: args.scheduler equals config['scheduler'].
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.scheduler)
# Contract: Before call: args.workers equals config['workers'].
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.workers)
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.seed_catalog)
# Contract: Before call: config['seed_source']['sha256'] equals
#   _SEED_CATALOG.sha256.
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.source)
# Contract: Before call: the number of items in PROJECTS equals 3.
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.project_count)
# Contract: Before call: the number of items in the set of PROJECTS equals the
#   number of items in PROJECTS.
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.unique_projects)
# Contract: Input/output relation: the number of items in result[0] equals the
#   number of items in PROJECTS.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_GRAPH.terminal_count)
# Contract: Input/output relation: for every item in result[0], item is an
#   instance of Delayed.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_GRAPH_COLLECTION.terminal_types)
# Contract: Input/output relation: result[1] has the exact built-in integer
#   type.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_GRAPH.task_type)
# Contract: Input/output relation: result[1] is at least len(result[0]) + 1.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_GRAPH.task_bound)
def _campaign_graph(
    config: SimulationConfig, args: _SimulationArguments,
) -> _CampaignGraph:
    """Build and count the original shared lazy graph without executing it.

    Every project retains its reference and optional report-build terminal.
    Count the actual merged graph plus its finalizer; do not flatten it or
    compute sample arrays. Preserve the exact engine and project ordering.
    """
    raw_references: dict[str, object] = {
        project: delayed(reference_data)(project) for project in PROJECTS
    }
    if not all(isinstance(item, Delayed) for item in raw_references.values()):
        raise TypeError('Dask reference graph must contain Delayed nodes')
    references = cast(dict[str, Delayed], raw_references)
    if args.engine == 'blocks':
        graphs = {
            PROJECTS[0]: graph_hoeflin_blocks(config),
            PROJECTS[1]: graph_towers_blocks(config, references[PROJECTS[1]]),
            PROJECTS[2]: graph_sequential_blocks(config),
        }
    else:
        graphs = {
            PROJECTS[0]: graph_hoeflin(config),
            PROJECTS[1]: graph_towers(config, references[PROJECTS[1]]),
            PROJECTS[2]: graph_sequential(config),
        }
    raw_terminals: list[object] = [
        delayed(analyze_and_write)(
            project, graphs[project], references[project], config,
        )
        for project in PROJECTS
    ]
    if not all(isinstance(item, Delayed) for item in raw_terminals):
        raise TypeError('Dask analysis graph must contain Delayed nodes')
    terminals = cast(list[Delayed], raw_terminals)
    if args.pdf:
        raw_builds: list[object] = [
            delayed(build_report)(item) for item in terminals
        ]
        if not all(isinstance(item, Delayed) for item in raw_builds):
            raise TypeError('Dask PDF graph must contain Delayed nodes')
        terminals = cast(list[Delayed], raw_builds)
    # One shared graph shares each random block across all experimental cases.
    # Retain the actual graph objects and the public variadic merge.
    # Validate high-level and low-level mapping graphs before combining
    # them. No graph is copied, flattened, or executed to count tasks.
    graph_parts = tuple(cast(object, terminal.dask) for terminal in terminals)
    if not all(
        isinstance(graph, (HighLevelGraph, Mapping)) for graph in graph_parts
    ):
        raise TypeError('Dask simulation task graphs must be mappings')
    merge_graphs = cast(Callable[..., object], HighLevelGraph.merge)
    merged_graph = merge_graphs(*graph_parts)
    if not isinstance(merged_graph, HighLevelGraph):
        raise TypeError('Dask graph merge must return a HighLevelGraph')
    task_count = len(merged_graph) + 1
    return terminals, task_count


_CampaignExecutionPre = Callable[
    [_SimulationArguments, Delayed], bool | str,
]


class DealPolicyCampaignExecution(NamedTuple):
    """Check scheduler resources, numerical bounds and diagnostic options."""

    terminal: Callable[[_SimulationArguments, object], bool | str] = (
        lambda args, terminal: isinstance(terminal, Delayed)
    )
    scheduler: _CampaignExecutionPre = lambda args, terminal: (
        args.scheduler
        in (
            'processes',
            'distributed',
            'single-threaded',
        )
    )
    workers: _CampaignExecutionPre = lambda args, terminal: (
        1 <= args.workers <= 32
    )
    real_run: _CampaignExecutionPre = lambda args, terminal: not args.plan
    options: _CampaignExecutionPre = lambda args, terminal: (
        args.scheduler == 'distributed'
        or not (args.dashboard_address or args.performance_report)
    )
    trials: _CampaignExecutionPre = lambda args, terminal: (
        2 <= args.trials <= 100_000_000
    )
    chunk: _CampaignExecutionPre = lambda args, terminal: (
        1 <= args.chunk <= 2_000_000
    )
    blocks: _CampaignExecutionPre = lambda args, terminal: (
        (args.trials + args.chunk - 1) // args.chunk <= 1024
    )
    engine: _CampaignExecutionPre = lambda args, terminal: (
        args.engine in ('blocks', 'arrays')
    )
    array_limit: _CampaignExecutionPre = lambda args, terminal: (
        args.engine != 'arrays' or args.trials <= 1_000_000
    )
    replicates: _CampaignExecutionPre = lambda args, terminal: (
        1 <= args.replicates <= len(SEEDS)
    )
    result_type: Callable[
        [_SimulationArguments, Delayed, object], bool | str,
    ] = lambda args, terminal, result: isinstance(result, dict)
    memory: _CampaignExecutionPre = lambda args, terminal: isinstance(
        cast(object, args.memory_limit),
        str,
    )
    dashboard: _CampaignExecutionPre = lambda args, terminal: (
        args.dashboard_address is None
        or isinstance(cast(object, args.dashboard_address), str)
    )
    performance: _CampaignExecutionPre = lambda args, terminal: (
        args.performance_report is None
        or isinstance(cast(object, args.performance_report), str)
    )


_DEAL_POLICY_CAMPAIGN_EXEC: Final[DealPolicyCampaignExecution] = (
    DealPolicyCampaignExecution()
)


# Contract: Before call: terminal is an instance of Delayed.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.terminal)
# Contract: Before call: args.scheduler belongs to ('processes', 'distributed',
#   'single-threaded').
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.scheduler)
# Contract: Before call: args.workers lies in [1, 32].
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.workers)
# Contract: Before call: it is not the case that args.plan is truthy.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.real_run)
# Contract: Before call: if args.scheduler differs from 'distributed', then it
#   is not the case that (args.dashboard_address is truthy; or
#   args.performance_report is truthy).
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.options)
# Contract: Before call: args.trials lies in [2, 100000000].
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.trials)
# Contract: Before call: args.chunk lies in [1, 2000000].
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.chunk)
# Contract: Before call: (args.trials + args.chunk - 1) // args.chunk is at
#   most 1024.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.blocks)
# Contract: Before call: args.engine belongs to ('blocks', 'arrays').
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.engine)
# Contract: Before call: if args.engine equals 'arrays', then args.trials is at
#   most 1000000.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.array_limit)
# Contract: Before call: args.replicates lies in [1, the number of items in
#   SEEDS].
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.replicates)
# Contract: Before call: args.memory_limit is an instance of str.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.memory)
# Contract: Before call: if args.dashboard_address is not identical to None,
#   then args.dashboard_address is an instance of str.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.dashboard)
# Contract: Before call: if args.performance_report is not identical to None,
#   then args.performance_report is an instance of str.
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.performance)
# Deal infers the initially None local at the return, not the scheduler
# assignments. Preserve the exact result class as a runtime ensure.
# Contract: Input/output relation: result is an instance of dict.
@deal.ensure(_DEAL_POLICY_CAMPAIGN_EXEC.result_type)
def _compute_campaign_manifest(
    args: _SimulationArguments, terminal: Delayed,
) -> object:
    """Execute the single terminal and return a completed manifest object.

    Keep the original local and distributed lifetimes, dynamic type checks,
    and chained remote errors. The return remains opaque beyond its checked
    dictionary class. Avoid Deal effect patchers around scheduler imports
    and execution; retain the caller's original exception semantics.
    """
    # A scheduler context manager must not suppress a failed computation
    # and allow publication without a completed manifest.
    record: object = None
    try:
        if args.scheduler == 'distributed':
            # Load the optional distributed dependency only for this backend.
            # Preserve the single terminal, outer remote-error wrapper and
            # final manifest guard regardless of the scheduler.
            backend = importlib.import_module(
                'reporting.distributed_execution',
            )
            execute_distributed = cast(
                Callable[[_SimulationArguments, Delayed, int], object],
                backend.execute_distributed,
            )
            record = execute_distributed(args, terminal, len(SEEDS))
        else:
            # Bind local execution options without wrapping or rebuilding
            # the graph. A one-input compute returns one result in a tuple;
            # keep that result an object until the manifest check below.
            # Single-threaded mode preserves the original exception trace.
            execute = cast(
                Callable[[Delayed], object],
                (
                    partial(compute, scheduler='single-threaded')
                    if args.scheduler == 'single-threaded'
                    else partial(
                        compute,
                        scheduler='processes',
                        num_workers=args.workers,
                    )
                ),
            )
            raw_record = execute(terminal)
            if not isinstance(raw_record, tuple):
                raise RuntimeError('Dask local compute must return a tuple')
            (record,) = cast(tuple[object, ...], raw_record)
    except RemoteException as error:
        # Dynamic remote exception classes need a stable typed failure
        # boundary.
        raise RuntimeError(
            'Dask worker task failed; inspect the chained error and build '
            'logs',
        ) from error
    if not isinstance(record, dict):
        raise RuntimeError('Dask did not return a completed report manifest')
    return cast(object, record)


# Contract: Before call: if bound args['argv'] is not identical to None, then
#   (bound args['argv'] is an instance of list; and for every arg in bound
#   args['argv'], (arg is an instance of str; and '\x00' does not belong to
#   arg)).
@deal.pre(_DEAL_POLICY_COMMAND_ARGUMENTS.argv_strings)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_20.repository_exists)
# Contract: On return: result equals 0.
@deal.post(_DEAL_POLICY_18.post_03)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   the number of items in bound args['argv'] is at most 128.
@deal.pre(_DEAL_POLICY_20.argv_length)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], arg is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_20_COLLECTION.nonempty_arguments)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], the number of items in arg is at most
#   4096.
@deal.pre(_DEAL_POLICY_20_COLLECTION.argument_length)
# Contract: On return: for every project in PROJECTS, ROOT.joinpath('analyses',
#   project) is an existing directory.
@deal.post(_DEAL_POLICY_18.post_07)
# Contract: Input/output relation: if bound args['argv'] is not identical to
#   None, then for every arg in bound args['argv'], '\\x00' does not belong to
#   arg.
@deal.ensure(_DEAL_POLICY_20_COLLECTION.no_literal_nul)
# Contract: On return: ROOT is an existing directory.
@deal.post(_DEAL_POLICY_18.post_09)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   it is not the case that for at least one arg in bound args['argv'], arg
#   consists only of whitespace.
@deal.pre(_DEAL_POLICY_20_COLLECTION.no_whitespace_arguments)
# Contract: Before call: if bound args['argv'] is not identical to None, then
#   for every arg in bound args['argv'], arg is an instance of str.
@deal.pre(_DEAL_POLICY_20_COLLECTION.string_arguments)
# Dask may synthesize worker exceptions; @deal.raises would mask the cause
# with RaisesContractError. Keep explicit domain and result contracts.
# Do not apply @deal.has to the *outer* Dask scheduler entrypoint: its
# socket monkeypatch breaks ssl.SSLSocket when Dask imports distributed.
# Contracted inner data/report operations retain their own effect scopes.
# Contract: Before call: (PROJECTS is an instance of tuple; and the number of
#   items in PROJECTS equals 3).
@deal.pre(_DEAL_POLICY_20.project_inventory)
# Contract: Before call: the number of items in the set of PROJECTS equals the
#   number of items in PROJECTS.
@deal.pre(_DEAL_POLICY_20.unique_projects)
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_20.absolute_root)
# Contract: Before call: for every project in PROJECTS,
#   ROOT.joinpath('analyses', project) is an existing directory.
@deal.pre(_DEAL_POLICY_20_COLLECTION.project_directories)
def main(argv: list[str] | None = None) -> int:
    """Execute one shared graph for all three report projects.

    Execute one shared graph for all three sub-projects, not a case
    loop of compute calls.
    """
    args = _campaign_arguments(argv)
    config: SimulationConfig = {
        'trials': args.trials,
        'chunk': min(args.chunk, args.trials),
        'replicates': args.replicates,
        'seeds': list(SEEDS[: args.replicates]),
        'engine': args.engine,
        'scheduler': args.scheduler,
        'workers': args.workers,
        'memory_limit': (
            args.memory_limit if args.scheduler == 'distributed' else None
        ),
        'versions': {
            name: importlib.metadata.version(name)
            for name in ('dask', 'numpy', 'scipy', 'deal')
        },
        'seed_source': {
            'path': RANDOM_SEED_PATH.relative_to(ROOT).as_posix(),
            'sha256': _SEED_CATALOG.sha256,
        },
        'seed_derivation': (
            'Ordered roots; Towers root+1000; Sequential root+2000+100*r; '
            'block engine SeedSequence uses block index and model tags; '
            'array engine uses the respective derived generator seeds.'
        ),
    }
    terminals, task_count = _campaign_graph(config, args)
    if args.plan:
        print(json.dumps(execution_plan(config, task_count), indent=2))
        return 0
    raw_terminal: object = delayed(finalize_run)(terminals, config, task_count)
    if not isinstance(raw_terminal, Delayed):
        raise TypeError('Dask finalizer must be a Delayed node')
    terminal = raw_terminal
    started = time.monotonic()
    record = _compute_campaign_manifest(args, terminal)
    elapsed = time.monotonic() - started
    print(
        json.dumps(
            {
                'execution_seconds': elapsed,
                'performance_report': args.performance_report,
                'samples_per_case': config['trials'] * len(config['seeds']),
                'graph_tasks': task_count,
                'total_case_observations': config['trials']
                * len(config['seeds'])
                * (8 + 5 + 24),
                'report_manifest': record,
            },
            indent=2,
        ),
    )
    return 0


if __name__ == '__main__':
    # Function-level Deal contracts are already active in normal Python runs.
    # Do not globally monkey-patch socket.socket: the Dask distributed import
    # initializes ssl/asyncio, and its workers need standard socket behavior.
    # Preconditions and postconditions remain enforced by their decorators.
    raise SystemExit(main())

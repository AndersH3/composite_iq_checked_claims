"""Own simulation configurations, coefficients, seeds, and resource planning.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import (
    Callable,
    Mapping,
)
from functools import partial
from operator import methodcaller
from pathlib import Path
from typing import (
    Final,
    Literal,
    NamedTuple,
    Protocol,
    TypedDict,
    cast,
    runtime_checkable,
)

import dask.array as da
import deal
from dask.delayed import Delayed

from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
    parse_random_seeds,
)
from reporting import block_simulations
from reporting.assets import AssetBuild
from reporting.block_simulations import COUNTS
from reporting.provenance import InputDigest

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    # Seed and default workload inventory.
    'ROOT', 'PROJECTS', 'SEEDS', '_SEED_CATALOG',
    'DEFAULT_TRIALS', 'DEFAULT_CHUNK', 'DEFAULT_REPLICATES',
    # Numerical model coefficients and retained independent array adapters.
    'HoeflinModelCoefficients', 'HOEFLIN_MODEL_COEFFICIENTS',
    'SequentialCaseCoefficients', 'SequentialInitialCoefficients',
    'SEQUENTIAL_MODEL_COEFFICIENTS', 'STANDARDIZED_INITIAL_SCORE',
    '_ArrayReplicate', '_NormalGenerator', '_NEW_GENERATOR',
    '_SCALAR_ARRAY', '_ARRAY_MEAN', '_ARRAY_SAMPLE_VAR', '_ARRAY_SUM',
    '_ARRAY_ROW_MEAN', '_ARRAY_ROW_SUM',
    # Shared configuration and publication types.
    'GraphConfig', 'PlanConfig', 'SimulationConfig',
    'SimulationPDF', 'SimulationRun', 'ExecutionPlan',
    'compute', 'delayed', 'execution_plan',
]

# Re-export the shared Dask graph adapters without changing their identities.
compute = block_simulations.compute
delayed = block_simulations.delayed

ROOT = Path(__file__).resolve().parents[1]


PROJECTS = (
    'hoeflin-ferguson',
    'towers-multiple-test-admissions',
    'sequential-conditional-means',
)
# Snapshot the ordered catalog and its content hash together. No network
# call or new entropy is needed, including when a worker imports this module.
_SEED_CATALOG = parse_random_seeds(RANDOM_SEED_PATH.read_bytes())
SEEDS = _SEED_CATALOG.seeds
DEFAULT_TRIALS = 5_000_000
DEFAULT_CHUNK = 500_000
DEFAULT_REPLICATES = 8


class _ArrayReplicate(NamedTuple):
    """Immediate identifiers for one replicate of the reference engine.

    Keep the selected root seed distinct from model-specific offsets. This
    record carries no sample data and cannot trigger graph computation.
    """

    n: int
    replicate: int
    seed: int


class HoeflinModelCoefficients(NamedTuple):
    """Immutable scalar coefficients for one fixed Gaussian battery size.

    The residual multiplier is used by the Array engine; both engines
    publish the same theoretical variance scale and posterior MSE.
    """

    battery_size: int
    variance: float
    residual_weight: float
    sd: float
    mse: float


class SequentialCaseCoefficients(NamedTuple):
    """The report's Gaussian mean and variances for one future-count case.

    A zero future count denotes the limiting law rather than an empty
    finite battery. Both graph engines consume the same theory metadata.
    """

    k: int
    mean: float
    population_variance: float
    conditional_variance: float


class SequentialInitialCoefficients(NamedTuple):
    """Fixed posterior factor coefficients and ordered future-count cases."""

    r: int
    posterior_mean: float
    posterior_sd: float
    cases: tuple[SequentialCaseCoefficients, ...]


# These scalar quantities depend only on the fixed report model, never
# on a replicate, trial count, generated sample, or scheduler. Calculate
# them once in immutable, ordered tuples rather than repeating scalar
# division within every graph builder. Keep the original binary64
# expression order; the only denominators are positive COUNTS or
# positive initial/total battery sizes and their model variances.
HOEFLIN_MODEL_COEFFICIENTS: Final[tuple[HoeflinModelCoefficients, ...]] = (
    tuple(
        HoeflinModelCoefficients(
            count,
            variance,
            math.sqrt(0.4 / count),
            math.sqrt(variance),
            1 - 0.6 / variance,
        )
        for count in COUNTS
        for variance in (0.6 + 0.4 / count,)
    )
)

# An observed IQ of 150 is 50/15 standardized units above the mean.
# Preserve the prior 10/3 binary64 value in both posterior and theory.
STANDARDIZED_INITIAL_SCORE: Final = 10.0 / 3.0
SEQUENTIAL_MODEL_COEFFICIENTS: Final[
    tuple[SequentialInitialCoefficients, ...]
] = tuple(
    SequentialInitialCoefficients(
        r,
        r * math.sqrt(0.6) * STANDARDIZED_INITIAL_SCORE / dr,
        math.sqrt(0.4 / dr),
        tuple(
            SequentialCaseCoefficients(
                k,
                (
                    r * dn * STANDARDIZED_INITIAL_SCORE / (total * dr)
                    if k
                    else r * 0.6 * STANDARDIZED_INITIAL_SCORE / dr
                ),
                dn / total if k else 0.6,
                k * 0.4 * dn / (total * total * dr) if k else 0.24 / dr,
            )
            for k in (1, 2, 10, 0)
            for total in (r + k,)
            for dn in (1 + (total - 1) * 0.6,)
        ),
    )
    for r in (1, 2, 3)
    for dr in (1 + (r - 1) * 0.6,)
)

# Keep the public Dask factory, regardless of the selected implementation.
# The pinned release has two distinct Generator and Array classes in its
# implementation. Its inferred legacy chunks type also excludes supported
# integer and tuple chunk sizes. Do not bind the public factory to a legacy
# class or import the private expression backend to satisfy a type checker.
_NEW_GENERATOR: Final[Callable[[int], object]] = cast(
    Callable[[int], object], da.random.default_rng,
)
_FROM_DELAYED: Final[Callable[..., object]] = cast(
    Callable[..., object], da.from_delayed,
)
_SCALAR_ARRAY: Final[Callable[[Delayed], object]] = partial(
    _FROM_DELAYED, shape=(), dtype=float,
)

# The installed Dask Array methods have incomplete annotations, and the two
# backends can publish different inferred return classes. Standard-library
# methodcaller invokes the very same public bound method with the same
# positional/keyword arguments. Its adapters advertise opaque results, not
# a guessed Array type. Each graph checks the real lazy input/result class;
# no method executes or materializes samples while constructing the graph.
_ARRAY_MEAN: Final[Callable[[da.Array], object]] = cast(
    Callable[[da.Array], object], methodcaller('mean'),
)
_ARRAY_SAMPLE_VAR: Final[Callable[[da.Array], object]] = cast(
    Callable[[da.Array], object], methodcaller('var', ddof=1),
)
_ARRAY_SUM: Final[Callable[[da.Array], object]] = cast(
    Callable[[da.Array], object], methodcaller('sum'),
)
_ARRAY_ROW_MEAN: Final[Callable[[da.Array], object]] = cast(
    Callable[[da.Array], object], methodcaller('mean', axis=1),
)
_ARRAY_ROW_SUM: Final[Callable[[da.Array], object]] = cast(
    Callable[[da.Array], object], methodcaller('sum', axis=1),
)


@runtime_checkable
class _NormalGenerator(Protocol):
    """Public standard-normal operation at the external Dask boundary.

    The dynamic call accepts the documented size and chunks arguments.
    Structural runtime checking establishes only the presence of the
    operation. Each caller checks callability and the actual returned
    public Array class before using an array. No array is computed here.
    """

    standard_normal: Callable[..., object]


class GraphConfig(TypedDict):
    """Minimal sampling inputs shared by both lazy Dask graph engines.

    Trial and chunk counts are per replicate. Seeds identify distinct
    pseudorandom replicate roots; the contracts enforce each model's
    numeric domain.
    No scheduler, file output, or resolved sample data is required here.
    """

    trials: int
    chunk: int
    seeds: list[int]


class PlanConfig(GraphConfig):
    """Extend sampling inputs with execution-plan resource parameters.

    Worker count and scheduler describe execution, not the probability law.
    Retain the original configuration mapping in the returned dry-run plan.
    """

    workers: int
    engine: str
    scheduler: str


class SimulationConfig(PlanConfig):
    """Full run configuration, including the existing provenance fields."""

    replicates: int
    memory_limit: str | None
    versions: dict[str, str]
    seed_source: InputDigest
    seed_derivation: str


class SimulationPDF(TypedDict):
    """Result of a simulation report build, separate from its data assets.

    The PDF digest and page count identify the generated document. They do
    not establish visual quality or formal validity of the report claims.
    """

    project: str
    xelatex: Literal[True]
    pdf_pages: int
    pdf_sha256: str
    pdf: str


class SimulationRun(TypedDict):
    """Final content-addressed manifest for an actual simulation campaign.

    Each terminal result is either the data-asset inventory or the PDF
    build record. Source and output hashes remain separate, and the
    manifest never includes its own digest.
    """

    schema: Literal['dask-simulation-reports-v1']
    config: SimulationConfig
    graph_tasks: int
    results: list[AssetBuild | SimulationPDF]
    matplotlib_used: Literal[False]
    sources: list[InputDigest]
    outputs: list[InputDigest]


class ExecutionPlan(TypedDict):
    """Dry-run estimates without sampled outcomes or measured memory use."""

    config: PlanConfig
    graph_tasks: int
    blocks_per_replicate: int
    samples_per_case: int
    estimated_gaussian_input_bytes_per_sequential_block: int
    expected_rare_events_per_case: float
    relative_poisson_noise_at_rare_event: float
    notes: str


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator18 = Callable[[PlanConfig, int], bool | str]
type _PolicyValidator19 = (
    Callable[[PlanConfig, int, ExecutionPlan], bool | str]
)


# Typed predicates for execution_plan; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyExecutionPlan(NamedTuple):
    """Immutable named validators for execution plan."""

    pre_01: Callable[[object, int], bool | str] = lambda config, task_count: (
        isinstance(config, dict)
        and {'trials', 'chunk', 'seeds', 'workers', 'engine', 'scheduler'}
        <= cast(Mapping[object, object], config).keys()
    )
    pre_02: _PolicyValidator18 = lambda config, task_count: (
        exact_python_int(task_count) and task_count > 0
    )
    pre_03: _PolicyValidator18 = lambda config, task_count: (
        exact_python_int(config['trials']) and config['trials'] >= 2
    )
    pre_04: _PolicyValidator18 = lambda config, task_count: (
        exact_python_int(config['chunk']) and config['chunk'] >= 1
    )
    pre_05: Callable[[Mapping[str, object], int], bool | str] = (
        lambda config, task_count: (
            isinstance(config['seeds'], list)
            and bool(cast(object, config['seeds']))
        )
    )
    pre_06: _PolicyValidator18 = lambda config, task_count: (
        exact_python_int(config['workers']) and 1 <= config['workers'] <= 32
    )
    pre_07: _PolicyValidator18 = lambda config, task_count: (
        config['engine'] in ('blocks', 'arrays')
    )
    pre_08: _PolicyValidator18 = lambda config, task_count: (
        config['scheduler'] in ('processes', 'distributed', 'single-threaded')
    )
    ensure_09: _PolicyValidator19 = lambda config, task_count, result: (
        result['graph_tasks'] == task_count
    )
    ensure_10: _PolicyValidator19 = lambda config, task_count, result: (
        result['samples_per_case'] == config['trials'] * len(config['seeds'])
    )
    ensure_11: _PolicyValidator19 = lambda config, task_count, result: (
        result['blocks_per_replicate']
        == (config['trials'] + config['chunk'] - 1) // config['chunk']
    )
    ensure_12: _PolicyValidator19 = lambda config, task_count, result: (
        result['estimated_gaussian_input_bytes_per_sequential_block']
        == 8 * config['chunk'] * (13 + 10 + 1)
    )
    ensure_13: _PolicyValidator19 = lambda config, task_count, result: (
        result['expected_rare_events_per_case']
        == result['samples_per_case'] / 1000000
    )
    ensure_14: _PolicyValidator19 = lambda config, task_count, result: (
        result['relative_poisson_noise_at_rare_event'] > 0
    )
    post_15: Callable[[ExecutionPlan], bool | str] = lambda result: (
        result['graph_tasks'] > 0 and result['blocks_per_replicate'] > 0
    )


_DEAL_POLICY_14: Final[DealPolicyExecutionPlan] = DealPolicyExecutionPlan()


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds', 'workers', 'engine', 'scheduler'} is at most the keys of
#   config).
@deal.pre(_DEAL_POLICY_14.pre_01)
# Contract: Before call: (task_count has the exact built-in integer type; and
#   task_count is greater than 0).
@deal.pre(_DEAL_POLICY_14.pre_02)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] is at least 2).
@deal.pre(_DEAL_POLICY_14.pre_03)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] is at least 1).
@deal.pre(_DEAL_POLICY_14.pre_04)
# Contract: Before call: (config['seeds'] is an instance of list; and
#   config['seeds'] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_14.pre_05)
# Contract: Before call: (config['workers'] has the exact built-in integer
#   type; and config['workers'] lies in [1, 32]).
@deal.pre(_DEAL_POLICY_14.pre_06)
# Contract: Before call: config['engine'] belongs to ('blocks', 'arrays').
@deal.pre(_DEAL_POLICY_14.pre_07)
# Contract: Before call: config['scheduler'] belongs to ('processes',
#   'distributed', 'single-threaded').
@deal.pre(_DEAL_POLICY_14.pre_08)
# Contract: Input/output relation: result['graph_tasks'] equals task_count.
@deal.ensure(_DEAL_POLICY_14.ensure_09)
# Contract: Input/output relation: result['samples_per_case'] equals
#   config['trials'] * len(config['seeds']).
@deal.ensure(_DEAL_POLICY_14.ensure_10)
# Contract: Input/output relation: result['blocks_per_replicate'] equals
#   (config['trials'] + config['chunk'] - 1) // config['chunk'].
@deal.ensure(_DEAL_POLICY_14.ensure_11)
# Contract: Input/output relation:
#   result['estimated_gaussian_input_bytes_per_sequential_block'] equals 8 *
#   config['chunk'] * (13 + 10 + 1).
@deal.ensure(_DEAL_POLICY_14.ensure_12)
# Contract: Input/output relation: result['expected_rare_events_per_case']
#   equals result['samples_per_case'] / 1000000.
@deal.ensure(_DEAL_POLICY_14.ensure_13)
# Contract: Input/output relation:
#   result['relative_poisson_noise_at_rare_event'] is greater than 0.
@deal.ensure(_DEAL_POLICY_14.ensure_14)
# Contract: On return: (result['graph_tasks'] is greater than 0; and
#   result['blocks_per_replicate'] is greater than 0).
@deal.post(_DEAL_POLICY_14.post_15)
# Contract: Permit only these exception types to escape: ZeroDivisionError.
@deal.raises(ZeroDivisionError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def execution_plan(config: PlanConfig, task_count: int) -> ExecutionPlan:
    """Report actual graph size and raw input allocation, without executing.

    Memory is ONLY raw Gaussian input arrays for the largest sequential
    block (r=3): it is not a peak-RSS prediction. Working arrays, the Dask
    scheduler, libraries and concurrent blocks add memory. The rare-event
    noise estimate is a Poisson heuristic, not a measured standard error.
    """
    samples = config['trials'] * len(config['seeds'])
    return {
        'config': config,
        'graph_tasks': task_count,
        'blocks_per_replicate': (config['trials'] + config['chunk'] - 1)
        // config['chunk'],
        'samples_per_case': samples,
        'estimated_gaussian_input_bytes_per_sequential_block': 8
        * config['chunk']
        * (13 + 10 + 1),
        'expected_rare_events_per_case': samples / 1_000_000,
        'relative_poisson_noise_at_rare_event': (samples / 1_000_000) ** -0.5,
        'notes': (
            'Raw block bytes exclude intermediate arrays, memory overlap, '
            'scheduler overhead and PDF production; measure peak RSS on '
            'target hardware.'
        ),
    }

#!/usr/bin/env python3
"""Dask-native simulation, analysis, asset and XeLaTeX task graphs.

The scalable default uses one Dask task per seeded sample block and returns
compact numerical statistics rather than moving full samples between workers.
The retained reference Dask Array engine supports historical cross-checks;
report production and reference calculations also remain in the task graph.
no retired native implementation or historical CSV input is required.
Small scalar reference calculations reuse the maintained SciPy code inside
Dask delayed tasks. No expensive computation happens during graph creation.
"""
# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import argparse
import csv
import importlib.metadata
import json
import math
import os
import runpy
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from importlib import import_module
from operator import getitem, methodcaller
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired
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
import dask.base as dask_base
import deal
from dask.delayed import Delayed
from dask.highlevelgraph import HighLevelGraph
from dask.multiprocessing import RemoteException
from scipy import optimize, stats

# Direct execution starts with reporting/ on sys.path. Keep the checkout
# first for the canonical package imports; do not duplicate an existing
# first entry when this module is imported from the repository root.
if sys.path[:1] != [str(Path(__file__).resolve().parents[1])]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from library.python.numeric import (
    RANDOM_SEED_PATH,
    exact_python_int,
    finite_real,
    parse_random_seeds,
    valid_seed_values,
)
from library.python.statistics import event_result, moment_result, pool_rows
from reporting.assets import (
    AssetBuild,
    AssetData,
    count_fields,
    numeric_fields,
    write_assets,
)
from reporting.block_simulations import (
    COUNTS,
    ReferenceCase,
    ReferenceData,
    finish_event,
    finish_moment,
    hoeflin_block,
    sequential_block,
    towers_block,
)
from reporting.provenance import InputDigest, digest, dump

ROOT = Path(__file__).resolve().parents[1]

# Keep Dask's public compute function; its inferred variadic interface
# is incomplete in the pinned release. Resolve the real results only at
# the checked tuple/schema boundary, never by asserting their contents.
compute: Final[Callable[..., object]] = cast(
    Callable[..., object], dask_base.compute,
)

# Access the canonical module rather than its identically named package
# attribute: dask.delayed is both a submodule and the public curry object.
# The pinned factory wraps supplied functions in callable Delayed leaves.
# Keep the exact factory identity and arguments; the Python call checks
# the returned wrapper's callability and each graph checks its actual
# resulting task. No result schema or concrete task type is asserted here.
_raw_delayed_factory: object = cast(
    object, getattr(import_module('dask.delayed'), 'delayed'),
)
if not callable(_raw_delayed_factory):
    raise TypeError('Dask delayed factory must be callable')
delayed: Final[Callable[..., Callable[..., object]]] = cast(
    Callable[..., Callable[..., object]], _raw_delayed_factory,
)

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


class _SimulationArguments(argparse.Namespace):
    """Fields populated by the maintained simulation CLI parser.

    The parser owns conversion, defaults, choices and help text; the
    existing checks below continue to enforce the numerical domain.
    """

    trials: int
    chunk: int
    replicates: int
    workers: int
    engine: str
    scheduler: str
    memory_limit: str
    dashboard_address: str | None
    performance_report: str | None
    plan: bool
    pdf: bool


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


# The run_path export has a known argument shape but an untrusted return
# value. Keep the scalar boundary distinct from the map-projection helper:
# the latter correctly permits KeyError for arbitrary report column names.
_ReferenceJoint = Callable[[float, float, float], object]


@dataclass(frozen=True, slots=True)
class DealPolicyCheckedReferenceJoint:

    """Immutable named validators for checked reference joint."""

    callable: Callable[[object, float, float, float], bool]
    finite_a: Callable[[_ReferenceJoint, float, float, float], bool]
    finite_b: Callable[[_ReferenceJoint, float, float, float], bool]
    finite_rho: Callable[[_ReferenceJoint, float, float, float], bool]
    domain_a: Callable[[_ReferenceJoint, float, float, float], bool]
    domain_b: Callable[[_ReferenceJoint, float, float, float], bool]
    domain_rho: Callable[[_ReferenceJoint, float, float, float], bool]
    real: Callable[[object], bool]
    finite: Callable[[int | float], bool]
    nonnegative: Callable[[int | float], bool]
    probability: Callable[[int | float], bool]
    lower: Callable[[_ReferenceJoint, float, float, float, int | float], bool]
    upper: Callable[[_ReferenceJoint, float, float, float, int | float], bool]


_DEAL_POLICY_01: Final[DealPolicyCheckedReferenceJoint] = (
    DealPolicyCheckedReferenceJoint(
        callable=(lambda joint_tail, a, b, rho: callable(joint_tail)),
        finite_a=(lambda joint_tail, a, b, rho: finite_real(a)),
        finite_b=(lambda joint_tail, a, b, rho: finite_real(b)),
        finite_rho=(lambda joint_tail, a, b, rho: finite_real(rho)),
        domain_a=(lambda joint_tail, a, b, rho: -8 <= a <= 8),
        domain_b=(lambda joint_tail, a, b, rho: -8 <= b <= 8),
        domain_rho=(lambda joint_tail, a, b, rho: -0.95 <= rho <= 0.95),
        real=(
            lambda result: isinstance(result, (int, float))
            and (not isinstance(result, bool))
        ),
        finite=(lambda result: math.isfinite(result)),
        nonnegative=(lambda result: result >= 0),
        probability=(lambda result: result <= 1 + 5e-14),
        # The same numerical tolerance and marginal bounds as the maintained
        # reference quadrature protect consumers of the dynamic scalar export.
        lower=(
            lambda joint_tail, a, b, rho, result: max(
                0, float(stats.norm.sf(a)) + float(stats.norm.sf(b)) - 1,
            )
            - 5e-14
            <= result
        ),
        upper=(
            lambda joint_tail, a, b, rho, result: result
            <= min(float(stats.norm.sf(a)), float(stats.norm.sf(b))) + 5e-14
        ),
    )
)


@deal.pre(_DEAL_POLICY_01.callable)
@deal.pre(_DEAL_POLICY_01.finite_a)
@deal.pre(_DEAL_POLICY_01.finite_b)
@deal.pre(_DEAL_POLICY_01.finite_rho)
@deal.pre(_DEAL_POLICY_01.domain_a)
@deal.pre(_DEAL_POLICY_01.domain_b)
@deal.pre(_DEAL_POLICY_01.domain_rho)
@deal.post(_DEAL_POLICY_01.real)
@deal.post(_DEAL_POLICY_01.finite)
@deal.post(_DEAL_POLICY_01.nonnegative)
@deal.post(_DEAL_POLICY_01.probability)
@deal.ensure(_DEAL_POLICY_01.lower)
@deal.ensure(_DEAL_POLICY_01.upper)
@deal.raises(TypeError, ValueError)
@deal.has('network')
def checked_reference_joint(
    joint_tail: _ReferenceJoint, a: float, b: float, rho: float,
) -> int | float:
    """Validate one externally exported scalar Gaussian joint probability.

    Invoke the maintained SciPy quadrature exactly once. Reject a non-real
    or nonfinite value without coercion, even when Deal is disabled, and
    check its probability and Frechet bounds against the two marginal
    survival probabilities. The cutoff and correlation domains match the
    maintained quadrature; no synthetic dictionary or missing-key failure
    belongs to this scalar interface. Valid results retain their original
    numeric value, so neither the root solver nor reference records round
    or otherwise transform the integral.
    """
    value = joint_tail(a, b, rho)
    if not finite_real(value):
        raise TypeError('Towers joint reference requires a finite real number')
    p_a, p_b = float(stats.norm.sf(a)), float(stats.norm.sf(b))
    if (
        not 0 <= value <= 1 + 5e-14
        or not max(0, p_a + p_b - 1) - 5e-14 <= value <= min(p_a, p_b) + 5e-14
    ):
        raise ValueError('Towers joint reference violates probability bounds')
    return value


# Typed predicates for reference_data; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyReferenceData:

    """Immutable named validators for reference data."""

    pre_01: Callable[[str], bool | str]
    post_02: Callable[[object], bool | str]
    post_03: Callable[[Mapping[str, object]], bool | str]
    post_04: Callable[[ReferenceData], bool | str]
    post_05: Callable[[ReferenceData], bool | str]
    ensure_06: Callable[[str, ReferenceData], bool | str]
    post_07: Callable[[ReferenceData], bool | str]
    post_08: Callable[[ReferenceData], bool | str]
    post_09: Callable[[ReferenceData], bool | str]
    post_10: Callable[[ReferenceData], bool | str]
    post_13: Callable[[ReferenceData], bool | str]
    post_14: Callable[[ReferenceData], bool | str]
    post_15: Callable[[ReferenceData], bool | str]


_DEAL_POLICY_02: Final[DealPolicyReferenceData] = DealPolicyReferenceData(
    pre_01=(lambda project: project in PROJECTS),
    post_02=(
        lambda result: isinstance(result, dict)
        and set(cast(Mapping[object, object], result).keys())
        == {'project', 'sources', 'cases'}
    ),
    post_03=(
        lambda result: isinstance(result['cases'], list)
        and isinstance(result['sources'], list)
    ),
    post_04=(
        lambda result: len(result['cases'])
        == (5 if result['project'] == PROJECTS[1] else 0)
    ),
    post_05=(
        lambda result: len(result['sources'])
        == (1 if result['project'] == PROJECTS[1] else 0)
    ),
    ensure_06=(lambda project, result: result['project'] == project),
    post_07=(
        lambda result: all(
            (len(row['sha256']) == 64 for row in result['sources']),
        )
    ),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    post_08=(
        lambda result: all(
            (
                isinstance(cast(object, row['path']), str)
                and (not row['path'].startswith('/'))
                for row in result['sources']
            ),
        )
    ),
    post_09=(
        lambda result: len({row['path'] for row in result['sources']})
        == len(result['sources'])
    ),
    post_10=(
        lambda result: len({row['case_index'] for row in result['cases']})
        == len(result['cases'])
    ),
    post_13=(
        lambda result: all(
            (
                0 < case['p_a'] < 1 and 0 < case['p_b'] < 1
                for case in result['cases']
            ),
        )
    ),
    post_14=(
        lambda result: all(
            (
                exact_python_int(case['case_index'])
                and 1 <= case['case_index'] <= 5
                for case in result['cases']
            ),
        )
    ),
    post_15=(
        lambda result: all(
            (source['path'].endswith('.py') for source in result['sources']),
        )
    ),
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.post(_DEAL_POLICY_02.post_02)
@deal.post(_DEAL_POLICY_02.post_03)
@deal.post(_DEAL_POLICY_02.post_04)
@deal.post(_DEAL_POLICY_02.post_05)
@deal.ensure(_DEAL_POLICY_02.ensure_06)
@deal.post(_DEAL_POLICY_02.post_07)
@deal.post(_DEAL_POLICY_02.post_08)
@deal.post(_DEAL_POLICY_02.post_09)
@deal.post(_DEAL_POLICY_02.post_10)
@deal.raises(OSError, ValueError, TypeError, ImportError)
@deal.has('network', 'read', 'import')
@deal.post(_DEAL_POLICY_02.post_13)
@deal.post(_DEAL_POLICY_02.post_14)
@deal.post(_DEAL_POLICY_02.post_15)
def reference_data(project: str) -> ReferenceData:
    """Compute numerical reference cases without importing a retired simulator.

    SciPy/NumPy and the maintained Python calculation modules own the
    reference quadrature. Sources are SHA-256 recorded for reproducibility.
    """
    sources: list[dict[str, str]] = []
    cases: list[ReferenceCase] = []
    if project == PROJECTS[1]:
        script_path = ROOT.joinpath(
            'analyses', project, 'scripts', 'verify_calculations.py',
        )
        # run_path documents a dictionary of exported names, not their
        # value types. Check the actual maintained exports before consuming
        # them; a callable's result remains an arbitrary object.
        library = cast(Mapping[str, object], runpy.run_path(str(script_path)))
        raw_joint = library.get('joint_tail')
        raw_cases = library.get('CASES')
        if not callable(raw_joint) or not isinstance(raw_cases, tuple):
            raise TypeError(
                'Towers reference requires a callable joint_tail and tuple '
                'CASES',
            )
        joint_tail = cast(_ReferenceJoint, raw_joint)
        case_rows = cast(Sequence[object], raw_cases)
        checked_cases: list[tuple[str, int | float, int | float]] = []
        for row in case_rows:
            if not isinstance(row, tuple):
                raise TypeError('Towers reference case must be a tuple')
            cells = cast(Sequence[object], row)
            if len(cells) != 3:
                raise ValueError(
                    'Towers reference case must have three fields',
                )
            name, p_a, p_b = cells
            if (
                not isinstance(name, str)
                or not finite_real(p_a)
                or not finite_real(p_b)
            ):
                raise ValueError(
                    'Towers reference case contains invalid fields',
                )
            checked_cases.append((name, p_a, p_b))
        sources.append(
            {
                'path': script_path.relative_to(ROOT).as_posix(),
                'sha256': digest(script_path),
            },
        )
        # A fixed nominal 2% threshold is not the same as an OR rule that
        # admits 2% overall. Solve the latter against the reference integral.
        # Validate the scalar quadrature result directly; no synthetic map
        # or unchecked return-type assertion is needed for run_path.
        objective: Callable[[float], float] = lambda q: (
            2 * float(stats.norm.sf(q))
            - checked_reference_joint(joint_tail, q, q, 0.7)
            - 0.02
        )
        cutoff = optimize.brentq(objective, 1.5, 3.0, xtol=1e-13)
        for index, ((name, p_a, p_b), label) in enumerate(
            zip(checked_cases, ('E2', 'E0.1', 'Rare', 'Mixed'), strict=True),
            1,
        ):
            a, b = float(stats.norm.isf(p_a)), float(stats.norm.isf(p_b))
            cases.append(
                {
                    'case_index': index,
                    'case': name,
                    'label': label,
                    'p_a': p_a,
                    'p_b': p_b,
                    'cutoff_a': a,
                    'cutoff_b': b,
                    'theory_joint': checked_reference_joint(
                        joint_tail, a, b, 0.7,
                    ),
                },
            )
        marginal = float(stats.norm.sf(cutoff))
        cases.append(
            {
                'case_index': 5,
                'case': 'calibrated_or',
                'label': 'Calibrated',
                'p_a': marginal,
                'p_b': marginal,
                'cutoff_a': cutoff,
                'cutoff_b': cutoff,
                'theory_joint': checked_reference_joint(
                    joint_tail, cutoff, cutoff, 0.7,
                ),
            },
        )
    return {'project': project, 'sources': sources, 'cases': cases}


# The Hoeflin case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _HoeflinArrayInput(NamedTuple):
    """Immutable hoeflin case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    battery: HoeflinModelCoefficients
    latent: da.Array
    residual: da.Array
    rare_threshold: da.Array


_HoeflinCasePre = Callable[[_HoeflinArrayInput], bool | str]


@dataclass(frozen=True, slots=True)
class DealPolicyHoeflinArrayCase:

    """Immutable named validators for hoeflin array case."""

    pre_trials: _HoeflinCasePre
    pre_replicate: _HoeflinCasePre
    pre_seed: _HoeflinCasePre
    pre_battery: _HoeflinCasePre
    pre_variance: _HoeflinCasePre
    pre_weight: _HoeflinCasePre
    pre_sd: _HoeflinCasePre
    pre_mse: _HoeflinCasePre
    pre_latent: _HoeflinCasePre
    pre_residual: _HoeflinCasePre
    pre_threshold: _HoeflinCasePre
    post_delayed: Callable[[object], bool | str]
    post_key_type: Callable[[Delayed], bool | str]
    post_key_nonempty: Callable[[Delayed], bool | str]
    post_graph: Callable[[Delayed], bool | str]


_DEAL_POLICY_03: Final[DealPolicyHoeflinArrayCase] = (
    DealPolicyHoeflinArrayCase(
        pre_trials=(lambda request: 2 <= request.stream.n <= 1000000),
        pre_replicate=(
            lambda request: 1 <= request.stream.replicate <= len(SEEDS)
        ),
        pre_seed=(lambda request: valid_seed_values((request.stream.seed,))),
        pre_battery=(lambda request: request.battery.battery_size in COUNTS),
        pre_variance=(
            lambda request: request.battery.variance
            == 0.6 + 0.4 / request.battery.battery_size
        ),
        pre_weight=(
            lambda request: request.battery.residual_weight
            == math.sqrt(0.4 / request.battery.battery_size)
        ),
        pre_sd=(
            lambda request: request.battery.sd
            == math.sqrt(request.battery.variance)
        ),
        pre_mse=(
            lambda request: request.battery.mse
            == 1 - 0.6 / request.battery.variance
        ),
        pre_latent=(
            lambda request: cast(object, request.latent.shape)
            == (request.stream.n,)
        ),
        pre_residual=(
            lambda request: cast(object, request.residual.shape)
            == (request.stream.n,)
        ),
        pre_threshold=(
            lambda request: cast(object, request.rare_threshold.shape) == ()
        ),
        post_delayed=(lambda result: isinstance(result, Delayed)),
        post_key_type=(lambda result: isinstance(result.key, str)),
        post_key_nonempty=(lambda result: bool(cast(object, result.key))),
        post_graph=(lambda result: bool(cast(object, result.dask))),
    )
)


@deal.pre(_DEAL_POLICY_03.pre_trials)
@deal.pre(_DEAL_POLICY_03.pre_replicate)
@deal.pre(_DEAL_POLICY_03.pre_seed)
@deal.pre(_DEAL_POLICY_03.pre_battery)
@deal.pre(_DEAL_POLICY_03.pre_variance)
@deal.pre(_DEAL_POLICY_03.pre_weight)
@deal.pre(_DEAL_POLICY_03.pre_sd)
@deal.pre(_DEAL_POLICY_03.pre_mse)
@deal.pre(_DEAL_POLICY_03.pre_latent)
@deal.pre(_DEAL_POLICY_03.pre_residual)
@deal.pre(_DEAL_POLICY_03.pre_threshold)
@deal.post(_DEAL_POLICY_03.post_delayed)
@deal.post(_DEAL_POLICY_03.post_key_type)
@deal.post(_DEAL_POLICY_03.post_key_nonempty)
@deal.post(_DEAL_POLICY_03.post_graph)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
def _hoeflin_array_case(request: _HoeflinArrayInput) -> Delayed:
    """Construct one Hoeflin battery summary without drawing new samples.

    Reuse the shared latent and residual vectors for the given replicate.
    Keep the same score, predictor and reduction graph and return a lazy
    moment_result task. Reject invalid public Dask operation results.
    """
    stream, battery, latent, residual, rare_threshold = request
    n, replicate, seed = stream
    count = battery.battery_size
    # Only the scalar coefficients were precomputed. The vector
    # divisions remain lazy Dask elementwise operations.
    mean_score: object = cast(
        object,
        math.sqrt(0.6) * latent + battery.residual_weight * residual,
    )
    if not isinstance(mean_score, da.Array):
        raise TypeError(
            'Dask mean score must be a public Array object',
        )
    estimate_numerator: object = cast(
        object, math.sqrt(0.6) * mean_score,
    )
    if not isinstance(estimate_numerator, da.Array):
        raise TypeError(
            'Dask estimate numerator must be a public Array object',
        )
    raw_composite: object = cast(
        object, da.divide(mean_score, battery.sd),
    )
    raw_estimate: object = cast(
        object, da.divide(estimate_numerator, battery.variance),
    )
    if not isinstance(raw_composite, da.Array) or not isinstance(
        raw_estimate, da.Array,
    ):
        raise TypeError(
            'Dask vector division must return public Array objects',
        )
    composite, estimate = raw_composite, raw_estimate
    meta = {
        'project': PROJECTS[0],
        'replicate': replicate,
        'seed': seed,
        'n_samples': n,
        'n': count,
        'theory_mean': 0.0,
        'theory_variance': 1.0,
        'theory_sd': battery.sd,
        'theory_mse': battery.mse,
    }
    raw_masks = (
        cast(object, composite > 2),
        cast(object, composite > 3),
        cast(object, composite > rare_threshold),
    )
    if not all(isinstance(mask, da.Array) for mask in raw_masks):
        raise TypeError(
            'Dask exceedance masks must be public Array objects',
        )
    counts = tuple(
        _ARRAY_SUM(mask)
        for mask in cast(tuple[da.Array, ...], raw_masks)
    )
    squared_error: object = cast(object, (estimate - latent) ** 2)
    if not isinstance(squared_error, da.Array):
        raise TypeError(
            'Dask squared error must be a public Array object',
        )
    moments = (
        _ARRAY_MEAN(composite),
        _ARRAY_SAMPLE_VAR(composite),
        _ARRAY_MEAN(squared_error),
    )
    if not all(
        isinstance(value, da.Array) for value in (*moments, *counts)
    ):
        raise TypeError(
            'Dask reductions must return public Array objects',
        )
    raw_row: object = delayed(moment_result)(meta, *moments, counts)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# Typed predicates for graph_hoeflin; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphHoeflin:

    """Immutable named validators for graph hoeflin."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_04: Callable[[GraphConfig], bool | str]
    ensure_05: Callable[[GraphConfig, object], bool | str]
    ensure_06: Callable[[GraphConfig, list[Delayed]], bool | str]
    pre_09: Callable[[GraphConfig], bool | str]
    pre_10: Callable[[GraphConfig], bool | str]
    ensure_11: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_12: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_04: Final[DealPolicyGraphHoeflin] = DealPolicyGraphHoeflin(
    pre_01=(
        lambda config: isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    ),
    pre_02=(
        lambda config: exact_python_int(config['trials'])
        and 2 <= config['trials'] <= 1000000
    ),
    pre_03=(
        lambda config: exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    ),
    pre_04=(lambda config: len(set(config['seeds'])) == len(config['seeds'])),
    ensure_05=(
        lambda config, result: isinstance(result, list)
        and bool(cast(Sequence[object], result))
        and all(
            (
                isinstance(item, Delayed)
                for item in cast(Sequence[object], result)
            ),
        )
    ),
    ensure_06=(
        lambda config, result: len(result)
        == len(config['seeds']) * len(COUNTS)
    ),
    pre_09=(lambda config: valid_seed_values(config['seeds'])),
    pre_10=(lambda config: 1 <= len(config['seeds']) <= len(SEEDS)),
    ensure_11=(
        lambda config, result: all(
            (isinstance(row.key, str) and bool(row.key) for row in result),
        )
    ),
    ensure_12=(
        lambda config, result: len({row.key for row in result}) == len(result)
    ),
    ensure_13=(
        lambda config, result: all(
            (bool(cast(object, row.dask)) for row in result),
        )
    ),
    ensure_14=(lambda config, result: len(result) % len(COUNTS) == 0),
    ensure_15=(lambda config, result: len(result) >= len(COUNTS)),
)


@deal.pre(_DEAL_POLICY_04.pre_01)
@deal.pre(_DEAL_POLICY_04.pre_02)
@deal.pre(_DEAL_POLICY_04.pre_03)
@deal.pre(_DEAL_POLICY_04.pre_04)
@deal.ensure(_DEAL_POLICY_04.ensure_05)
@deal.ensure(_DEAL_POLICY_04.ensure_06)
@deal.has('network', 'read', 'import', 'random')
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.pre(_DEAL_POLICY_04.pre_09)
@deal.pre(_DEAL_POLICY_04.pre_10)
@deal.ensure(_DEAL_POLICY_04.ensure_11)
@deal.ensure(_DEAL_POLICY_04.ensure_12)
@deal.ensure(_DEAL_POLICY_04.ensure_13)
@deal.ensure(_DEAL_POLICY_04.ensure_14)
@deal.ensure(_DEAL_POLICY_04.ensure_15)
def graph_hoeflin(config: GraphConfig) -> list[Delayed]:
    """Construct the exact Gaussian aggregate law with common random numbers.

    Under joint normality, a mean of N residuals has the same distribution as
    E/sqrt(N). This permits N=1000 without materializing a billion individual
    tests. Shared G/E couples the eight marginal experiments; the eight rows
    are not eight independent replications of rare-tail evidence.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    threshold_task: object = delayed(stats.norm.isf)(1e-6)
    if not isinstance(threshold_task, Delayed):
        raise TypeError('Dask threshold must be a Delayed node')
    rare_threshold = _SCALAR_ARRAY(threshold_task)
    if not isinstance(rare_threshold, da.Array):
        raise TypeError('Dask threshold must be a public Array object')
    for replicate, seed in enumerate(config['seeds'], 1):
        generator = _NEW_GENERATOR(seed)
        if not isinstance(generator, _NormalGenerator) or not callable(
            generator.standard_normal,
        ):
            raise TypeError('Dask generator must expose standard_normal')
        # Retain both stateful draws, their order and the exact chunk size.
        # Validate the lazy result class without executing any graph.
        latent = generator.standard_normal(n, chunks=chunk)
        residual = generator.standard_normal(n, chunks=chunk)
        if not isinstance(latent, da.Array) or not isinstance(
            residual, da.Array,
        ):
            raise TypeError(
                'Dask standard_normal must return public Array objects',
            )
        stream = _ArrayReplicate(n, replicate, seed)
        for battery in HOEFLIN_MODEL_COEFFICIENTS:
            rows.append(
                _hoeflin_array_case(
                    _HoeflinArrayInput(
                        stream, battery, latent, residual, rare_threshold,
                    ),
                ),
            )
    return rows


# The Towers case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _TowersArrayInput(NamedTuple):
    """Immutable towers case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    case_table: Delayed
    select: Callable[[Delayed, str | int], object]
    case_index: int
    x: da.Array
    y: da.Array


_TowersCasePre = Callable[[_TowersArrayInput], bool | str]


@dataclass(frozen=True, slots=True)
class DealPolicyTowersArrayCase:

    """Immutable named validators for towers array case."""

    pre_trials: _TowersCasePre
    pre_replicate: _TowersCasePre
    pre_seed: _TowersCasePre
    pre_index: _TowersCasePre
    pre_cases: _TowersCasePre
    pre_case_key: _TowersCasePre
    pre_case_graph: _TowersCasePre
    pre_select: _TowersCasePre
    pre_first: _TowersCasePre
    pre_second: _TowersCasePre
    post_delayed: Callable[[object], bool | str]
    post_key_type: Callable[[Delayed], bool | str]
    post_key_nonempty: Callable[[Delayed], bool | str]
    post_graph: Callable[[Delayed], bool | str]


_DEAL_POLICY_05: Final[DealPolicyTowersArrayCase] = DealPolicyTowersArrayCase(
    pre_trials=(lambda request: 2 <= request.stream.n <= 1000000),
    pre_replicate=(
        lambda request: 1 <= request.stream.replicate <= len(SEEDS)
    ),
    pre_seed=(lambda request: valid_seed_values((request.stream.seed,))),
    pre_index=(lambda request: 0 <= request.case_index < 5),
    # Delayed is callable and has dynamic attributes. Access the typed second
    # tuple slot (case_table) directly to avoid descriptor-style inference.
    pre_cases=(lambda request: bool(cast(object, request[1].dask))),
    pre_case_key=(
        lambda request: isinstance((key := cast(object, request[1].key)), str)
        and bool(key)
    ),
    pre_case_graph=(
        lambda request: cast(object, request.x.chunks)
        == cast(object, request.y.chunks)
    ),
    pre_select=(lambda request: callable(request.select)),
    pre_first=(
        lambda request: cast(object, request.x.shape) == (request.stream.n,)
    ),
    pre_second=(
        lambda request: cast(object, request.y.shape) == (request.stream.n,)
    ),
    post_delayed=(lambda result: isinstance(result, Delayed)),
    post_key_type=(lambda result: isinstance(result.key, str)),
    post_key_nonempty=(lambda result: bool(cast(object, result.key))),
    post_graph=(lambda result: bool(cast(object, result.dask))),
)


@deal.pre(_DEAL_POLICY_05.pre_trials)
@deal.pre(_DEAL_POLICY_05.pre_replicate)
@deal.pre(_DEAL_POLICY_05.pre_seed)
@deal.pre(_DEAL_POLICY_05.pre_index)
@deal.pre(_DEAL_POLICY_05.pre_cases)
@deal.pre(_DEAL_POLICY_05.pre_case_key)
@deal.pre(_DEAL_POLICY_05.pre_case_graph)
@deal.pre(_DEAL_POLICY_05.pre_select)
@deal.pre(_DEAL_POLICY_05.pre_first)
@deal.pre(_DEAL_POLICY_05.pre_second)
@deal.post(_DEAL_POLICY_05.post_delayed)
@deal.post(_DEAL_POLICY_05.post_key_type)
@deal.post(_DEAL_POLICY_05.post_key_nonempty)
@deal.post(_DEAL_POLICY_05.post_graph)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
def _towers_array_case(request: _TowersArrayInput) -> Delayed:
    """Construct one disjoint event partition for a shared correlated pair.

    Keep every threshold and analytic case field as a delayed projection.
    Reuse the existing two arrays and their derived seed metadata; return
    a lazy event_result task, never a resolved reference or event count.
    """
    stream, cases, select, index, x, y = request
    n, replicate, seed = stream
    raw_case: object = select(cases, index)
    if not isinstance(raw_case, Delayed):
        raise TypeError('Dask reference case must be a Delayed node')
    case = raw_case
    # Scalar thresholds remain lazy graph dependencies of every event
    # classification; reading/integrating references is a Dask task.
    cutoff_a: object = select(case, 'cutoff_a')
    cutoff_b: object = select(case, 'cutoff_b')
    if not isinstance(cutoff_a, Delayed) or not isinstance(
        cutoff_b, Delayed,
    ):
        raise TypeError(
            'Dask reference thresholds must be Delayed nodes',
        )
    a = _SCALAR_ARRAY(cutoff_a)
    b = _SCALAR_ARRAY(cutoff_b)
    if not isinstance(a, da.Array) or not isinstance(b, da.Array):
        raise TypeError('Dask thresholds must be public Array objects')
    above_a, above_b = cast(object, x > a), cast(object, y > b)
    if not isinstance(above_a, da.Array) or not isinstance(
        above_b, da.Array,
    ):
        raise TypeError('Dask admissions must be public Array objects')
    raw_cells = (
        cast(object, ~above_a & ~above_b),
        cast(object, above_a & ~above_b),
        cast(object, ~above_a & above_b),
        cast(object, above_a & above_b),
    )
    if not all(isinstance(cell, da.Array) for cell in raw_cells):
        raise TypeError(
            'Dask event masks must be public Array objects',
        )
    counts = tuple(
        _ARRAY_SUM(cell)
        for cell in cast(tuple[da.Array, ...], raw_cells)
    )
    if not all(isinstance(value, da.Array) for value in counts):
        raise TypeError(
            'Dask event counts must be public Array objects',
        )
    # The graph-stage record contains immediate identifiers and
    # delayed reference projections, not just scalar str/int values.
    # Dask resolves the nested mapping before event_result executes.
    meta: dict[str, object] = {
        'project': PROJECTS[1],
        'replicate': replicate,
        'seed': seed + 1000,
        'n_samples': n,
    }
    projections = {
        key: select(case, key)
        for key in (
            'case_index',
            'label',
            'p_a',
            'p_b',
            'theory_joint',
            'cutoff_a',
            'cutoff_b',
        )
    }
    if not all(
        isinstance(value, Delayed) for value in projections.values()
    ):
        raise TypeError('Dask case projections must be Delayed nodes')
    meta.update(projections)
    raw_row: object = delayed(event_result)(meta, counts)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# Typed predicates for graph_towers; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowers:

    """Immutable named validators for graph towers."""

    pre_01: Callable[[object, Delayed], bool | str]
    pre_02: Callable[[GraphConfig, Delayed], bool | str]
    pre_03: Callable[[GraphConfig, Delayed], bool | str]
    pre_04: Callable[[GraphConfig, Delayed], bool | str]
    pre_05: Callable[[GraphConfig, object], bool | str]
    ensure_06: Callable[[GraphConfig, Delayed, object], bool | str]
    ensure_07: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    pre_10: Callable[[GraphConfig, Delayed], bool | str]
    pre_11: Callable[[GraphConfig, Delayed], bool | str]
    ensure_12: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]


_DEAL_POLICY_06: Final[DealPolicyGraphTowers] = DealPolicyGraphTowers(
    pre_01=(
        lambda config, reference: isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    ),
    pre_02=(
        lambda config, reference: exact_python_int(config['trials'])
        and 2 <= config['trials'] <= 1000000
    ),
    pre_03=(
        lambda config, reference: exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    ),
    pre_04=(
        lambda config, reference: bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    ),
    # The runtime class check accepts an arbitrary object before any domain
    # check.
    pre_05=(lambda config, reference: isinstance(reference, Delayed)),
    ensure_06=(
        lambda config, reference, result: isinstance(result, list)
        and all(
            (
                isinstance(item, Delayed)
                for item in cast(Sequence[object], result)
            ),
        )
    ),
    ensure_07=(
        lambda config, reference, result: len(result)
        == 5 * len(config['seeds'])
    ),
    pre_10=(lambda config, reference: valid_seed_values(config['seeds'])),
    pre_11=(lambda config, reference: 1 <= len(config['seeds']) <= len(SEEDS)),
    ensure_12=(
        lambda config, reference, result: all(
            (isinstance(row.key, str) and bool(row.key) for row in result),
        )
    ),
    ensure_13=(
        lambda config, reference, result: len({row.key for row in result})
        == len(result)
    ),
    ensure_14=(lambda config, reference, result: len(result) % 5 == 0),
    ensure_15=(lambda config, reference, result: bool(result)),
)


@deal.pre(_DEAL_POLICY_06.pre_01)
@deal.pre(_DEAL_POLICY_06.pre_02)
@deal.pre(_DEAL_POLICY_06.pre_03)
@deal.pre(_DEAL_POLICY_06.pre_04)
@deal.pre(_DEAL_POLICY_06.pre_05)
@deal.ensure(_DEAL_POLICY_06.ensure_06)
@deal.ensure(_DEAL_POLICY_06.ensure_07)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
@deal.pre(_DEAL_POLICY_06.pre_10)
@deal.pre(_DEAL_POLICY_06.pre_11)
@deal.ensure(_DEAL_POLICY_06.ensure_12)
@deal.ensure(_DEAL_POLICY_06.ensure_13)
@deal.ensure(_DEAL_POLICY_06.ensure_14)
@deal.ensure(_DEAL_POLICY_06.ensure_15)
def graph_towers(config: GraphConfig, reference: Delayed) -> list[Delayed]:
    """Count disjoint event cells on shared correlated Dask random arrays."""
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    # Explicit pure delayed projections replace dynamic Delayed indexing.
    # Neither the reference integration nor its item lookups execute here.
    # Use the same shared reference dependency for every case and replicate.
    select: Callable[[Delayed, str | int], object] = delayed(
        getitem, pure=True,
    )
    raw_cases: object = select(reference, 'cases')
    if not isinstance(raw_cases, Delayed):
        raise TypeError('Dask reference cases must be a Delayed node')
    cases = raw_cases
    for replicate, seed in enumerate(config['seeds'], 1):
        generator = _NEW_GENERATOR(seed + 1000)
        if not isinstance(generator, _NormalGenerator) or not callable(
            generator.standard_normal,
        ):
            raise TypeError('Dask generator must expose standard_normal')
        x = generator.standard_normal(n, chunks=chunk)
        independent = generator.standard_normal(n, chunks=chunk)
        if not isinstance(x, da.Array) or not isinstance(
            independent, da.Array,
        ):
            raise TypeError(
                'Dask standard_normal must return public Array objects',
            )
        # This fixed coefficient is computed on the driver; the correlated
        # pair itself remains a lazy array built from the original draws.
        raw_y: object = cast(
            object, 0.7 * x + math.sqrt(1 - 0.7**2) * independent,
        )
        if not isinstance(raw_y, da.Array):
            raise TypeError('Dask correlation must return a public Array')
        y = raw_y
        stream = _ArrayReplicate(n, replicate, seed)
        for index in range(5):
            rows.append(
                _towers_array_case(
                    _TowersArrayInput(stream, cases, select, index, x, y),
                ),
            )
    return rows


class _SequentialModeInput(NamedTuple):
    """One finite or limiting law and its already built lazy score array."""

    stream: _ArrayReplicate
    r: int
    case: SequentialCaseCoefficients
    mode: Literal['population', 'conditional']
    values: da.Array
    mean: float
    variance: float


_SequentialModePre = Callable[[_SequentialModeInput], bool | str]


# Each obligation protects immediate stream identifiers, the mathematical
# mode and its published theory metadata, or the lazy array/task boundary.
@dataclass(frozen=True, slots=True)
class DealPolicySequentialModeTask:

    """Immutable named validators for sequential mode task."""

    trials: _SequentialModePre
    replicate: _SequentialModePre
    seed: _SequentialModePre
    initial: _SequentialModePre
    future: _SequentialModePre
    label: _SequentialModePre
    mean: _SequentialModePre
    variance: _SequentialModePre
    mean_finite: _SequentialModePre
    variance_domain: _SequentialModePre
    array_shape: _SequentialModePre
    return_type: Callable[[object], bool | str]
    return_key: Callable[[Delayed], bool | str]
    return_graph: Callable[[Delayed], bool | str]


_DEAL_POLICY_07: Final[DealPolicySequentialModeTask] = (
    DealPolicySequentialModeTask(
        trials=(lambda request: 2 <= request.stream.n <= 1000000),
        replicate=(
            lambda request: 1 <= request.stream.replicate <= len(SEEDS)
        ),
        seed=(lambda request: valid_seed_values((request.stream.seed,))),
        initial=(lambda request: request.r in (1, 2, 3)),
        future=(lambda request: request.case.k in (1, 2, 10, 0)),
        label=(lambda request: request.mode in ('population', 'conditional')),
        mean=(
            lambda request: request.mean
            == (0.0 if request.mode == 'population' else request.case.mean)
        ),
        variance=(
            lambda request: request.variance
            == (
                request.case.population_variance
                if request.mode == 'population'
                else request.case.conditional_variance
            )
        ),
        mean_finite=(lambda request: math.isfinite(request.mean)),
        variance_domain=(lambda request: 0 < request.variance <= 1),
        array_shape=(
            lambda request: cast(object, request.values.shape)
            == (request.stream.n,)
        ),
        return_type=(lambda result: isinstance(result, Delayed)),
        return_key=(
            lambda result: isinstance(result.key, str) and bool(result.key)
        ),
        return_graph=(lambda result: bool(cast(object, result.dask))),
    )
)


@deal.pre(_DEAL_POLICY_07.trials)
@deal.pre(_DEAL_POLICY_07.replicate)
@deal.pre(_DEAL_POLICY_07.seed)
@deal.pre(_DEAL_POLICY_07.initial)
@deal.pre(_DEAL_POLICY_07.future)
@deal.pre(_DEAL_POLICY_07.label)
@deal.pre(_DEAL_POLICY_07.mean)
@deal.pre(_DEAL_POLICY_07.variance)
@deal.pre(_DEAL_POLICY_07.mean_finite)
@deal.pre(_DEAL_POLICY_07.variance_domain)
@deal.pre(_DEAL_POLICY_07.array_shape)
@deal.post(_DEAL_POLICY_07.return_type)
@deal.post(_DEAL_POLICY_07.return_key)
@deal.post(_DEAL_POLICY_07.return_graph)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
def _sequential_mode_task(request: _SequentialModeInput) -> Delayed:
    """Build exactly one moment task for the specified sequential law.

    Retain the previous immediate identifiers, seed offset, mode suffix,
    theoretical quantities, lazy reductions and nominal result checks.
    This boundary neither computes the score array nor changes its samples.
    """
    stream, r, case, mode, values, mean, variance = request
    n, replicate, seed = stream
    k = case.k
    meta = {
        'project': PROJECTS[2],
        'replicate': replicate,
        'seed': seed + 2000 + 100 * r,
        'n_samples': n,
        'r': r,
        'k': k,
        'mode': mode + ('_limit' if k == 0 else ''),
        'theory_mean': mean,
        'theory_variance': variance,
    }
    moments = (_ARRAY_MEAN(values), _ARRAY_SAMPLE_VAR(values))
    if not all(
        isinstance(value, da.Array) for value in moments
    ):
        raise TypeError(
            'Dask reductions must return public Array objects',
        )
    raw_row: object = delayed(moment_result)(meta, *moments)
    if not isinstance(raw_row, Delayed):
        raise TypeError('Dask summary must be a Delayed node')
    return raw_row


# The sequential case boundary builds a single case,
# using only existing lazy arrays and immediate model identifiers.
# Typed predicates inspect graph metadata, never materialized samples.
class _SequentialArrayInput(NamedTuple):
    """Immutable sequential case inputs for one lazy array summary."""

    stream: _ArrayReplicate
    initial: SequentialInitialCoefficients
    case: SequentialCaseCoefficients
    latent: da.Array
    population_noise: da.Array
    future_noise: da.Array
    posterior: da.Array


_SequentialCasePre = Callable[[_SequentialArrayInput], bool | str]


@dataclass(frozen=True, slots=True)
class DealPolicySequentialArrayCase:

    """Immutable named validators for sequential array case."""

    pre_trials: _SequentialCasePre
    pre_replicate: _SequentialCasePre
    pre_seed: _SequentialCasePre
    pre_initial: _SequentialCasePre
    pre_case: _SequentialCasePre
    pre_future: _SequentialCasePre
    pre_mean: _SequentialCasePre
    pre_population_variance: _SequentialCasePre
    pre_conditional_variance: _SequentialCasePre
    pre_latent: _SequentialCasePre
    pre_population_noise: _SequentialCasePre
    pre_future_noise: _SequentialCasePre
    pre_posterior: _SequentialCasePre
    post_rows: Callable[[object], bool | str]
    post_paired: Callable[[list[Delayed]], bool | str]
    post_key: Callable[[list[Delayed]], bool | str]
    post_distinct: Callable[[list[Delayed]], bool | str]
    post_graph: Callable[[list[Delayed]], bool | str]


_DEAL_POLICY_08: Final[DealPolicySequentialArrayCase] = (
    DealPolicySequentialArrayCase(
        pre_trials=(lambda request: 2 <= request.stream.n <= 1000000),
        pre_replicate=(
            lambda request: 1 <= request.stream.replicate <= len(SEEDS)
        ),
        pre_seed=(lambda request: valid_seed_values((request.stream.seed,))),
        pre_initial=(lambda request: request.initial.r in (1, 2, 3)),
        pre_case=(lambda request: request.case in request.initial.cases),
        pre_future=(lambda request: request.case.k in (1, 2, 10, 0)),
        pre_mean=(lambda request: math.isfinite(request.case.mean)),
        pre_population_variance=(
            lambda request: 0 < request.case.population_variance <= 1
        ),
        pre_conditional_variance=(
            lambda request: 0
            < request.case.conditional_variance
            <= request.case.population_variance
        ),
        pre_latent=(
            lambda request: cast(object, request.latent.shape)
            == (request.stream.n,)
        ),
        pre_population_noise=(
            lambda request: cast(object, request.population_noise.shape)
            == (request.stream.n, request.initial.r + 10)
        ),
        pre_future_noise=(
            lambda request: cast(object, request.future_noise.shape)
            == (request.stream.n, 10)
        ),
        pre_posterior=(
            lambda request: cast(object, request.posterior.shape)
            == (request.stream.n,)
        ),
        post_rows=(
            lambda result: isinstance(result, list)
            and all(
                (
                    isinstance(row, Delayed)
                    for row in cast(Sequence[object], result)
                ),
            )
        ),
        post_paired=(lambda result: len(result) == 2),
        post_key=(
            lambda result: all(
                (isinstance(row.key, str) and bool(row.key) for row in result),
            )
        ),
        post_distinct=(lambda result: len({row.key for row in result}) == 2),
        post_graph=(
            lambda result: all(
                (bool(cast(object, row.dask)) for row in result),
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_08.pre_trials)
@deal.pre(_DEAL_POLICY_08.pre_replicate)
@deal.pre(_DEAL_POLICY_08.pre_seed)
@deal.pre(_DEAL_POLICY_08.pre_initial)
@deal.pre(_DEAL_POLICY_08.pre_case)
@deal.pre(_DEAL_POLICY_08.pre_future)
@deal.pre(_DEAL_POLICY_08.pre_mean)
@deal.pre(_DEAL_POLICY_08.pre_population_variance)
@deal.pre(_DEAL_POLICY_08.pre_conditional_variance)
@deal.pre(_DEAL_POLICY_08.pre_latent)
@deal.pre(_DEAL_POLICY_08.pre_population_noise)
@deal.pre(_DEAL_POLICY_08.pre_future_noise)
@deal.pre(_DEAL_POLICY_08.pre_posterior)
@deal.post(_DEAL_POLICY_08.post_rows)
@deal.post(_DEAL_POLICY_08.post_paired)
@deal.post(_DEAL_POLICY_08.post_key)
@deal.post(_DEAL_POLICY_08.post_distinct)
@deal.post(_DEAL_POLICY_08.post_graph)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
def _sequential_array_case(request: _SequentialArrayInput) -> list[Delayed]:
    """Construct the population and conditional tasks for one future count.

    Share the original latent, posterior and noise arrays. The zero-count
    case denotes the limit law; finite cases retain the original slicing,
    row reductions and division. Return two lazy moment summaries in order.
    """
    (
        stream,
        initial,
        case,
        latent,
        population_noise,
        future_noise,
        posterior,
    ) = request
    r = initial.r
    k = case.k
    total = r + k
    if k:
        population_slice: object = cast(
            object, population_noise[:, :total],
        )
        future_slice: object = cast(object, future_noise[:, :k])
        if not isinstance(
            population_slice, da.Array,
        ) or not isinstance(future_slice, da.Array):
            raise TypeError(
                'Dask score slices must be public Array objects',
            )
        population_mean = _ARRAY_ROW_MEAN(population_slice)
        future_sum = _ARRAY_ROW_SUM(future_slice)
        if not isinstance(
            population_mean, da.Array,
        ) or not isinstance(future_sum, da.Array):
            raise TypeError(
                'Dask row reductions must be public Array objects',
            )
        raw_population: object = cast(
            object,
            math.sqrt(0.6) * latent
            + math.sqrt(0.4) * population_mean,
        )
        conditional_numerator: object = cast(
            object,
            r * STANDARDIZED_INITIAL_SCORE
            + k * math.sqrt(0.6) * posterior
            + math.sqrt(0.4) * future_sum,
        )
        if not isinstance(conditional_numerator, da.Array):
            raise TypeError(
                'Dask conditional numerator must be a public '
                'Array object',
            )
        raw_conditional: object = cast(
            object, da.divide(conditional_numerator, total),
        )
    else:
        raw_population = cast(object, math.sqrt(0.6) * latent)
        raw_conditional = cast(object, math.sqrt(0.6) * posterior)
    if not isinstance(raw_population, da.Array) or not isinstance(
        raw_conditional, da.Array,
    ):
        raise TypeError(
            'Dask sequential scores must be public Array objects',
        )
    population, conditional = raw_population, raw_conditional
    # These two laws are fixed, not an open-ended list of cases. Construct
    # the two lazy tasks explicitly, in the original population/conditional
    # order. The cardinality is visible to the static linter as well as Deal.
    return [
        _sequential_mode_task(
            _SequentialModeInput(
                stream, r, case, 'population', population,
                0.0, case.population_variance,
            ),
        ),
        _sequential_mode_task(
            _SequentialModeInput(
                stream, r, case, 'conditional', conditional,
                case.mean, case.conditional_variance,
            ),
        ),
    ]


# Typed predicates for graph_sequential; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphSequential:

    """Immutable named validators for graph sequential."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_04: Callable[[GraphConfig], bool | str]
    ensure_05: Callable[[GraphConfig, object], bool | str]
    ensure_06: Callable[[GraphConfig, list[Delayed]], bool | str]
    pre_09: Callable[[GraphConfig], bool | str]
    pre_10: Callable[[GraphConfig], bool | str]
    ensure_11: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_12: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_09: Final[DealPolicyGraphSequential] = DealPolicyGraphSequential(
    pre_01=(
        lambda config: isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    ),
    pre_02=(
        lambda config: exact_python_int(config['trials'])
        and 2 <= config['trials'] <= 1000000
    ),
    pre_03=(
        lambda config: exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    ),
    pre_04=(
        lambda config: bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    ),
    ensure_05=(
        lambda config, result: isinstance(result, list)
        and all(
            (
                isinstance(item, Delayed)
                for item in cast(Sequence[object], result)
            ),
        )
    ),
    ensure_06=(
        lambda config, result: len(result) == 24 * len(config['seeds'])
    ),
    pre_09=(lambda config: valid_seed_values(config['seeds'])),
    pre_10=(lambda config: 1 <= len(config['seeds']) <= len(SEEDS)),
    ensure_11=(
        lambda config, result: all(
            (isinstance(row.key, str) and bool(row.key) for row in result),
        )
    ),
    ensure_12=(
        lambda config, result: len({row.key for row in result}) == len(result)
    ),
    ensure_13=(lambda config, result: len(result) % 24 == 0),
    ensure_14=(lambda config, result: bool(result)),
    ensure_15=(lambda config, result: len(result) >= 24),
)


@deal.pre(_DEAL_POLICY_09.pre_01)
@deal.pre(_DEAL_POLICY_09.pre_02)
@deal.pre(_DEAL_POLICY_09.pre_03)
@deal.pre(_DEAL_POLICY_09.pre_04)
@deal.ensure(_DEAL_POLICY_09.ensure_05)
@deal.ensure(_DEAL_POLICY_09.ensure_06)
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
@deal.has('network', 'read', 'import', 'random')
@deal.pre(_DEAL_POLICY_09.pre_09)
@deal.pre(_DEAL_POLICY_09.pre_10)
@deal.ensure(_DEAL_POLICY_09.ensure_11)
@deal.ensure(_DEAL_POLICY_09.ensure_12)
@deal.ensure(_DEAL_POLICY_09.ensure_13)
@deal.ensure(_DEAL_POLICY_09.ensure_14)
@deal.ensure(_DEAL_POLICY_09.ensure_15)
def graph_sequential(config: GraphConfig) -> list[Delayed]:
    """Generate full finite test/future vectors, plus limiting latent laws.

    Conditional sampling draws the posterior common factor directly. Rejecting
    unconditioned draws until r exact IQ values are 150 would fail for a
    continuous model. Finite vectors supply an independent implementation of
    a separate implementation using maintained Gaussian algebra.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    n, chunk = config['trials'], config['chunk']
    for replicate, seed in enumerate(config['seeds'], 1):
        for initial in SEQUENTIAL_MODEL_COEFFICIENTS:
            r = initial.r
            generator = _NEW_GENERATOR(seed + 2000 + 100 * r)
            if not isinstance(generator, _NormalGenerator) or not callable(
                generator.standard_normal,
            ):
                raise TypeError('Dask generator must expose standard_normal')
            # Preserve all three draws from the same stateful generator,
            # including their order, sizes and two-dimensional chunk shapes.
            latent = generator.standard_normal(n, chunks=chunk)
            population_noise = generator.standard_normal(
                (n, r + 10), chunks=(chunk, r + 10),
            )
            future_noise = generator.standard_normal(
                (n, 10), chunks=(chunk, 10),
            )
            if (
                not isinstance(latent, da.Array)
                or not isinstance(population_noise, da.Array)
                or not isinstance(future_noise, da.Array)
            ):
                raise TypeError(
                    'Dask standard_normal must return public Array objects',
                )
            # The ordered case records include the posterior factor and
            # theoretical moments, independent of these random arrays.
            posterior: object = cast(
                object, initial.posterior_mean + initial.posterior_sd * latent,
            )
            if not isinstance(posterior, da.Array):
                raise TypeError(
                    'Dask posterior factor must be a public Array object',
                )
            stream = _ArrayReplicate(n, replicate, seed)
            for case in initial.cases:
                rows.extend(
                    _sequential_array_case(
                        _SequentialArrayInput(
                            stream, initial, case, latent, population_noise,
                            future_noise, posterior,
                        ),
                    ),
                )
    return rows


# Typed predicates for block_sizes; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyBlockSizes:

    """Immutable named validators for block sizes."""

    pre_01: Callable[[int, int], bool | str]
    pre_02: Callable[[int, int], bool | str]
    pre_03: Callable[[int, int], bool | str]
    post_04: Callable[[list[int]], bool | str]
    post_05: Callable[[list[int]], bool | str]
    ensure_06: Callable[[int, int, list[int]], bool | str]
    ensure_07: Callable[[int, int, list[int]], bool | str]
    ensure_08: Callable[[int, int, list[int]], bool | str]
    ensure_09: Callable[[int, int, list[int]], bool | str]
    ensure_10: Callable[[int, int, list[int]], bool | str]
    ensure_11: Callable[[int, int, list[int]], bool | str]
    ensure_14: Callable[[int, int, list[int]], bool | str]
    ensure_15: Callable[[int, int, list[int]], bool | str]


_DEAL_POLICY_10: Final[DealPolicyBlockSizes] = DealPolicyBlockSizes(
    pre_01=(
        lambda trials, chunk: exact_python_int(trials)
        and 2 <= trials <= 100000000
    ),
    pre_02=(
        lambda trials, chunk: exact_python_int(chunk) and 1 <= chunk <= 2000000
    ),
    pre_03=(lambda trials, chunk: (trials + chunk - 1) // chunk <= 1024),
    post_04=(
        lambda result: isinstance(cast(object, result), list) and bool(result)
    ),
    post_05=(
        lambda result: all(
            (exact_python_int(value) and value >= 1 for value in result),
        )
    ),
    ensure_06=(lambda trials, chunk, result: sum(result) == trials),
    ensure_07=(lambda trials, chunk, result: max(result) <= chunk),
    ensure_08=(
        lambda trials, chunk, result: len(result)
        == (trials + chunk - 1) // chunk
    ),
    ensure_09=(
        lambda trials, chunk, result: all(
            (value == chunk for value in result[:-1]),
        )
    ),
    ensure_10=(
        lambda trials, chunk, result: result[-1]
        == trials - chunk * (len(result) - 1)
    ),
    ensure_11=(
        lambda trials, chunk, result: all(
            (value <= trials for value in result),
        )
    ),
    ensure_14=(lambda trials, chunk, result: 1 <= len(result) <= 1024),
    ensure_15=(
        lambda trials, chunk, result: 1 <= result[-1] <= min(trials, chunk)
    ),
)


@deal.pre(_DEAL_POLICY_10.pre_01)
@deal.pre(_DEAL_POLICY_10.pre_02)
@deal.pre(_DEAL_POLICY_10.pre_03)
@deal.post(_DEAL_POLICY_10.post_04)
@deal.post(_DEAL_POLICY_10.post_05)
@deal.ensure(_DEAL_POLICY_10.ensure_06)
@deal.ensure(_DEAL_POLICY_10.ensure_07)
@deal.ensure(_DEAL_POLICY_10.ensure_08)
@deal.ensure(_DEAL_POLICY_10.ensure_09)
@deal.ensure(_DEAL_POLICY_10.ensure_10)
@deal.ensure(_DEAL_POLICY_10.ensure_11)
@deal.raises()
@deal.has('network')
@deal.ensure(_DEAL_POLICY_10.ensure_14)
@deal.ensure(_DEAL_POLICY_10.ensure_15)
def block_sizes(trials: int, chunk: int) -> list[int]:
    """Partition a single replicate into bounded-size, ordered sample blocks.

    Every sample contributes to exactly one block. Block index, not task
    completion order, addresses each independently seeded PRNG substream.
    """
    return [min(chunk, trials - start) for start in range(0, trials, chunk)]


# Typed predicates for graph_hoeflin_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphHoeflinBlocks:

    """Immutable named validators for graph hoeflin blocks."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_04: Callable[[GraphConfig], bool | str]
    pre_05: Callable[[GraphConfig], bool | str]
    pre_06: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]
    ensure_08: Callable[[GraphConfig, Sequence[object]], bool | str]
    ensure_09: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_10: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_11: Final[DealPolicyGraphHoeflinBlocks] = (
    DealPolicyGraphHoeflinBlocks(
        pre_01=(
            lambda config: isinstance(config, dict)
            and {'trials', 'chunk', 'seeds'}
            <= cast(Mapping[object, object], config).keys()
        ),
        pre_02=(
            lambda config: exact_python_int(config['trials'])
            and 2 <= config['trials'] <= 100000000
        ),
        pre_03=(
            lambda config: exact_python_int(config['chunk'])
            and 1 <= config['chunk'] <= 2000000
        ),
        pre_04=(
            lambda config: bool(config['seeds'])
            and len(set(config['seeds'])) == len(config['seeds'])
        ),
        pre_05=(lambda config: valid_seed_values(config['seeds'])),
        pre_06=(
            lambda config: (config['trials'] + config['chunk'] - 1)
            // config['chunk']
            <= 1024
        ),
        ensure_07=(
            lambda config, result: isinstance(result, list)
            and len(cast(Sequence[object], result))
            == len(config['seeds']) * len(COUNTS)
        ),
        ensure_08=(
            lambda config, result: all(
                (isinstance(row, Delayed) for row in result),
            )
        ),
        ensure_09=(
            lambda config, result: len({row.key for row in result})
            == len(result)
        ),
        ensure_10=(lambda config, result: all(row.key for row in result)),
        ensure_13=(lambda config, result: len(result) >= len(COUNTS)),
        ensure_14=(
            lambda config, result: all(
                (isinstance(row.key, str) for row in result),
            )
        ),
        ensure_15=(lambda config, result: len(result) % len(COUNTS) == 0),
    )
)


@deal.pre(_DEAL_POLICY_11.pre_01)
@deal.pre(_DEAL_POLICY_11.pre_02)
@deal.pre(_DEAL_POLICY_11.pre_03)
@deal.pre(_DEAL_POLICY_11.pre_04)
@deal.pre(_DEAL_POLICY_11.pre_05)
@deal.pre(_DEAL_POLICY_11.pre_06)
@deal.ensure(_DEAL_POLICY_11.ensure_07)
@deal.ensure(_DEAL_POLICY_11.ensure_08)
@deal.ensure(_DEAL_POLICY_11.ensure_09)
@deal.ensure(_DEAL_POLICY_11.ensure_10)
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
@deal.has('network', 'import')
@deal.ensure(_DEAL_POLICY_11.ensure_13)
@deal.ensure(_DEAL_POLICY_11.ensure_14)
@deal.ensure(_DEAL_POLICY_11.ensure_15)
def graph_hoeflin_blocks(config: GraphConfig) -> list[Delayed]:
    """Create one Dask task per common-random-number block and replicate.

    Create one Dask worker task per common-random-number block and
    replicate.

    A block evaluates all eight composite sizes, returns centered moments,
    MSEs and nested exceedance counts. Only scalar statistics cross worker
    boundaries; no per-sample or per-case scalar reduction is scheduled.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    cutoff = float(stats.norm.isf(1e-6))
    for replicate, seed in enumerate(config['seeds'], 1):
        raw_blocks: list[object] = [
            delayed(hoeflin_block)(seed, index, size, cutoff)
            for index, size in enumerate(sizes)
        ]
        if not all(isinstance(item, Delayed) for item in raw_blocks):
            raise TypeError('Dask block graph must contain Delayed nodes')
        blocks = cast(list[Delayed], raw_blocks)
        for battery in HOEFLIN_MODEL_COEFFICIENTS:
            count = battery.battery_size
            meta = {
                'project': PROJECTS[0],
                'replicate': replicate,
                'seed': seed,
                'n_samples': config['trials'],
                'n': count,
                'theory_mean': 0.0,
                'theory_variance': 1.0,
                'theory_sd': battery.sd,
                'theory_mse': battery.mse,
            }
            raw_row: object = delayed(finish_moment)(meta, blocks, count)
            if not isinstance(raw_row, Delayed):
                raise TypeError('Dask summary must be a Delayed node')
            rows.append(raw_row)
    return rows


# Typed predicates for graph_towers_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowersBlocks:

    """Immutable named validators for graph towers blocks."""

    pre_01: Callable[[object, Delayed], bool | str]
    pre_02: Callable[[GraphConfig, object], bool | str]
    pre_03: Callable[[GraphConfig, Delayed], bool | str]
    pre_04: Callable[[GraphConfig, Delayed], bool | str]
    pre_05: Callable[[GraphConfig, Delayed], bool | str]
    pre_06: Callable[[GraphConfig, Delayed], bool | str]
    ensure_07: Callable[[GraphConfig, Delayed, object], bool | str]
    ensure_08: Callable[[GraphConfig, Delayed, Sequence[object]], bool | str]
    ensure_09: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    ensure_10: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    pre_13: Callable[[GraphConfig, Delayed], bool | str]
    ensure_14: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]


_DEAL_POLICY_12: Final[DealPolicyGraphTowersBlocks] = (
    DealPolicyGraphTowersBlocks(
        pre_01=(
            lambda config, reference: isinstance(config, dict)
            and {'trials', 'chunk', 'seeds'}
            <= cast(Mapping[object, object], config).keys()
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_02=(lambda config, reference: isinstance(reference, Delayed)),
        pre_03=(
            lambda config, reference: exact_python_int(config['trials'])
            and 2 <= config['trials'] <= 100000000
        ),
        pre_04=(
            lambda config, reference: exact_python_int(config['chunk'])
            and 1 <= config['chunk'] <= 2000000
        ),
        pre_05=(
            lambda config, reference: bool(config['seeds'])
            and len(set(config['seeds'])) == len(config['seeds'])
        ),
        pre_06=(
            lambda config, reference: (config['trials'] + config['chunk'] - 1)
            // config['chunk']
            <= 1024
        ),
        ensure_07=(
            lambda config, reference, result: isinstance(result, list)
            and len(cast(Sequence[object], result)) == 5 * len(config['seeds'])
        ),
        ensure_08=(
            lambda config, reference, result: all(
                (isinstance(row, Delayed) for row in result),
            )
        ),
        ensure_09=(
            lambda config, reference, result: len({row.key for row in result})
            == len(result)
        ),
        ensure_10=(
            lambda config, reference, result: all(row.key for row in result)
        ),
        pre_13=(
            lambda config, reference: valid_seed_values(
                config['seeds'], offset=1000,
            )
        ),
        ensure_14=(
            lambda config, reference, result: all(
                (isinstance(row.key, str) for row in result),
            )
        ),
        ensure_15=(lambda config, reference, result: len(result) % 5 == 0),
    )
)


@deal.pre(_DEAL_POLICY_12.pre_01)
@deal.pre(_DEAL_POLICY_12.pre_02)
@deal.pre(_DEAL_POLICY_12.pre_03)
@deal.pre(_DEAL_POLICY_12.pre_04)
@deal.pre(_DEAL_POLICY_12.pre_05)
@deal.pre(_DEAL_POLICY_12.pre_06)
@deal.ensure(_DEAL_POLICY_12.ensure_07)
@deal.ensure(_DEAL_POLICY_12.ensure_08)
@deal.ensure(_DEAL_POLICY_12.ensure_09)
@deal.ensure(_DEAL_POLICY_12.ensure_10)
@deal.raises(
    ValueError, TypeError, OverflowError, KeyError, NotImplementedError,
)
@deal.has('network', 'import')
# The worker receives seed + 1000, not the unshifted base seed.
@deal.pre(_DEAL_POLICY_12.pre_13)
@deal.ensure(_DEAL_POLICY_12.ensure_14)
@deal.ensure(_DEAL_POLICY_12.ensure_15)
def graph_towers_blocks(
    config: GraphConfig, reference: Delayed,
) -> list[Delayed]:
    """Share one lazy cutoff and one Gaussian pair across five rules."""
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    for replicate, seed in enumerate(config['seeds'], 1):
        raw_blocks: list[object] = [
            delayed(towers_block)(seed + 1000, index, size, reference)
            for index, size in enumerate(sizes)
        ]
        if not all(isinstance(item, Delayed) for item in raw_blocks):
            raise TypeError('Dask block graph must contain Delayed nodes')
        blocks = cast(list[Delayed], raw_blocks)
        meta = {
            'project': PROJECTS[1],
            'replicate': replicate,
            'seed': seed + 1000,
            'n_samples': config['trials'],
        }
        for index in range(1, 6):
            raw_row: object = delayed(finish_event)(
                meta, blocks, index, reference,
            )
            if not isinstance(raw_row, Delayed):
                raise TypeError('Dask summary must be a Delayed node')
            rows.append(raw_row)
    return rows


# Typed predicates for graph_sequential_blocks; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyGraphSequentialBlocks:

    """Immutable named validators for graph sequential blocks."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_04: Callable[[GraphConfig], bool | str]
    pre_05: Callable[[GraphConfig], bool | str]
    pre_06: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]
    ensure_08: Callable[[GraphConfig, Sequence[object]], bool | str]
    ensure_09: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_10: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_13: Final[DealPolicyGraphSequentialBlocks] = (
    DealPolicyGraphSequentialBlocks(
        pre_01=(
            lambda config: isinstance(config, dict)
            and {'trials', 'chunk', 'seeds'}
            <= cast(Mapping[object, object], config).keys()
        ),
        pre_02=(
            lambda config: exact_python_int(config['trials'])
            and 2 <= config['trials'] <= 100000000
        ),
        pre_03=(
            lambda config: exact_python_int(config['chunk'])
            and 1 <= config['chunk'] <= 2000000
        ),
        pre_04=(
            lambda config: bool(config['seeds'])
            and len(set(config['seeds'])) == len(config['seeds'])
        ),
        pre_05=(
            lambda config: valid_seed_values(config['seeds'], offset=2300)
        ),
        pre_06=(
            lambda config: (config['trials'] + config['chunk'] - 1)
            // config['chunk']
            <= 1024
        ),
        ensure_07=(
            lambda config, result: isinstance(result, list)
            and len(cast(Sequence[object], result))
            == 24 * len(config['seeds'])
        ),
        ensure_08=(
            lambda config, result: all(
                (isinstance(row, Delayed) for row in result),
            )
        ),
        ensure_09=(
            lambda config, result: len({row.key for row in result})
            == len(result)
        ),
        ensure_10=(lambda config, result: all(row.key for row in result)),
        ensure_13=(lambda config, result: len(result) >= 24),
        ensure_14=(
            lambda config, result: all(
                (isinstance(row.key, str) for row in result),
            )
        ),
        ensure_15=(lambda config, result: len(result) % 24 == 0),
    )
)


@deal.pre(_DEAL_POLICY_13.pre_01)
@deal.pre(_DEAL_POLICY_13.pre_02)
@deal.pre(_DEAL_POLICY_13.pre_03)
@deal.pre(_DEAL_POLICY_13.pre_04)
# The largest history offset is 2000 + 100 * 3.
@deal.pre(_DEAL_POLICY_13.pre_05)
@deal.pre(_DEAL_POLICY_13.pre_06)
@deal.ensure(_DEAL_POLICY_13.ensure_07)
@deal.ensure(_DEAL_POLICY_13.ensure_08)
@deal.ensure(_DEAL_POLICY_13.ensure_09)
@deal.ensure(_DEAL_POLICY_13.ensure_10)
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
@deal.has('network', 'import')
@deal.ensure(_DEAL_POLICY_13.ensure_13)
@deal.ensure(_DEAL_POLICY_13.ensure_14)
@deal.ensure(_DEAL_POLICY_13.ensure_15)
def graph_sequential_blocks(config: GraphConfig) -> list[Delayed]:
    """Generate finite score vectors within each worker, never across workers.

    All four k configurations and both population/conditional modes reuse
    each block's latent and Gaussian residual draws. The last configuration
    samples the separately derived limiting law, not an empty test battery.
    """
    # The graph returns task handles, never eagerly resolved result rows.
    rows: list[Delayed] = []
    sizes = block_sizes(config['trials'], config['chunk'])
    for replicate, seed in enumerate(config['seeds'], 1):
        for initial in SEQUENTIAL_MODEL_COEFFICIENTS:
            r = initial.r
            block_seed = seed + 2000 + 100 * r
            raw_blocks: list[object] = [
                delayed(sequential_block)(block_seed, index, size, r)
                for index, size in enumerate(sizes)
            ]
            if not all(isinstance(item, Delayed) for item in raw_blocks):
                raise TypeError('Dask block graph must contain Delayed nodes')
            blocks = cast(list[Delayed], raw_blocks)
            for case in initial.cases:
                k = case.k
                for mode, mean, variance in (
                    ('population', 0.0, case.population_variance),
                    ('conditional', case.mean, case.conditional_variance),
                ):
                    meta = {
                        'project': PROJECTS[2],
                        'replicate': replicate,
                        'seed': block_seed,
                        'n_samples': config['trials'],
                        'r': r,
                        'k': k,
                        'mode': mode + ('_limit' if k == 0 else ''),
                        'theory_mean': mean,
                        'theory_variance': variance,
                    }
                    raw_row: object = delayed(finish_moment)(
                        meta, blocks, (k, mode),
                    )
                    if not isinstance(raw_row, Delayed):
                        raise TypeError('Dask summary must be a Delayed node')
                    rows.append(raw_row)
    return rows


# Typed predicates for execution_plan; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyExecutionPlan:

    """Immutable named validators for execution plan."""

    pre_01: Callable[[object, int], bool | str]
    pre_02: Callable[[PlanConfig, int], bool | str]
    pre_03: Callable[[PlanConfig, int], bool | str]
    pre_04: Callable[[PlanConfig, int], bool | str]
    pre_05: Callable[[Mapping[str, object], int], bool | str]
    pre_06: Callable[[PlanConfig, int], bool | str]
    pre_07: Callable[[PlanConfig, int], bool | str]
    pre_08: Callable[[PlanConfig, int], bool | str]
    ensure_09: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    ensure_10: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    ensure_11: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    ensure_12: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    ensure_13: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    ensure_14: Callable[[PlanConfig, int, ExecutionPlan], bool | str]
    post_15: Callable[[ExecutionPlan], bool | str]


_DEAL_POLICY_14: Final[DealPolicyExecutionPlan] = DealPolicyExecutionPlan(
    pre_01=(
        lambda config, task_count: isinstance(config, dict)
        and {'trials', 'chunk', 'seeds', 'workers', 'engine', 'scheduler'}
        <= cast(Mapping[object, object], config).keys()
    ),
    pre_02=(
        lambda config, task_count: exact_python_int(task_count)
        and task_count > 0
    ),
    pre_03=(
        lambda config, task_count: exact_python_int(config['trials'])
        and config['trials'] >= 2
    ),
    pre_04=(
        lambda config, task_count: exact_python_int(config['chunk'])
        and config['chunk'] >= 1
    ),
    pre_05=(
        lambda config, task_count: isinstance(config['seeds'], list)
        and bool(cast(object, config['seeds']))
    ),
    pre_06=(
        lambda config, task_count: exact_python_int(config['workers'])
        and 1 <= config['workers'] <= 32
    ),
    pre_07=(
        lambda config, task_count: config['engine'] in ('blocks', 'arrays')
    ),
    pre_08=(
        lambda config, task_count: config['scheduler']
        in ('processes', 'distributed', 'single-threaded')
    ),
    ensure_09=(
        lambda config, task_count, result: result['graph_tasks'] == task_count
    ),
    ensure_10=(
        lambda config, task_count, result: result['samples_per_case']
        == config['trials'] * len(config['seeds'])
    ),
    ensure_11=(
        lambda config, task_count, result: result['blocks_per_replicate']
        == (config['trials'] + config['chunk'] - 1) // config['chunk']
    ),
    ensure_12=(
        lambda config, task_count, result: result[
            'estimated_gaussian_input_bytes_per_sequential_block'
        ]
        == 8 * config['chunk'] * (13 + 10 + 1)
    ),
    ensure_13=(
        lambda config, task_count, result: result[
            'expected_rare_events_per_case'
        ]
        == result['samples_per_case'] / 1000000
    ),
    ensure_14=(
        lambda config, task_count, result: result[
            'relative_poisson_noise_at_rare_event'
        ]
        > 0
    ),
    post_15=(
        lambda result: result['graph_tasks'] > 0
        and result['blocks_per_replicate'] > 0
    ),
)


@deal.pre(_DEAL_POLICY_14.pre_01)
@deal.pre(_DEAL_POLICY_14.pre_02)
@deal.pre(_DEAL_POLICY_14.pre_03)
@deal.pre(_DEAL_POLICY_14.pre_04)
@deal.pre(_DEAL_POLICY_14.pre_05)
@deal.pre(_DEAL_POLICY_14.pre_06)
@deal.pre(_DEAL_POLICY_14.pre_07)
@deal.pre(_DEAL_POLICY_14.pre_08)
@deal.ensure(_DEAL_POLICY_14.ensure_09)
@deal.ensure(_DEAL_POLICY_14.ensure_10)
@deal.ensure(_DEAL_POLICY_14.ensure_11)
@deal.ensure(_DEAL_POLICY_14.ensure_12)
@deal.ensure(_DEAL_POLICY_14.ensure_13)
@deal.ensure(_DEAL_POLICY_14.ensure_14)
@deal.post(_DEAL_POLICY_14.post_15)
@deal.raises(ZeroDivisionError)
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


# Typed predicates for analyze_and_write; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyAnalyzeAndWrite:

    """Immutable named validators for analyze and write."""

    pre_01: Callable[
        [str, list[dict[str, object]], ReferenceData, SimulationConfig],
        bool | str,
    ]
    pre_02: Callable[
        [str, object, ReferenceData, SimulationConfig], bool | str,
    ]
    pre_03: Callable[
        [str, list[dict[str, object]], object, SimulationConfig], bool | str,
    ]
    ensure_04: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
    post_05: Callable[[object], bool | str]
    pre_08: Callable[
        [str, list[dict[str, object]], ReferenceData, object], bool | str,
    ]
    pre_09: Callable[
        [str, list[dict[str, object]], ReferenceData, SimulationConfig],
        bool | str,
    ]
    pre_10: Callable[
        [str, list[dict[str, object]], ReferenceData, SimulationConfig],
        bool | str,
    ]
    ensure_11: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
    ensure_12: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
    ensure_13: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
    ensure_14: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
    ensure_15: Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]


_DEAL_POLICY_15: Final[DealPolicyAnalyzeAndWrite] = DealPolicyAnalyzeAndWrite(
    pre_01=(lambda project, rows, reference, config: project in PROJECTS),
    pre_02=(
        lambda project, rows, reference, config: isinstance(rows, list)
        and bool(cast(Sequence[object], rows))
    ),
    pre_03=(
        lambda project, rows, reference, config: isinstance(reference, dict)
        and cast(Mapping[object, object], reference)['project'] == project
    ),
    ensure_04=(
        lambda project, rows, reference, config, result: result['project']
        == project
    ),
    post_05=(
        lambda result: isinstance(result, dict)
        and bool(cast(Mapping[object, object], result)['files'])
    ),
    pre_08=(
        lambda project, rows, reference, config: isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    ),
    pre_09=(
        lambda project, rows, reference, config: all(
            (
                isinstance(cast(object, row), dict)
                and row['project'] == project
                for row in rows
            ),
        )
    ),
    pre_10=(
        lambda project, rows, reference, config: bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    ),
    ensure_11=(
        lambda project, rows, reference, config, result: result['n_rows'] > 0
    ),
    ensure_12=(
        lambda project, rows, reference, config, result: result['n_replicates']
        == len(rows)
    ),
    ensure_13=(
        lambda project, rows, reference, config, result: len(result['files'])
        >= 3
    ),
    ensure_14=(
        lambda project, rows, reference, config, result: all(
            (Path(path).is_file() for path in result['files']),
        )
    ),
    ensure_15=(
        lambda project, rows, reference, config, result: Path(
            result['directory'],
        ).name
        == 'simulation-data'
    ),
)


@deal.pre(_DEAL_POLICY_15.pre_01)
@deal.pre(_DEAL_POLICY_15.pre_02)
@deal.pre(_DEAL_POLICY_15.pre_03)
@deal.ensure(_DEAL_POLICY_15.ensure_04)
@deal.post(_DEAL_POLICY_15.post_05)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, OverflowError, csv.Error,
)
@deal.has('network', 'read', 'write')
@deal.pre(_DEAL_POLICY_15.pre_08)
@deal.pre(_DEAL_POLICY_15.pre_09)
@deal.pre(_DEAL_POLICY_15.pre_10)
@deal.ensure(_DEAL_POLICY_15.ensure_11)
@deal.ensure(_DEAL_POLICY_15.ensure_12)
@deal.ensure(_DEAL_POLICY_15.ensure_13)
@deal.ensure(_DEAL_POLICY_15.ensure_14)
@deal.ensure(_DEAL_POLICY_15.ensure_15)
def analyze_and_write(
    project: str,
    rows: list[dict[str, object]],
    reference: ReferenceData,
    config: SimulationConfig,
) -> AssetBuild:
    """Pool equal-design replicates and serialize assets as a terminal task."""
    pooled = pool_rows(project, rows)
    # Fail on gross implementation discrepancies, separately from the 95%
    # descriptive intervals printed in the reports. No seed is rerolled.
    for row in pooled:
        # Reuse the same checked projections as the report writers. The
        # pooled record is heterogeneous; numerical diagnostics must not
        # treat arbitrary JSON metadata as a mathematical operand.
        n = count_fields(row, ('n_samples',))['n_samples']
        if 'variance' in row:
            values = numeric_fields(
                row, ('mean_error_se', 'theory_variance', 'variance'),
            )
            if values['mean_error_se'] > float(stats.norm.isf(5e-11)):
                raise ValueError(
                    'Mean differs from its model beyond the fixed diagnostic',
                )
            v = values['theory_variance']
            pivot = (n - 1) * values['variance'] / v if v else 0
            if v and not float(stats.chi2.ppf(5e-11, n - 1)) <= pivot <= float(
                stats.chi2.isf(5e-11, n - 1),
            ):
                raise ValueError(
                    'Variance differs from the fixed chi-square diagnostic',
                )
        else:
            cells = count_fields(row, ('both', 'union_count'))
            probabilities = numeric_fields(
                row, ('theory_joint', 'theory_union'),
            )
            for count, probability in (
                (cells['both'], probabilities['theory_joint']),
                (cells['union_count'], probabilities['theory_union']),
            ):
                if (
                    float(stats.binomtest(count, n, probability).pvalue)
                    < 1e-10
                ):
                    raise ValueError(
                        'Event count differs from its fixed binomial '
                        'diagnostic',
                    )
    # Keep the full rows and configuration in the JSON evidence record;
    # the writer separately validates its public numeric projection.
    data: AssetData = {
        'pooled': pooled,
        'replicates': rows,
        'config': config,
        'sources': reference['sources'],
        'diagnostics_passed': True,
        'diagnostic_tail': 1e-10,
    }
    return write_assets(project, data)


# Typed predicates for build_report; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyBuildReport:

    """Immutable named validators for build report."""

    pre_01: Callable[[object], bool | str]
    post_02: Callable[[SimulationPDF], bool | str]
    post_03: Callable[[SimulationPDF], bool | str]
    post_04: Callable[[SimulationPDF], bool | str]
    post_07: Callable[[SimulationPDF], bool | str]
    post_08: Callable[[SimulationPDF], bool | str]
    post_09: Callable[[SimulationPDF], bool | str]
    post_10: Callable[[SimulationPDF], bool | str]
    post_11: Callable[[SimulationPDF], bool | str]
    post_12: Callable[[SimulationPDF], bool | str]
    post_13: Callable[[SimulationPDF], bool | str]
    post_14: Callable[[SimulationPDF], bool | str]
    post_15: Callable[[SimulationPDF], bool | str]


_DEAL_POLICY_16: Final[DealPolicyBuildReport] = DealPolicyBuildReport(
    pre_01=(
        lambda result: isinstance(result, dict)
        and cast(Mapping[object, object], result)['project'] in PROJECTS
    ),
    post_02=(
        lambda result: isinstance(cast(object, result), dict)
        and result['pdf_pages'] > 0
    ),
    post_03=(lambda result: len(result['pdf_sha256']) == 64),
    post_04=(lambda result: result['xelatex'] is True),
    post_07=(lambda result: result['project'] in PROJECTS),
    post_08=(lambda result: result['pdf'].endswith('.pdf')),
    post_09=(lambda result: result['pdf'].startswith('analyses/')),
    post_10=(lambda result: result['pdf_sha256'].isascii()),
    post_11=(
        lambda result: all(
            (
                character in '0123456789abcdef'
                for character in result['pdf_sha256']
            ),
        )
    ),
    post_12=(lambda result: exact_python_int(result['pdf_pages'])),
    post_13=(lambda result: Path(ROOT.joinpath(result['pdf'])).is_file()),
    post_14=(
        lambda result: set(result)
        == {'project', 'xelatex', 'pdf_pages', 'pdf_sha256', 'pdf'}
    ),
    post_15=(lambda result: result['pdf_pages'] < 200),
)


@deal.pre(_DEAL_POLICY_16.pre_01)
@deal.post(_DEAL_POLICY_16.post_02)
@deal.post(_DEAL_POLICY_16.post_03)
@deal.post(_DEAL_POLICY_16.post_04)
@deal.raises(
    OSError,
    ValueError,
    subprocess.SubprocessError,
    CalledProcessError,
    TimeoutExpired,
)
@deal.has('network', 'read', 'write', 'syscall')
@deal.post(_DEAL_POLICY_16.post_07)
@deal.post(_DEAL_POLICY_16.post_08)
@deal.post(_DEAL_POLICY_16.post_09)
@deal.post(_DEAL_POLICY_16.post_10)
@deal.post(_DEAL_POLICY_16.post_11)
@deal.post(_DEAL_POLICY_16.post_12)
@deal.post(_DEAL_POLICY_16.post_13)
@deal.post(_DEAL_POLICY_16.post_14)
@deal.post(_DEAL_POLICY_16.post_15)
def build_report(result: AssetBuild) -> SimulationPDF:
    """Run XeLaTeX, BibTeX and Poppler after Dask writes assets."""
    project = result['project']
    stem = {
        PROJECTS[0]: 'hoeflin_simulations',
        PROJECTS[1]: 'towers_simulations',
        PROJECTS[2]: 'sequential_simulations',
    }[project]
    directory = ROOT.joinpath('analyses', project)
    log_directory = directory.joinpath('simulation-data')
    with log_directory.joinpath('build.log').open(
        'w', encoding='utf-8',
    ) as stream:
        subprocess.run(
            [
                'latexmk',
                '-xelatex',
                '-outdir=output/pdf',
                '-interaction=nonstopmode',
                '-halt-on-error',
                stem + '.tex',
            ],
            cwd=directory,
            env={
                **os.environ,
                'BIBINPUTS': str(ROOT.joinpath('reporting'))
                + os.pathsep
                + str(directory)
                + os.pathsep,
            },
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=180,
        )
    pdf = directory.joinpath('output/pdf', stem + '.pdf')
    info = subprocess.run(
        ['pdfinfo', str(pdf)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout
    pages = int(
        next(
            line.split(':', 1)[1]
            for line in info.splitlines()
            if line.startswith('Pages:')
        ),
    )
    render = directory.joinpath('tmp', 'pdfs', stem)
    render.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            'pdftoppm',
            '-scale-to',
            '1200',
            '-png',
            str(pdf),
            str(render.joinpath('page')),
        ],
        capture_output=True,
        check=True,
        timeout=120,
    )
    return {
        'project': project,
        'xelatex': True,
        'pdf_pages': pages,
        'pdf_sha256': digest(pdf),
        'pdf': str(pdf.relative_to(ROOT)),
    }


# Typed predicates for finalize_run; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyFinalizeRun:

    """Immutable named validators for finalize run."""

    pre_01: Callable[[object, SimulationConfig, int], bool | str]
    pre_02: Callable[
        [list[AssetBuild | SimulationPDF], object, int], bool | str,
    ]
    post_03: Callable[[SimulationRun], bool | str]
    post_04: Callable[[SimulationRun], bool | str]
    ensure_05: Callable[
        [
            list[AssetBuild | SimulationPDF],
            SimulationConfig,
            int,
            SimulationRun,
        ],
        bool | str,
    ]
    ensure_06: Callable[
        [
            list[AssetBuild | SimulationPDF],
            SimulationConfig,
            int,
            SimulationRun,
        ],
        bool | str,
    ]
    post_07: Callable[[SimulationRun], bool | str]
    post_10: Callable[[SimulationRun], bool | str]
    post_11: Callable[[SimulationRun], bool | str]
    post_12: Callable[[SimulationRun], bool | str]
    post_13: Callable[[SimulationRun], bool | str]
    post_14: Callable[[SimulationRun], bool | str]
    post_15: Callable[[SimulationRun], bool | str]


_DEAL_POLICY_17: Final[DealPolicyFinalizeRun] = DealPolicyFinalizeRun(
    pre_01=(
        lambda results, config, task_count: isinstance(results, list)
        and len(cast(Sequence[object], results)) == 3
    ),
    pre_02=(
        lambda results, config, task_count: isinstance(config, dict)
        and exact_python_int(task_count)
        and (task_count > 0)
    ),
    post_03=(lambda result: result['schema'] == 'dask-simulation-reports-v1'),
    post_04=(
        lambda result: len(result['results']) == 3 and bool(result['outputs'])
    ),
    ensure_05=(
        lambda results, config, task_count, result: result['config'] == config
        and result['results'] == results
    ),
    ensure_06=(
        lambda results, config, task_count, result: result['graph_tasks']
        == task_count
    ),
    post_07=(
        lambda result: all(
            (
                len(entry['sha256']) == 64
                for entry in result['sources'] + result['outputs']
            ),
        )
    ),
    post_10=(lambda result: result['matplotlib_used'] is False),
    post_11=(lambda result: len(result['sources']) > 0),
    post_12=(lambda result: len(result['outputs']) > 0),
    post_13=(
        lambda result: all(
            (
                entry['path'] and (not entry['path'].startswith('/'))
                for entry in result['sources'] + result['outputs']
            ),
        )
    ),
    post_14=(lambda result: result['graph_tasks'] > 0),
    post_15=(
        lambda result: all(
            (
                set(entry) == {'path', 'sha256'}
                for entry in result['sources'] + result['outputs']
            ),
        )
    ),
)


@deal.pre(_DEAL_POLICY_17.pre_01)
@deal.pre(_DEAL_POLICY_17.pre_02)
@deal.post(_DEAL_POLICY_17.post_03)
@deal.post(_DEAL_POLICY_17.post_04)
@deal.ensure(_DEAL_POLICY_17.ensure_05)
@deal.ensure(_DEAL_POLICY_17.ensure_06)
@deal.post(_DEAL_POLICY_17.post_07)
@deal.raises(OSError, ValueError, TypeError)
@deal.has('network', 'read', 'write')
@deal.post(_DEAL_POLICY_17.post_10)
@deal.post(_DEAL_POLICY_17.post_11)
@deal.post(_DEAL_POLICY_17.post_12)
@deal.post(_DEAL_POLICY_17.post_13)
@deal.post(_DEAL_POLICY_17.post_14)
@deal.post(_DEAL_POLICY_17.post_15)
def finalize_run(
    results: list[AssetBuild | SimulationPDF],
    config: SimulationConfig,
    task_count: int,
) -> SimulationRun:
    """Hash the actual source/data/PDF artifacts in the final Dask task.

    This manifest is excluded from its own output list to avoid a circular
    self-hash. Python source, configuration and Dask data are hashed directly.
    Fresh figures are TeX/PGFPlots output; no plotting runtime is imported.
    """
    source_paths = (
        list(ROOT.joinpath('reporting').glob('*.py'))
        + list(ROOT.joinpath('reporting').glob('*.tex'))
        + list(ROOT.joinpath('reporting').glob('*.bib'))
    )
    # Include the implementations behind the shared reporting imports.
    source_paths += list(ROOT.joinpath('library', 'python').glob('*.py'))
    source_paths += list(ROOT.joinpath('library', 'latex').glob('*.tex'))
    source_paths += [ROOT.joinpath('requirements-dev.txt')]
    # The run configuration identifies the byte snapshot used to select
    # roots. Reject an edited catalog rather than hash a different one as
    # though its values had generated these draws.
    seed_source: InputDigest = {
        'path': RANDOM_SEED_PATH.relative_to(ROOT).as_posix(),
        'sha256': digest(RANDOM_SEED_PATH),
    }
    if seed_source != config['seed_source']:
        raise ValueError('Random seed catalog changed during simulation')
    output_paths: list[Path] = []
    for project in PROJECTS:
        directory = ROOT.joinpath('analyses', project)
        source_paths += list(directory.glob('*simulations.tex'))
        output_paths += [
            path
            for path in directory.joinpath('simulation-data').iterdir()
            if path.is_file()
        ]
    for result in results:
        if 'pdf' in result:
            # TypedDict union membership alone need not narrow the value.
            # Reject an invalid resolved PDF path rather than coerce it.
            pdf_path = cast(Mapping[str, object], result).get('pdf')
            if not isinstance(pdf_path, str):
                raise TypeError('Resolved PDF path must be a string')
            output_paths.append(ROOT.joinpath(pdf_path))
    # Contextualize the digest records individually before appending the
    # already typed seed entry. A mixed dict/TypedDict list expression
    # loses the InputDigest schema in strict Mypy.
    source_digests: list[InputDigest] = [
        {'path': str(path.relative_to(ROOT)), 'sha256': digest(path)}
        for path in sorted(set(source_paths))
    ]
    source_digests.append(seed_source)
    record: SimulationRun = {
        'schema': 'dask-simulation-reports-v1',
        'config': config,
        'graph_tasks': task_count,
        'results': results,
        'matplotlib_used': False,
        'sources': source_digests,
        'outputs': [
            {'path': str(path.relative_to(ROOT)), 'sha256': digest(path)}
            for path in sorted(set(output_paths))
        ],
    }
    dump(ROOT.joinpath('reporting', 'run.json'), record)
    return record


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


@dataclass(frozen=True, slots=True)
class DealPolicyR75boundMainEnsure:

    """Immutable named validators for R75Bound main ensure."""

    pre_01: Callable[[_R75BoundMainPre], bool | str]
    pre_04: Callable[[_R75BoundMainPre], bool | str]
    pre_05: Callable[[_R75BoundMainPre], bool | str]
    pre_06: Callable[[_R75BoundMainPre], bool | str]


_DEAL_POLICY_19: Final[DealPolicyR75boundMainEnsure] = (
    DealPolicyR75boundMainEnsure(
        pre_01=(
            lambda _: _['argv'] is None
            or (
                isinstance(cast(object, _['argv']), list)
                and all(
                    (
                        isinstance(cast(object, arg), str)
                        and '\x00' not in arg
                        for arg in _['argv']
                    ),
                )
            )
        ),
        pre_04=(lambda _: _['argv'] is None or len(_['argv']) <= 128),
        pre_05=(
            lambda _: _['argv'] is None
            or all(bool(arg) for arg in _['argv'])
        ),
        pre_06=(
            lambda _: _['argv'] is None
            or all(len(arg) <= 4096 for arg in _['argv'])
        ),
    )
)


class _R75BoundMainEnsure(TypedDict):
    """Exact bound ensure argument record for main."""

    argv: list[str] | None
    result: int


@dataclass(frozen=True, slots=True)
class DealPolicyMain:

    """Immutable named validators for main callable boundaries."""

    r75_check_main_ensure_08: Callable[[_R75BoundMainEnsure], bool | str]
    r75_check_main_pre_10: Callable[[_R75BoundMainPre], bool | str]
    r75_check_main_pre_11: Callable[[_R75BoundMainPre], bool | str]
    r77_main_frame_01: Callable[[object], bool]
    r77_main_frame_02: Callable[[object], bool]
    r77_main_frame_03: Callable[[object], bool]
    r77_main_frame_04: Callable[[object], bool]
    r77_main_frame_05: Callable[[object], bool]


_DEAL_POLICY_20: Final[DealPolicyMain] = DealPolicyMain(
    r75_check_main_ensure_08=(
        lambda _: _['argv'] is None
        or all('\\x00' not in arg for arg in _['argv'])
    ),
    r75_check_main_pre_10=(
        lambda _: _['argv'] is None
        or not any(arg.isspace() for arg in _['argv'])
    ),
    r75_check_main_pre_11=(
        lambda _: _['argv'] is None
        or all(isinstance(cast(object, arg), str) for arg in _['argv'])
    ),
    # Closed CLI frame checks remain independent of the supplied argument list.
    r77_main_frame_01=(lambda _: ROOT.is_dir()),
    r77_main_frame_02=(
        lambda _: isinstance(cast(object, PROJECTS), tuple)
        and len(PROJECTS) == 3
    ),
    r77_main_frame_03=(lambda _: len(set(PROJECTS)) == len(PROJECTS)),
    r77_main_frame_04=(lambda _: ROOT.is_absolute()),
    r77_main_frame_05=(
        lambda _: all(
            (
                ROOT.joinpath('analyses', project).is_dir()
                for project in PROJECTS
            ),
        )
    ),
)


# The parser owns command-line conversion and bounds. Keep its policies
# separate from the graph and execution stages, so no scheduler is started
# during argument validation or the dry-run path.
_CampaignArgsEnsure = Callable[
    [list[str] | None, _SimulationArguments], bool | str,
]


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignArguments:
    """Validate parsed resource bounds and scheduler compatibility."""

    trials: _CampaignArgsEnsure
    chunk: _CampaignArgsEnsure
    workers: _CampaignArgsEnsure
    replicates: _CampaignArgsEnsure
    blocks: _CampaignArgsEnsure
    engine: _CampaignArgsEnsure
    scheduler: _CampaignArgsEnsure
    array_limit: _CampaignArgsEnsure
    distributed_flags: _CampaignArgsEnsure


_DEAL_POLICY_CAMPAIGN_ARGS: Final[DealPolicyCampaignArguments] = (
    DealPolicyCampaignArguments(
        trials=lambda argv, result: 2 <= result.trials <= 100_000_000,
        chunk=lambda argv, result: 1 <= result.chunk <= 2_000_000,
        workers=lambda argv, result: 1 <= result.workers <= 32,
        replicates=lambda argv, result: 1 <= result.replicates <= len(SEEDS),
        blocks=lambda argv, result: (
            (result.trials + result.chunk - 1) // result.chunk <= 1024
        ),
        engine=lambda argv, result: result.engine in ('blocks', 'arrays'),
        scheduler=lambda argv, result: result.scheduler in (
            'processes', 'distributed', 'single-threaded',
        ),
        array_limit=lambda argv, result: (
            result.engine != 'arrays' or result.trials <= 1_000_000
        ),
        distributed_flags=lambda argv, result: (
            result.scheduler == 'distributed'
            or not (result.dashboard_address or result.performance_report)
        ),
    )
)


@deal.pre(_DEAL_POLICY_19.pre_01)
@deal.pre(_DEAL_POLICY_19.pre_04)
@deal.pre(_DEAL_POLICY_19.pre_05)
@deal.pre(_DEAL_POLICY_19.pre_06)
@deal.pre(_DEAL_POLICY_20.r75_check_main_pre_10)
@deal.pre(_DEAL_POLICY_20.r75_check_main_pre_11)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.trials)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.chunk)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.workers)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.replicates)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.blocks)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.engine)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.scheduler)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_ARGS.array_limit)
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


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignGraph:
    """Bind the requested graph to its exact sampling configuration."""

    trials: _CampaignGraphPre
    chunk: _CampaignGraphPre
    replicates: _CampaignGraphPre
    seed_prefix: _CampaignGraphPre
    engine: _CampaignGraphPre
    scheduler: _CampaignGraphPre
    workers: _CampaignGraphPre
    seed_catalog: _CampaignGraphPre
    source: _CampaignGraphPre
    project_count: _CampaignGraphPre


_DEAL_POLICY_CAMPAIGN_GRAPH: Final[DealPolicyCampaignGraph] = (
    DealPolicyCampaignGraph(
        trials=lambda config, args: config['trials'] == args.trials,
        chunk=lambda config, args: (
            config['chunk'] == min(args.chunk, args.trials)
        ),
        replicates=lambda config, args: (
            config['replicates'] == args.replicates == len(config['seeds'])
        ),
        seed_prefix=lambda config, args: (
            config['seeds'] == list(SEEDS[:args.replicates])
        ),
        engine=lambda config, args: (
            args.engine == config['engine']
            and args.engine in ('blocks', 'arrays')
        ),
        scheduler=lambda config, args: (
            args.scheduler == config['scheduler']
        ),
        workers=lambda config, args: args.workers == config['workers'],
        seed_catalog=lambda config, args: valid_seed_values(
            config['seeds'], offset=2300,
        ),
        source=lambda config, args: (
            config['seed_source']['sha256'] == _SEED_CATALOG.sha256
        ),
        project_count=lambda config, args: len(PROJECTS) == 3,
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignTerminals:
    """Protect the lazy terminal graph and reported task lower bound."""

    terminal_count: _CampaignGraphEnsure
    terminal_types: _CampaignGraphEnsure
    task_type: _CampaignGraphEnsure
    task_bound: _CampaignGraphEnsure
    unique_projects: _CampaignGraphPre


_DEAL_POLICY_CAMPAIGN_TERMINALS: Final[DealPolicyCampaignTerminals] = (
    DealPolicyCampaignTerminals(
        terminal_count=lambda config, args, result: (
            len(result[0]) == len(PROJECTS)
        ),
        terminal_types=lambda config, args, result: all(
            isinstance(cast(object, item), Delayed) for item in result[0]
        ),
        task_type=lambda config, args, result: exact_python_int(result[1]),
        task_bound=lambda config, args, result: (
            result[1] >= len(result[0]) + 1
        ),
        unique_projects=lambda config, args: (
            len(set(PROJECTS)) == len(PROJECTS)
        ),
    )
)


@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.trials)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.chunk)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.replicates)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.seed_prefix)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.engine)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.scheduler)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.workers)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.seed_catalog)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.source)
@deal.pre(_DEAL_POLICY_CAMPAIGN_GRAPH.project_count)
@deal.pre(_DEAL_POLICY_CAMPAIGN_TERMINALS.unique_projects)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_TERMINALS.terminal_count)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_TERMINALS.terminal_types)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_TERMINALS.task_type)
@deal.ensure(_DEAL_POLICY_CAMPAIGN_TERMINALS.task_bound)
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


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignExecution:
    """Validate the resource and observation domain at scheduler entry."""

    terminal: Callable[[_SimulationArguments, object], bool | str]
    scheduler: _CampaignExecutionPre
    workers: _CampaignExecutionPre
    real_run: _CampaignExecutionPre
    options: _CampaignExecutionPre
    trials: _CampaignExecutionPre
    chunk: _CampaignExecutionPre
    blocks: _CampaignExecutionPre
    engine: _CampaignExecutionPre
    array_limit: _CampaignExecutionPre
    replicates: _CampaignExecutionPre
    result_type: Callable[[_SimulationArguments, Delayed, object], bool | str]


_DEAL_POLICY_CAMPAIGN_EXEC: Final[DealPolicyCampaignExecution] = (
    DealPolicyCampaignExecution(
        terminal=lambda args, terminal: isinstance(terminal, Delayed),
        scheduler=lambda args, terminal: args.scheduler in (
            'processes', 'distributed', 'single-threaded',
        ),
        workers=lambda args, terminal: 1 <= args.workers <= 32,
        real_run=lambda args, terminal: not args.plan,
        options=lambda args, terminal: (
            args.scheduler == 'distributed'
            or not (args.dashboard_address or args.performance_report)
        ),
        trials=lambda args, terminal: 2 <= args.trials <= 100_000_000,
        chunk=lambda args, terminal: 1 <= args.chunk <= 2_000_000,
        blocks=lambda args, terminal: (
            (args.trials + args.chunk - 1) // args.chunk <= 1024
        ),
        engine=lambda args, terminal: args.engine in ('blocks', 'arrays'),
        array_limit=lambda args, terminal: (
            args.engine != 'arrays' or args.trials <= 1_000_000
        ),
        replicates=lambda args, terminal: 1 <= args.replicates <= len(SEEDS),
        result_type=lambda args, terminal, result: isinstance(result, dict),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyCampaignDiagnostics:
    """Check resource-option shapes without forcing diagnostic rendering."""

    memory: _CampaignExecutionPre
    dashboard: _CampaignExecutionPre
    performance: _CampaignExecutionPre


_DEAL_POLICY_CAMPAIGN_DIAGNOSTICS: Final[DealPolicyCampaignDiagnostics] = (
    DealPolicyCampaignDiagnostics(
        memory=lambda args, terminal: isinstance(
            cast(object, args.memory_limit), str,
        ),
        dashboard=lambda args, terminal: (
            args.dashboard_address is None
            or isinstance(cast(object, args.dashboard_address), str)
        ),
        performance=lambda args, terminal: (
            args.performance_report is None
            or isinstance(cast(object, args.performance_report), str)
        ),
    )
)


@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.terminal)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.scheduler)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.workers)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.real_run)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.options)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.trials)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.chunk)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.blocks)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.engine)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.array_limit)
@deal.pre(_DEAL_POLICY_CAMPAIGN_EXEC.replicates)
@deal.pre(_DEAL_POLICY_CAMPAIGN_DIAGNOSTICS.memory)
@deal.pre(_DEAL_POLICY_CAMPAIGN_DIAGNOSTICS.dashboard)
@deal.pre(_DEAL_POLICY_CAMPAIGN_DIAGNOSTICS.performance)
# Deal infers the initially None local at the return, not the scheduler
# assignments. Preserve the exact result class as a runtime ensure.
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
            # Optional worker memory spilling and live observability. No nested
            # Dask computations: all reductions and file writes are DAG nodes.
            from contextlib import AbstractContextManager, nullcontext

            from dask.distributed import (
                Client,
                Future,
                LocalCluster,
                performance_report,
            )
            from distributed import LocalCluster as LocalClusterType

            # Dask reexports the public distributed constructor. Keep its
            # callable binding separate from the canonical runtime class so
            # substituting a factory cannot change what counts as a cluster.
            # Narrow the three unannotated external constructors to the
            # actual synchronous call signatures used by this CLI. Binding
            # options does not start workers or enter any context.
            # LocalCluster's documented dashboard_address accepts None
            # to disable the dashboard, despite the pinned inferred str
            # signature. Preserve None rather than substitute a port.
            cluster_constructor = cast(Callable[..., object], LocalCluster)
            open_cluster: Callable[[], object] = partial(
                cluster_constructor,
                n_workers=args.workers,
                threads_per_worker=1,
                processes=True,
                memory_limit=args.memory_limit,
                dashboard_address=args.dashboard_address,
            )
            open_client: Callable[[LocalClusterType], Client] = Client
            # Keep the same lifetime nesting and wait for the terminal
            # result before closing diagnostics, client and cluster.
            cluster_handle = open_cluster()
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
                with open_client(cluster) as client:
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
                            performance_report,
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
                        if not isinstance(future, Future):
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
                        # Widen the checked receiver to object before the
                        # adapter call; its generic payload type remains
                        # unknown.
                        record = receive(cast(object, future))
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


@deal.pre(_DEAL_POLICY_19.pre_01)
@deal.pre(_DEAL_POLICY_20.r77_main_frame_01)
@deal.post(_DEAL_POLICY_18.post_03)
@deal.pre(_DEAL_POLICY_19.pre_04)
@deal.pre(_DEAL_POLICY_19.pre_05)
@deal.pre(_DEAL_POLICY_19.pre_06)
@deal.post(_DEAL_POLICY_18.post_07)
@deal.ensure(_DEAL_POLICY_20.r75_check_main_ensure_08)
@deal.post(_DEAL_POLICY_18.post_09)
@deal.pre(_DEAL_POLICY_20.r75_check_main_pre_10)
@deal.pre(_DEAL_POLICY_20.r75_check_main_pre_11)
# Dask may synthesize worker exceptions; @deal.raises would mask the cause
# with RaisesContractError. Keep explicit domain and result contracts.
# Do not apply @deal.has to the *outer* Dask scheduler entrypoint: its
# socket monkeypatch breaks ssl.SSLSocket when Dask imports distributed.
# Contracted inner data/report operations retain their own effect scopes.
@deal.pre(_DEAL_POLICY_20.r77_main_frame_02)
@deal.pre(_DEAL_POLICY_20.r77_main_frame_03)
@deal.pre(_DEAL_POLICY_20.r77_main_frame_04)
@deal.pre(_DEAL_POLICY_20.r77_main_frame_05)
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

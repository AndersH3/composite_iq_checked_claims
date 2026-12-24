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
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from importlib import import_module
from operator import getitem, methodcaller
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
from dask.highlevelgraph import HighLevelGraph
from dask.multiprocessing import RemoteException
from scipy import optimize, stats

# Direct execution starts with reporting/ on sys.path. Keep the checkout
# first for the canonical package imports; do not duplicate an existing
# first entry when this module is imported from the repository root.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[1])
_INSERTED_PATH = sys.path[:1] != [_REPOSITORY_PATH]
try:
    if _INSERTED_PATH:
        sys.path.insert(0, _REPOSITORY_PATH)
    from library.python.numeric import (
        RANDOM_SEED_PATH,
        exact_python_int,
        finite_real,
        parse_random_seeds,
        valid_seed_values,
    )
    from library.python.statistics import (
        EVENT_CASE_FIELDS,
        event_result,
        moment_result,
        pool_rows,
    )
    from reporting import block_simulations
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
    from reporting.provenance import (
        CalledProcessError,
        InputDigest,
        SubprocessError,
        TimeoutExpired,
        digest,
        dump,
        render_report_pages,
        report_pdf_text,
        typeset_report,
    )
    from reporting.simulation_arguments import (
        SimulationArguments as _SimulationArguments,
    )
except ImportError:
    if _INSERTED_PATH:
        sys.path.remove(_REPOSITORY_PATH)
    raise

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


# The run_path export has a known argument shape but an untrusted return
# value. Keep the scalar boundary distinct from the map-projection helper:
# the latter correctly permits KeyError for arbitrary report column names.
_ReferenceJoint = Callable[[float, float, float], object]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[_ReferenceJoint, float, float, float], bool]
type _PolicyValidator2 = Callable[[object], bool]
type _PolicyValidator3 = Callable[[int | float], bool]
type _PolicyValidator4 = (
    Callable[[_ReferenceJoint, float, float, float, int | float], bool]
)


class DealPolicyCheckedReferenceJoint(NamedTuple):
    """Immutable named validators for checked reference joint."""

    callable: Callable[[object, float, float, float], bool] = (
        lambda joint_tail, a, b, rho: callable(joint_tail)
    )
    finite_a: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(a)
    finite_b: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(b)
    finite_rho: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(
        rho,
    )
    domain_a: _PolicyValidator1 = lambda joint_tail, a, b, rho: -8 <= a <= 8
    domain_b: _PolicyValidator1 = lambda joint_tail, a, b, rho: -8 <= b <= 8
    domain_rho: _PolicyValidator1 = lambda joint_tail, a, b, rho: (
        -0.95 <= rho <= 0.95
    )
    real: _PolicyValidator2 = lambda result: (
        isinstance(result, (int, float)) and (not isinstance(result, bool))
    )
    nonnegative: _PolicyValidator3 = lambda result: result >= 0
    probability: _PolicyValidator3 = lambda result: result <= 1 + 5e-14
    # The same numerical tolerance and marginal bounds as the maintained

    # reference quadrature protect consumers of the dynamic scalar export.
    lower: _PolicyValidator4 = lambda joint_tail, a, b, rho, result: (
        max(
            0,
            float(stats.norm.sf(a)) + float(stats.norm.sf(b)) - 1,
        )
        - 5e-14
        <= result
    )
    upper: _PolicyValidator4 = lambda joint_tail, a, b, rho, result: (
        result <= min(float(stats.norm.sf(a)), float(stats.norm.sf(b))) + 5e-14
    )


_DEAL_POLICY_01: Final[DealPolicyCheckedReferenceJoint] = (
    DealPolicyCheckedReferenceJoint()
)


# Contract: Before call: joint_tail is callable.
@deal.pre(_DEAL_POLICY_01.callable)
# Contract: Before call: a is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_a)
# Contract: Before call: b is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_b)
# Contract: Before call: rho is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_rho)
# Contract: Before call: a lies in [-8, 8].
@deal.pre(_DEAL_POLICY_01.domain_a)
# Contract: Before call: b lies in [-8, 8].
@deal.pre(_DEAL_POLICY_01.domain_b)
# Contract: Before call: rho lies in [-0.95, 0.95].
@deal.pre(_DEAL_POLICY_01.domain_rho)
# Contract: On return: (result is an instance of (int, float); and result is
#   not an instance of bool).
@deal.post(_DEAL_POLICY_01.real)
# Contract: On return: the math.isfinite predicate accepts the value.
@deal.post(math.isfinite)
# Contract: On return: result is at least 0.
@deal.post(_DEAL_POLICY_01.nonnegative)
# Contract: On return: result is at most 1 + 5e-14.
@deal.post(_DEAL_POLICY_01.probability)
# Contract: Input/output relation: max(0, float(stats.norm.sf(a)) +
#   float(stats.norm.sf(b)) - 1) - 5e-14 is at most result.
@deal.ensure(_DEAL_POLICY_01.lower)
# Contract: Input/output relation: result is at most
#   min(float(stats.norm.sf(a)), float(stats.norm.sf(b))) + 5e-14.
@deal.ensure(_DEAL_POLICY_01.upper)
# Contract: Permit only these exception types to escape: TypeError, ValueError.
@deal.raises(TypeError, ValueError)
# Contract: Allow only these declared Deal effects: network.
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


# Keep dynamic export validation separate from the quadrature: it never
# loads a module, calls the untrusted export, or changes case probabilities.
type _ReferenceInputCase = tuple[str, int | float, int | float]
type _ReferenceExports = tuple[_ReferenceJoint, list[_ReferenceInputCase]]
type _ExportCheck = Callable[[_ReferenceExports], bool]
type _ExportRelation = Callable[
    [Mapping[str, object], _ReferenceExports], bool,
]


class DealPolicyReferenceExports(NamedTuple):
    """Validate the original callable and ordered input-case schema."""

    mapping: Callable[[object], bool]
    pair: Callable[[object], bool]
    callable_export: _ExportCheck
    list_cases: _ExportCheck
    rows: _ExportCheck
    width: _ExportCheck
    names: _ExportCheck
    finite_a: _ExportCheck
    finite_b: _ExportCheck
    joint_identity: _ExportRelation
    case_count: _ExportRelation
    ordered_names: _ExportRelation
    unchanged_a: _ExportRelation
    unchanged_b: _ExportRelation


_DEAL_ARGS_REFERENCE_EXPORTS: Final[
    tuple[
        Callable[[object], bool],
        Callable[[object], bool],
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
    ]
] = (
    # mapping
    lambda library: isinstance(
        library, Mapping,
    ),
    # pair
    lambda result: (
        isinstance(result, tuple)
        and len(cast(tuple[object, ...], result)) == 2
    ),
    # callable_export
    lambda result: callable(result[0]),
    # list_cases
    lambda result: isinstance(
        cast(object, result[1]), list,
    ),
    # rows
    lambda result: all(
        isinstance(cast(object, row), tuple) for row in result[1]
    ),
    # width
    lambda result: all(
        len(row) == 3 for row in result[1]
    ),
    # names
    lambda result: all(
        isinstance(cast(object, row[0]), str) for row in result[1]
    ),
    # finite_a
    lambda result: all(
        finite_real(row[1]) for row in result[1]
    ),
    # finite_b
    lambda result: all(
        finite_real(row[2]) for row in result[1]
    ),
    # joint_identity
    lambda library, result: (
        result[0] is library['joint_tail']
    ),
    # case_count
    lambda library, result: (
        len(result[1]) == len(cast(tuple[object, ...], library['CASES']))
    ),
    # ordered_names
    lambda library, result: all(
        row[0] is original[0]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
    # unchanged_a
    lambda library, result: all(
        row[1] is original[1]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
    # unchanged_b
    lambda library, result: all(
        row[2] is original[2]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
)


_DEAL_POLICY_REFERENCE_EXPORTS: Final[DealPolicyReferenceExports] = (
    DealPolicyReferenceExports(*_DEAL_ARGS_REFERENCE_EXPORTS)
)


# Contract: Accept a mapping of the dynamically exported names.
@deal.pre(_DEAL_POLICY_REFERENCE_EXPORTS.mapping)
# Contract: Return exactly the callable and its normalized case list.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.pair)
# Contract: The first field can be invoked by the caller.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.callable_export)
# Contract: The second field is an ordered Python list.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.list_cases)
# Contract: Every case is a tuple.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.rows)
# Contract: Each case contains exactly three fields.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.width)
# Contract: Every case identifier is a string.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.names)
# Contract: Each first marginal is an exact finite real scalar.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.finite_a)
# Contract: Each second marginal is an exact finite real scalar.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.finite_b)
# Contract: Preserve the original callable identity, without wrapping it.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.joint_identity)
# Contract: Preserve the number of original cases.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.case_count)
# Contract: Preserve each case identifier and its ordinal position.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.ordered_names)
# Contract: Preserve the original first marginal objects in case order.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.unchanged_a)
# Contract: Preserve the original second marginal objects in case order.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.unchanged_b)
# Contract: Reject invalid export schemas and cell domains explicitly.
@deal.raises(TypeError, ValueError)
# Contract: Permit scheduler transport without performing any file writes.
@deal.has('network')
def _checked_reference_exports(
    library: Mapping[str, object],
) -> _ReferenceExports:
    """Check dynamic Towers exports without evaluating the scalar callable.

    Validate every case before the reference root solver starts. Retain
    original field values, row order and the exact error messages, so this
    schema check cannot change quadrature or simulation results.
    """
    raw_joint = library.get('joint_tail')
    raw_cases = library.get('CASES')
    if not callable(raw_joint) or not isinstance(raw_cases, tuple):
        raise TypeError(
            'Towers reference requires a callable joint_tail and tuple '
            'CASES',
        )
    joint_tail = cast(_ReferenceJoint, raw_joint)
    case_rows = cast(Sequence[object], raw_cases)
    checked_cases: list[_ReferenceInputCase] = []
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
    return joint_tail, checked_cases


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator5 = Callable[[object], bool | str]
type _PolicyValidator6 = Callable[[ReferenceData], bool | str]


# Typed predicates for reference_data; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyReferenceData(NamedTuple):
    """Immutable named validators for reference data."""

    pre_01: Callable[[str], bool | str] = lambda project: project in PROJECTS
    post_02: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and set(cast(Mapping[object, object], result).keys())
        == {'project', 'sources', 'cases'}
    )
    post_03: Callable[[Mapping[str, object]], bool | str] = lambda result: (
        isinstance(result['cases'], list)
        and isinstance(result['sources'], list)
    )
    post_04: _PolicyValidator6 = lambda result: (
        len(result['cases']) == (5 if result['project'] == PROJECTS[1] else 0)
    )
    post_05: _PolicyValidator6 = lambda result: (
        len(result['sources'])
        == (2 if result['project'] == PROJECTS[1] else 0)
    )
    ensure_06: Callable[[str, ReferenceData], bool | str] = (
        lambda project, result: result['project'] == project
    )


_DEAL_POLICY_02: Final[DealPolicyReferenceData] = DealPolicyReferenceData()


@dataclass(frozen=True, slots=True)
class DealPolicyReferenceDataCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_07: _PolicyValidator6
    post_08: _PolicyValidator6
    post_09: _PolicyValidator6
    post_10: _PolicyValidator6
    post_13: _PolicyValidator6
    post_14: _PolicyValidator6
    post_15: _PolicyValidator6


_DEAL_POLICY_02_COLLECTION: Final[DealPolicyReferenceDataCollectionChecks] = (
    DealPolicyReferenceDataCollectionChecks(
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
            lambda result: (
                len({row['path'] for row in result['sources']})
                == len(result['sources'])
            )
        ),
        post_10=(
            lambda result: (
                len({row['case_index'] for row in result['cases']})
                == len(result['cases'])
            )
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
                (
                    source['path'].endswith('.py')
                    for source in result['sources']
                ),
            )
        ),
    )
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: On return: (result is an instance of dict; and the set of the keys
#   of result equals {'project', 'sources', 'cases'}).
@deal.post(_DEAL_POLICY_02.post_02)
# Contract: On return: (result['cases'] is an instance of list; and
#   result['sources'] is an instance of list).
@deal.post(_DEAL_POLICY_02.post_03)
# Contract: On return: the number of items in result['cases'] equals 5 if
#   result['project'] == PROJECTS[1] else 0.
@deal.post(_DEAL_POLICY_02.post_04)
# Contract: On return: the number of items in result['sources'] equals 2 if
#   result['project'] == PROJECTS[1] else 0.
@deal.post(_DEAL_POLICY_02.post_05)
# Contract: Input/output relation: result['project'] equals project.
@deal.ensure(_DEAL_POLICY_02.ensure_06)
# Contract: On return: for every row in result['sources'], the number of items
#   in row['sha256'] equals 64.
@deal.post(_DEAL_POLICY_02_COLLECTION.post_07)
# Contract: On return: for every row in result['sources'], (row['path'] is an
#   instance of str; and it is not the case that row['path'] starts with '/').
@deal.post(_DEAL_POLICY_02_COLLECTION.post_08)
# Contract: On return: the number of items in {row['path'] for row in
#   result['sources']} equals the number of items in result['sources'].
@deal.post(_DEAL_POLICY_02_COLLECTION.post_09)
# Contract: On return: the number of items in {row['case_index'] for row in
#   result['cases']} equals the number of items in result['cases'].
@deal.post(_DEAL_POLICY_02_COLLECTION.post_10)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, ImportError.
@deal.raises(OSError, ValueError, TypeError, ImportError)
# Contract: Allow only these declared Deal effects: network, read, import.
@deal.has('network', 'read', 'import')
# Contract: On return: for every case in result['cases'], (case['p_a'] lies in
#   (0, 1); and case['p_b'] lies in (0, 1)).
@deal.post(_DEAL_POLICY_02_COLLECTION.post_13)
# Contract: On return: for every case in result['cases'], (case['case_index']
#   has the exact built-in integer type; and case['case_index'] lies in [1,
#   5]).
@deal.post(_DEAL_POLICY_02_COLLECTION.post_14)
# Contract: On return: for every source in result['sources'], source['path']
#   ends with '.py'.
@deal.post(_DEAL_POLICY_02_COLLECTION.post_15)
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
        joint_tail, checked_cases = _checked_reference_exports(
            cast(Mapping[str, object], runpy.run_path(str(script_path))),
        )
        # Account for both the compatibility facade and the exact
        # defining implementation of the reference integral.
        sources.extend(
            {
                'path': path.relative_to(ROOT).as_posix(),
                'sha256': digest(path),
            }
            for path in (
                script_path,
                ROOT.joinpath('library', 'python', 'towers_analytic.py'),
            )
        )
        # A fixed nominal 2% threshold is not the same as an OR rule that
        # admits 2% overall. Solve the latter against the reference integral.
        # Validate the scalar quadrature result directly; no synthetic map
        # or unchecked return-type assertion is needed for run_path.
        cutoff = optimize.brentq(
            lambda q: (
                2 * float(stats.norm.sf(q))
                - checked_reference_joint(joint_tail, q, q, 0.7)
                - 0.02
            ),
            1.5, 3.0, xtol=1e-13,
        )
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[Delayed], bool | str]


class DealPolicyHoeflinArrayCase(NamedTuple):
    """Immutable named validators for hoeflin array case."""

    pre_trials: _HoeflinCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _HoeflinCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _HoeflinCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_battery: _HoeflinCasePre = lambda request: (
        request.battery.battery_size in COUNTS
    )
    pre_variance: _HoeflinCasePre = lambda request: (
        request.battery.variance == 0.6 + 0.4 / request.battery.battery_size
    )
    pre_weight: _HoeflinCasePre = lambda request: (
        request.battery.residual_weight
        == math.sqrt(0.4 / request.battery.battery_size)
    )
    pre_sd: _HoeflinCasePre = lambda request: (
        request.battery.sd == math.sqrt(request.battery.variance)
    )
    pre_mse: _HoeflinCasePre = lambda request: (
        request.battery.mse == 1 - 0.6 / request.battery.variance
    )
    pre_latent: _HoeflinCasePre = lambda request: (
        cast(object, request.latent.shape) == (request.stream.n,)
    )
    pre_residual: _HoeflinCasePre = lambda request: (
        cast(object, request.residual.shape) == (request.stream.n,)
    )
    pre_threshold: _HoeflinCasePre = lambda request: (
        cast(object, request.rare_threshold.shape) == ()
    )
    post_delayed: _PolicyValidator5 = lambda result: isinstance(
        result, Delayed,
    )
    post_key_type: _PolicyValidator7 = lambda result: isinstance(
        result.key, str,
    )
    post_key_nonempty: _PolicyValidator7 = lambda result: bool(
        cast(object, result.key),
    )
    post_graph: _PolicyValidator7 = lambda result: bool(
        cast(object, result.dask),
    )


_DEAL_POLICY_03: Final[DealPolicyHoeflinArrayCase] = (
    DealPolicyHoeflinArrayCase()
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_03.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_03.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_03.pre_seed)
# Contract: Before call: request.battery.battery_size belongs to COUNTS.
@deal.pre(_DEAL_POLICY_03.pre_battery)
# Contract: Before call: request.battery.variance equals 0.6 + 0.4 /
#   request.battery.battery_size.
@deal.pre(_DEAL_POLICY_03.pre_variance)
# Contract: Before call: request.battery.residual_weight equals math.sqrt(0.4 /
#   request.battery.battery_size).
@deal.pre(_DEAL_POLICY_03.pre_weight)
# Contract: Before call: request.battery.sd equals
#   math.sqrt(request.battery.variance).
@deal.pre(_DEAL_POLICY_03.pre_sd)
# Contract: Before call: request.battery.mse equals 1 - 0.6 /
#   request.battery.variance.
@deal.pre(_DEAL_POLICY_03.pre_mse)
# Contract: Before call: request.latent.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_03.pre_latent)
# Contract: Before call: request.residual.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_03.pre_residual)
# Contract: Before call: request.rare_threshold.shape equals ().
@deal.pre(_DEAL_POLICY_03.pre_threshold)
# Contract: On return: result is an instance of Delayed.
@deal.post(_DEAL_POLICY_03.post_delayed)
# Contract: On return: result.key is an instance of str.
@deal.post(_DEAL_POLICY_03.post_key_type)
# Contract: On return: result.key is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_key_nonempty)
# Contract: On return: result.dask is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _hoeflin_array_case(request: _HoeflinArrayInput) -> Delayed:
    """Construct one Hoeflin battery summary without drawing new samples.

    Reuse the shared latent and residual vectors for the given replicate.
    Keep the same score, predictor and reduction graph and return a lazy
    moment_result task. Reject invalid public Dask operation results.
    """
    # Keep identifiers on the immutable named request; only reused arrays
    # and model coefficients need local names.
    battery, latent = request.battery, request.latent
    # Only the scalar coefficients were precomputed. The vector
    # divisions remain lazy Dask elementwise operations.
    mean_score: object = cast(
        object,
        math.sqrt(0.6) * latent
        + battery.residual_weight * request.residual,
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
    composite: object = cast(
        object, da.divide(mean_score, battery.sd),
    )
    estimate: object = cast(
        object, da.divide(estimate_numerator, battery.variance),
    )
    if not isinstance(composite, da.Array) or not isinstance(
        estimate, da.Array,
    ):
        raise TypeError(
            'Dask vector division must return public Array objects',
        )
    meta = {
        'project': PROJECTS[0],
        'replicate': request.stream.replicate,
        'seed': request.stream.seed,
        'n_samples': request.stream.n,
        'n': battery.battery_size,
        'theory_mean': 0.0,
        'theory_variance': 1.0,
        'theory_sd': battery.sd,
        'theory_mse': battery.mse,
    }
    raw_masks = (
        cast(object, composite > 2),
        cast(object, composite > 3),
        cast(object, composite > request.rare_threshold),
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator8 = Callable[[GraphConfig], bool | str]
type _PolicyValidator9 = Callable[[GraphConfig, object], bool | str]
type _PolicyValidator10 = Callable[[GraphConfig, list[Delayed]], bool | str]


# Typed predicates for graph_hoeflin; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyGraphHoeflin(NamedTuple):
    """Immutable named validators for graph hoeflin."""

    pre_01: _PolicyValidator5 = lambda config: (
        isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    )
    pre_02: _PolicyValidator8 = lambda config: (
        exact_python_int(config['trials']) and 2 <= config['trials'] <= 1000000
    )
    pre_03: _PolicyValidator8 = lambda config: (
        exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    )
    pre_04: _PolicyValidator8 = lambda config: (
        len(set(config['seeds'])) == len(config['seeds'])
    )
    ensure_06: _PolicyValidator10 = lambda config, result: (
        len(result) == len(config['seeds']) * len(COUNTS)
    )
    pre_09: _PolicyValidator8 = lambda config: valid_seed_values(
        config['seeds'],
    )
    pre_10: _PolicyValidator8 = lambda config: (
        1 <= len(config['seeds']) <= len(SEEDS)
    )
    ensure_14: _PolicyValidator10 = lambda config, result: (
        len(result) % len(COUNTS) == 0
    )
    ensure_15: _PolicyValidator10 = lambda config, result: (
        len(result) >= len(COUNTS)
    )


_DEAL_POLICY_04: Final[DealPolicyGraphHoeflin] = DealPolicyGraphHoeflin()


@dataclass(frozen=True, slots=True)
class DealPolicyGraphHoeflinCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_05: _PolicyValidator9
    ensure_11: _PolicyValidator10
    ensure_12: _PolicyValidator10
    ensure_13: _PolicyValidator10


_DEAL_POLICY_04_COLLECTION: Final[DealPolicyGraphHoeflinCollectionChecks] = (
    DealPolicyGraphHoeflinCollectionChecks(
        ensure_05=(
            lambda config, result: (
                isinstance(result, list)
                and bool(cast(Sequence[object], result))
                and all(
                    (
                        isinstance(item, Delayed)
                        for item in cast(Sequence[object], result)
                    ),
                )
            )
        ),
        ensure_11=(
            lambda config, result: all(
                (isinstance(row.key, str) and bool(row.key) for row in result),
            )
        ),
        ensure_12=(
            lambda config, result: (
                len({row.key for row in result}) == len(result)
            )
        ),
        ensure_13=(
            lambda config, result: all(
                (bool(cast(object, row.dask)) for row in result),
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 1000000]).
@deal.pre(_DEAL_POLICY_04.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, config['trials']]).
@deal.pre(_DEAL_POLICY_04.pre_03)
# Contract: Before call: the number of items in the set of config['seeds']
#   equals the number of items in config['seeds'].
@deal.pre(_DEAL_POLICY_04.pre_04)
# Contract: Input/output relation: (result is an instance of list; and result
#   is truthy (nonempty or nonzero); and for every item in result, item is an
#   instance of Delayed).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_05)
# Contract: Input/output relation: the number of items in result equals
#   len(config['seeds']) * len(COUNTS).
@deal.ensure(_DEAL_POLICY_04.ensure_06)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_04.pre_09)
# Contract: Before call: the number of items in config['seeds'] lies in [1, the
#   number of items in SEEDS].
@deal.pre(_DEAL_POLICY_04.pre_10)
# Contract: Input/output relation: for every row in result, (row.key is an
#   instance of str; and row.key is truthy (nonempty or nonzero)).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_11)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.dask is truthy
#   (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_13)
# Contract: Input/output relation: len(result) % len(COUNTS) equals 0.
@deal.ensure(_DEAL_POLICY_04.ensure_14)
# Contract: Input/output relation: the number of items in result is at least
#   the number of items in COUNTS.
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


class DealPolicyTowersArrayCase(NamedTuple):
    """Immutable named validators for towers array case."""

    pre_trials: _TowersCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _TowersCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _TowersCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_index: _TowersCasePre = lambda request: 0 <= request.case_index < 5
    # Delayed is callable and has dynamic attributes. Access the typed second

    # tuple slot (case_table) directly to avoid descriptor-style inference.
    pre_cases: _TowersCasePre = lambda request: bool(
        cast(object, request[1].dask),
    )
    pre_case_graph: _TowersCasePre = lambda request: (
        cast(object, request.x.chunks) == cast(object, request.y.chunks)
    )
    pre_select: _TowersCasePre = lambda request: callable(request.select)
    pre_first: _TowersCasePre = lambda request: (
        cast(object, request.x.shape) == (request.stream.n,)
    )
    pre_second: _TowersCasePre = lambda request: (
        cast(object, request.y.shape) == (request.stream.n,)
    )


_DEAL_POLICY_05: Final[DealPolicyTowersArrayCase] = DealPolicyTowersArrayCase()


@dataclass(frozen=True, slots=True)
class DealPolicyTowersArrayCaseCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_case_key: _TowersCasePre


_DEAL_POLICY_05_COLLECTION: Final[
    DealPolicyTowersArrayCaseCollectionChecks
] = DealPolicyTowersArrayCaseCollectionChecks(
    pre_case_key=(
        lambda request: (
            isinstance((key := cast(object, request[1].key)), str)
            and bool(key)
        )
    ),
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_05.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_05.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_05.pre_seed)
# Contract: Before call: request.case_index lies in [0, 5).
@deal.pre(_DEAL_POLICY_05.pre_index)
# Contract: Before call: request[1].dask is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_05.pre_cases)
# Contract: Before call: ((key := cast(object, request[1].key)) is an instance
#   of str; and key is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_05_COLLECTION.pre_case_key)
# Contract: Before call: request.x.chunks equals request.y.chunks.
@deal.pre(_DEAL_POLICY_05.pre_case_graph)
# Contract: Before call: request.select is callable.
@deal.pre(_DEAL_POLICY_05.pre_select)
# Contract: Before call: request.x.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_05.pre_first)
# Contract: Before call: request.y.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_05.pre_second)
# Contract: On return: result is an instance of Delayed.
@deal.post(_DEAL_POLICY_03.post_delayed)
# Contract: On return: result.key is an instance of str.
@deal.post(_DEAL_POLICY_03.post_key_type)
# Contract: On return: result.key is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_key_nonempty)
# Contract: On return: result.dask is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _towers_array_case(request: _TowersArrayInput) -> Delayed:
    """Construct one disjoint event partition for a shared correlated pair.

    Keep every threshold and analytic case field as a delayed projection.
    Reuse the existing two arrays and their derived seed metadata; return
    a lazy event_result task, never a resolved reference or event count.
    """
    # Delayed and callable fields are stored objects, not bound methods.
    # Literal tuple projection preserves their precise declared types.
    select = request[2]
    case: object = select(request[1], request.case_index)
    if not isinstance(case, Delayed):
        raise TypeError('Dask reference case must be a Delayed node')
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
    above_a, above_b = (
        cast(object, request.x > a), cast(object, request.y > b),
    )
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
        'replicate': request.stream.replicate,
        'seed': request.stream.seed + 1000,
        'n_samples': request.stream.n,
    }
    projections = {
        key: select(case, key)
        for key in EVENT_CASE_FIELDS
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator11 = Callable[[GraphConfig, Delayed], bool | str]
type _PolicyValidator12 = Callable[[GraphConfig, Delayed, object], bool | str]
type _PolicyValidator13 = (
    Callable[[GraphConfig, Delayed, list[Delayed]], bool | str]
)


# Typed predicates for graph_towers; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyGraphTowers(NamedTuple):
    """Immutable named validators for graph towers."""

    pre_01: Callable[[object, Delayed], bool | str] = (
        lambda config, reference: (
            isinstance(config, dict)
            and {'trials', 'chunk', 'seeds'}
            <= cast(Mapping[object, object], config).keys()
        )
    )
    pre_02: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['trials']) and 2 <= config['trials'] <= 1000000
    )
    pre_03: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['chunk'])
        and 1 <= config['chunk'] <= config['trials']
    )
    pre_04: _PolicyValidator11 = lambda config, reference: (
        bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_05: _PolicyValidator9 = lambda config, reference: isinstance(
        reference, Delayed,
    )
    ensure_07: _PolicyValidator13 = lambda config, reference, result: (
        len(result) == 5 * len(config['seeds'])
    )
    pre_10: _PolicyValidator11 = lambda config, reference: valid_seed_values(
        config['seeds'],
    )
    pre_11: _PolicyValidator11 = lambda config, reference: (
        1 <= len(config['seeds']) <= len(SEEDS)
    )
    ensure_14: _PolicyValidator13 = lambda config, reference, result: (
        len(result) % 5 == 0
    )
    ensure_15: _PolicyValidator13 = lambda config, reference, result: bool(
        result,
    )


_DEAL_POLICY_06: Final[DealPolicyGraphTowers] = DealPolicyGraphTowers()


@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowersCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_06: _PolicyValidator12
    ensure_12: _PolicyValidator13
    ensure_13: _PolicyValidator13


_DEAL_POLICY_06_COLLECTION: Final[DealPolicyGraphTowersCollectionChecks] = (
    DealPolicyGraphTowersCollectionChecks(
        ensure_06=(
            lambda config, reference, result: (
                isinstance(result, list)
                and all(
                    (
                        isinstance(item, Delayed)
                        for item in cast(Sequence[object], result)
                    ),
                )
            )
        ),
        ensure_12=(
            lambda config, reference, result: all(
                (isinstance(row.key, str) and bool(row.key) for row in result),
            )
        ),
        ensure_13=(
            lambda config, reference, result: (
                len({row.key for row in result}) == len(result)
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 1000000]).
@deal.pre(_DEAL_POLICY_06.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, config['trials']]).
@deal.pre(_DEAL_POLICY_06.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_06.pre_04)
# Contract: Before call: reference is an instance of Delayed.
@deal.pre(_DEAL_POLICY_06.pre_05)
# Contract: Input/output relation: (result is an instance of list; and for
#   every item in result, item is an instance of Delayed).
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_06)
# Contract: Input/output relation: the number of items in result equals 5 *
#   len(config['seeds']).
@deal.ensure(_DEAL_POLICY_06.ensure_07)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_06.pre_10)
# Contract: Before call: the number of items in config['seeds'] lies in [1, the
#   number of items in SEEDS].
@deal.pre(_DEAL_POLICY_06.pre_11)
# Contract: Input/output relation: for every row in result, (row.key is an
#   instance of str; and row.key is truthy (nonempty or nonzero)).
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_12)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_13)
# Contract: Input/output relation: len(result) % 5 equals 0.
@deal.ensure(_DEAL_POLICY_06.ensure_14)
# Contract: Input/output relation: result is truthy (nonempty or nonzero).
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
    cases: object = select(reference, 'cases')
    if not isinstance(cases, Delayed):
        raise TypeError('Dask reference cases must be a Delayed node')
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
        y: object = cast(
            object, 0.7 * x + math.sqrt(1 - 0.7**2) * independent,
        )
        if not isinstance(y, da.Array):
            raise TypeError('Dask correlation must return a public Array')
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
class DealPolicySequentialModeTask(NamedTuple):
    """Immutable named validators for sequential mode task."""

    trials: _SequentialModePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    replicate: _SequentialModePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    seed: _SequentialModePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    initial: _SequentialModePre = lambda request: request.r in (1, 2, 3)
    future: _SequentialModePre = lambda request: (
        request.case.k in (1, 2, 10, 0)
    )
    label: _SequentialModePre = lambda request: (
        request.mode in ('population', 'conditional')
    )
    mean: _SequentialModePre = lambda request: (
        request.mean
        == (0.0 if request.mode == 'population' else request.case.mean)
    )
    variance: _SequentialModePre = lambda request: (
        request.variance
        == (
            request.case.population_variance
            if request.mode == 'population'
            else request.case.conditional_variance
        )
    )
    mean_finite: _SequentialModePre = lambda request: math.isfinite(
        request.mean,
    )
    variance_domain: _SequentialModePre = lambda request: (
        0 < request.variance <= 1
    )
    array_shape: _SequentialModePre = lambda request: (
        cast(object, request.values.shape) == (request.stream.n,)
    )
    return_key: _PolicyValidator7 = lambda result: (
        isinstance(result.key, str) and bool(result.key)
    )


_DEAL_POLICY_07: Final[DealPolicySequentialModeTask] = (
    DealPolicySequentialModeTask()
)


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_07.trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_07.replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_07.seed)
# Contract: Before call: request.r belongs to (1, 2, 3).
@deal.pre(_DEAL_POLICY_07.initial)
# Contract: Before call: request.case.k belongs to (1, 2, 10, 0).
@deal.pre(_DEAL_POLICY_07.future)
# Contract: Before call: request.mode belongs to ('population', 'conditional').
@deal.pre(_DEAL_POLICY_07.label)
# Contract: Before call: request.mean equals 0.0 if request.mode ==
#   'population' else request.case.mean.
@deal.pre(_DEAL_POLICY_07.mean)
# Contract: Before call: request.variance equals
#   request.case.population_variance if request.mode == 'population' else
#   request.case.conditional_variance.
@deal.pre(_DEAL_POLICY_07.variance)
# Contract: Before call: request.mean is finite.
@deal.pre(_DEAL_POLICY_07.mean_finite)
# Contract: Before call: request.variance lies in (0, 1].
@deal.pre(_DEAL_POLICY_07.variance_domain)
# Contract: Before call: request.values.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_07.array_shape)
# Contract: On return: result is an instance of Delayed.
@deal.post(_DEAL_POLICY_03.post_delayed)
# Contract: On return: (result.key is an instance of str; and result.key is
#   truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_07.return_key)
# Contract: On return: result.dask is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_03.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator14 = Callable[[list[Delayed]], bool | str]


class DealPolicySequentialArrayCase(NamedTuple):
    """Immutable named validators for sequential array case."""

    pre_trials: _SequentialCasePre = lambda request: (
        2 <= request.stream.n <= 1000000
    )
    pre_replicate: _SequentialCasePre = lambda request: (
        1 <= request.stream.replicate <= len(SEEDS)
    )
    pre_seed: _SequentialCasePre = lambda request: valid_seed_values(
        (request.stream.seed,),
    )
    pre_initial: _SequentialCasePre = lambda request: (
        request.initial.r in (1, 2, 3)
    )
    pre_case: _SequentialCasePre = lambda request: (
        request.case in request.initial.cases
    )
    pre_future: _SequentialCasePre = lambda request: (
        request.case.k in (1, 2, 10, 0)
    )
    pre_mean: _SequentialCasePre = lambda request: math.isfinite(
        request.case.mean,
    )
    pre_population_variance: _SequentialCasePre = lambda request: (
        0 < request.case.population_variance <= 1
    )
    pre_conditional_variance: _SequentialCasePre = lambda request: (
        0
        < request.case.conditional_variance
        <= request.case.population_variance
    )
    pre_latent: _SequentialCasePre = lambda request: (
        cast(object, request.latent.shape) == (request.stream.n,)
    )
    pre_population_noise: _SequentialCasePre = lambda request: (
        cast(object, request.population_noise.shape)
        == (request.stream.n, request.initial.r + 10)
    )
    pre_future_noise: _SequentialCasePre = lambda request: (
        cast(object, request.future_noise.shape) == (request.stream.n, 10)
    )
    pre_posterior: _SequentialCasePre = lambda request: (
        cast(object, request.posterior.shape) == (request.stream.n,)
    )
    post_paired: _PolicyValidator14 = lambda result: len(result) == 2


_DEAL_POLICY_08: Final[DealPolicySequentialArrayCase] = (
    DealPolicySequentialArrayCase()
)


@dataclass(frozen=True, slots=True)
class DealPolicySequentialArrayCaseCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_rows: _PolicyValidator5
    post_key: _PolicyValidator14
    post_distinct: _PolicyValidator14
    post_graph: _PolicyValidator14


_DEAL_POLICY_08_COLLECTION: Final[
    DealPolicySequentialArrayCaseCollectionChecks
] = DealPolicySequentialArrayCaseCollectionChecks(
    post_rows=(
        lambda result: (
            isinstance(result, list)
            and all(
                (
                    isinstance(row, Delayed)
                    for row in cast(Sequence[object], result)
                ),
            )
        )
    ),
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


# Contract: Before call: request.stream.n lies in [2, 1000000].
@deal.pre(_DEAL_POLICY_08.pre_trials)
# Contract: Before call: request.stream.replicate lies in [1, the number of
#   items in SEEDS].
@deal.pre(_DEAL_POLICY_08.pre_replicate)
# Contract: Before call: (request.stream.seed,) satisfies the seed inventory
#   domain.
@deal.pre(_DEAL_POLICY_08.pre_seed)
# Contract: Before call: request.initial.r belongs to (1, 2, 3).
@deal.pre(_DEAL_POLICY_08.pre_initial)
# Contract: Before call: request.case belongs to request.initial.cases.
@deal.pre(_DEAL_POLICY_08.pre_case)
# Contract: Before call: request.case.k belongs to (1, 2, 10, 0).
@deal.pre(_DEAL_POLICY_08.pre_future)
# Contract: Before call: request.case.mean is finite.
@deal.pre(_DEAL_POLICY_08.pre_mean)
# Contract: Before call: request.case.population_variance lies in (0, 1].
@deal.pre(_DEAL_POLICY_08.pre_population_variance)
# Contract: Before call: request.case.conditional_variance lies in (0,
#   request.case.population_variance].
@deal.pre(_DEAL_POLICY_08.pre_conditional_variance)
# Contract: Before call: request.latent.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_08.pre_latent)
# Contract: Before call: request.population_noise.shape equals
#   (request.stream.n, request.initial.r + 10).
@deal.pre(_DEAL_POLICY_08.pre_population_noise)
# Contract: Before call: request.future_noise.shape equals (request.stream.n,
#   10).
@deal.pre(_DEAL_POLICY_08.pre_future_noise)
# Contract: Before call: request.posterior.shape equals (request.stream.n,).
@deal.pre(_DEAL_POLICY_08.pre_posterior)
# Contract: On return: (result is an instance of list; and for every row in
#   result, row is an instance of Delayed).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_rows)
# Contract: On return: the number of items in result equals 2.
@deal.post(_DEAL_POLICY_08.post_paired)
# Contract: On return: for every row in result, (row.key is an instance of str;
#   and row.key is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_key)
# Contract: On return: the number of items in {row.key for row in result}
#   equals 2.
@deal.post(_DEAL_POLICY_08_COLLECTION.post_distinct)
# Contract: On return: for every row in result, row.dask is truthy (nonempty or
#   nonzero).
@deal.post(_DEAL_POLICY_08_COLLECTION.post_graph)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
def _sequential_array_case(request: _SequentialArrayInput) -> list[Delayed]:
    """Construct the population and conditional tasks for one future count.

    Share the original latent, posterior and noise arrays. The zero-count
    case denotes the limit law; finite cases retain the original slicing,
    row reductions and division. Return two lazy moment summaries in order.
    """
    # The named request already retains the shared noise vectors and stream.
    case = request.case
    r = request.initial.r
    k = case.k
    total = r + k
    if k:
        population_slice: object = cast(
            object, request.population_noise[:, :total],
        )
        future_slice: object = cast(object, request.future_noise[:, :k])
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
        population: object = cast(
            object,
            math.sqrt(0.6) * request.latent
            + math.sqrt(0.4) * population_mean,
        )
        conditional_numerator: object = cast(
            object,
            r * STANDARDIZED_INITIAL_SCORE
            + k * math.sqrt(0.6) * request.posterior
            + math.sqrt(0.4) * future_sum,
        )
        if not isinstance(conditional_numerator, da.Array):
            raise TypeError(
                'Dask conditional numerator must be a public '
                'Array object',
            )
        conditional: object = cast(
            object, da.divide(conditional_numerator, total),
        )
    else:
        population = cast(object, math.sqrt(0.6) * request.latent)
        conditional = cast(object, math.sqrt(0.6) * request.posterior)
    if not isinstance(population, da.Array) or not isinstance(
        conditional, da.Array,
    ):
        raise TypeError(
            'Dask sequential scores must be public Array objects',
        )
    # These two laws are fixed, not an open-ended list of cases. Construct
    # the two lazy tasks explicitly, in the original population/conditional
    # order. The cardinality is visible to the static linter as well as Deal.
    return [
        _sequential_mode_task(
            _SequentialModeInput(
                request.stream, r, case, 'population', population,
                0.0, case.population_variance,
            ),
        ),
        _sequential_mode_task(
            _SequentialModeInput(
                request.stream, r, case, 'conditional', conditional,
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

    pre_04: Callable[[GraphConfig], bool | str]
    ensure_05: Callable[[GraphConfig, object], bool | str]
    ensure_06: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_13: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_15: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_09: Final[DealPolicyGraphSequential] = DealPolicyGraphSequential(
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
    ensure_13=(lambda config, result: len(result) % 24 == 0),
    ensure_14=(lambda config, result: bool(result)),
    ensure_15=(lambda config, result: len(result) >= 24),
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 1000000]).
@deal.pre(_DEAL_POLICY_04.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, config['trials']]).
@deal.pre(_DEAL_POLICY_04.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Input/output relation: (result is an instance of list; and for
#   every item in result, item is an instance of Delayed).
@deal.ensure(_DEAL_POLICY_09.ensure_05)
# Contract: Input/output relation: the number of items in result equals 24 *
#   len(config['seeds']).
@deal.ensure(_DEAL_POLICY_09.ensure_06)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, NotImplementedError.
@deal.raises(ValueError, TypeError, OverflowError, NotImplementedError)
# Contract: Allow only these declared Deal effects: network, read, import,
#   random.
@deal.has('network', 'read', 'import', 'random')
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_04.pre_09)
# Contract: Before call: the number of items in config['seeds'] lies in [1, the
#   number of items in SEEDS].
@deal.pre(_DEAL_POLICY_04.pre_10)
# Contract: Input/output relation: for every row in result, (row.key is an
#   instance of str; and row.key is truthy (nonempty or nonzero)).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_11)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: len(result) % 24 equals 0.
@deal.ensure(_DEAL_POLICY_09.ensure_13)
# Contract: Input/output relation: result is truthy (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_09.ensure_14)
# Contract: Input/output relation: the number of items in result is at least
#   24.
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator15 = Callable[[int, int], bool | str]
type _PolicyValidator16 = Callable[[list[int]], bool | str]
type _PolicyValidator17 = Callable[[int, int, list[int]], bool | str]


# Typed predicates for block_sizes; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyBlockSizes(NamedTuple):
    """Immutable named validators for block sizes."""

    pre_01: _PolicyValidator15 = lambda trials, chunk: (
        exact_python_int(trials) and 2 <= trials <= 100000000
    )
    pre_02: _PolicyValidator15 = lambda trials, chunk: (
        exact_python_int(chunk) and 1 <= chunk <= 2000000
    )
    pre_03: _PolicyValidator15 = lambda trials, chunk: (
        (trials + chunk - 1) // chunk <= 1024
    )
    post_04: _PolicyValidator16 = lambda result: (
        isinstance(cast(object, result), list) and bool(result)
    )
    ensure_06: _PolicyValidator17 = lambda trials, chunk, result: (
        sum(result) == trials
    )
    ensure_07: _PolicyValidator17 = lambda trials, chunk, result: (
        max(result) <= chunk
    )
    ensure_08: _PolicyValidator17 = lambda trials, chunk, result: (
        len(result) == (trials + chunk - 1) // chunk
    )
    ensure_10: _PolicyValidator17 = lambda trials, chunk, result: (
        result[-1] == trials - chunk * (len(result) - 1)
    )
    ensure_14: _PolicyValidator17 = lambda trials, chunk, result: (
        1 <= len(result) <= 1024
    )
    ensure_15: _PolicyValidator17 = lambda trials, chunk, result: (
        1 <= result[-1] <= min(trials, chunk)
    )


_DEAL_POLICY_10: Final[DealPolicyBlockSizes] = DealPolicyBlockSizes()


@dataclass(frozen=True, slots=True)
class DealPolicyBlockSizesCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_05: _PolicyValidator16
    ensure_09: _PolicyValidator17
    ensure_11: _PolicyValidator17


_DEAL_POLICY_10_COLLECTION: Final[DealPolicyBlockSizesCollectionChecks] = (
    DealPolicyBlockSizesCollectionChecks(
        post_05=(
            lambda result: all(
                (exact_python_int(value) and value >= 1 for value in result),
            )
        ),
        ensure_09=(
            lambda trials, chunk, result: all(
                (value == chunk for value in result[:-1]),
            )
        ),
        ensure_11=(
            lambda trials, chunk, result: all(
                (value <= trials for value in result),
            )
        ),
    )
)


# Contract: Before call: (trials has the exact built-in integer type; and
#   trials lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: (chunk has the exact built-in integer type; and chunk
#   lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: Before call: (trials + chunk - 1) // chunk is at most 1024.
@deal.pre(_DEAL_POLICY_10.pre_03)
# Contract: On return: (result is an instance of list; and result is truthy
#   (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_10.post_04)
# Contract: On return: for every value in result, (value has the exact built-in
#   integer type; and value is at least 1).
@deal.post(_DEAL_POLICY_10_COLLECTION.post_05)
# Contract: Input/output relation: the sum of result equals trials.
@deal.ensure(_DEAL_POLICY_10.ensure_06)
# Contract: Input/output relation: max(result) is at most chunk.
@deal.ensure(_DEAL_POLICY_10.ensure_07)
# Contract: Input/output relation: the number of items in result equals (trials
#   + chunk - 1) // chunk.
@deal.ensure(_DEAL_POLICY_10.ensure_08)
# Contract: Input/output relation: for every value in result[:-1], value equals
#   chunk.
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_09)
# Contract: Input/output relation: result[-1] equals trials - chunk *
#   (len(result) - 1).
@deal.ensure(_DEAL_POLICY_10.ensure_10)
# Contract: Input/output relation: for every value in result, value is at most
#   trials.
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_11)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: Input/output relation: the number of items in result lies in [1,
#   1024].
@deal.ensure(_DEAL_POLICY_10.ensure_14)
# Contract: Input/output relation: result[-1] lies in [1, min(trials, chunk)].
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

    pre_02: Callable[[GraphConfig], bool | str]
    pre_03: Callable[[GraphConfig], bool | str]
    pre_06: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]
    ensure_08: Callable[[GraphConfig, Sequence[object]], bool | str]
    ensure_10: Callable[[GraphConfig, list[Delayed]], bool | str]
    ensure_14: Callable[[GraphConfig, list[Delayed]], bool | str]


_DEAL_POLICY_11: Final[DealPolicyGraphHoeflinBlocks] = (
    DealPolicyGraphHoeflinBlocks(
        pre_02=(
            lambda config: exact_python_int(config['trials'])
            and 2 <= config['trials'] <= 100000000
        ),
        pre_03=(
            lambda config: exact_python_int(config['chunk'])
            and 1 <= config['chunk'] <= 2000000
        ),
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
        ensure_10=(lambda config, result: all(row.key for row in result)),
        ensure_14=(
            lambda config, result: all(
                (isinstance(row.key, str) for row in result),
            )
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_11.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_04.pre_09)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_11.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals len(config['seeds']) * len(COUNTS)).
@deal.ensure(_DEAL_POLICY_11.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_11.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_11.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError, KeyError, NotImplementedError.
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# Contract: Input/output relation: the number of items in result is at least
#   the number of items in COUNTS.
@deal.ensure(_DEAL_POLICY_04.ensure_15)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_11.ensure_14)
# Contract: Input/output relation: len(result) % len(COUNTS) equals 0.
@deal.ensure(_DEAL_POLICY_04.ensure_14)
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
class DealPolicyGraphTowersBlocks(NamedTuple):
    """Immutable named validators for graph towers blocks."""

    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_02: _PolicyValidator9 = lambda config, reference: isinstance(
        reference, Delayed,
    )
    pre_03: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['trials'])
        and 2 <= config['trials'] <= 100000000
    )
    pre_04: _PolicyValidator11 = lambda config, reference: (
        exact_python_int(config['chunk']) and 1 <= config['chunk'] <= 2000000
    )
    pre_06: _PolicyValidator11 = lambda config, reference: (
        (config['trials'] + config['chunk'] - 1) // config['chunk'] <= 1024
    )
    ensure_07: _PolicyValidator12 = lambda config, reference, result: (
        isinstance(result, list)
        and len(cast(Sequence[object], result)) == 5 * len(config['seeds'])
    )
    pre_13: _PolicyValidator11 = lambda config, reference: valid_seed_values(
        config['seeds'],
        offset=1000,
    )


_DEAL_POLICY_12: Final[DealPolicyGraphTowersBlocks] = (
    DealPolicyGraphTowersBlocks()
)


@dataclass(frozen=True, slots=True)
class DealPolicyGraphTowersBlocksCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_08: Callable[[GraphConfig, Delayed, Sequence[object]], bool | str]
    ensure_10: _PolicyValidator13
    ensure_14: _PolicyValidator13


_DEAL_POLICY_12_COLLECTION: Final[
    DealPolicyGraphTowersBlocksCollectionChecks
] = DealPolicyGraphTowersBlocksCollectionChecks(
    ensure_08=(
        lambda config, reference, result: all(
            (isinstance(row, Delayed) for row in result),
        )
    ),
    ensure_10=(
        lambda config, reference, result: all(row.key for row in result)
    ),
    ensure_14=(
        lambda config, reference, result: all(
            (isinstance(row.key, str) for row in result),
        )
    ),
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: Before call: reference is an instance of Delayed.
@deal.pre(_DEAL_POLICY_12.pre_02)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_12.pre_03)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_12.pre_04)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_06.pre_04)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_12.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals 5 * len(config['seeds'])).
@deal.ensure(_DEAL_POLICY_12.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_06_COLLECTION.ensure_13)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, KeyError, NotImplementedError.
@deal.raises(
    ValueError, TypeError, OverflowError, KeyError, NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# The worker receives seed + 1000, not the unshifted base seed.
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_12.pre_13)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_12_COLLECTION.ensure_14)
# Contract: Input/output relation: len(result) % 5 equals 0.
@deal.ensure(_DEAL_POLICY_06.ensure_14)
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

    pre_05: Callable[[GraphConfig], bool | str]
    ensure_07: Callable[[GraphConfig, object], bool | str]


_DEAL_POLICY_13: Final[DealPolicyGraphSequentialBlocks] = (
    DealPolicyGraphSequentialBlocks(
        pre_05=(
            lambda config: valid_seed_values(config['seeds'], offset=2300)
        ),
        ensure_07=(
            lambda config, result: isinstance(result, list)
            and len(cast(Sequence[object], result))
            == 24 * len(config['seeds'])
        ),
    )
)


# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (config['trials'] has the exact built-in integer type;
#   and config['trials'] lies in [2, 100000000]).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: Before call: (config['chunk'] has the exact built-in integer type;
#   and config['chunk'] lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_11.pre_03)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_09.pre_04)
# The largest history offset is 2000 + 100 * 3.
# Contract: Before call: config['seeds'] satisfies the seed inventory domain.
@deal.pre(_DEAL_POLICY_13.pre_05)
# Contract: Before call: (config['trials'] + config['chunk'] - 1) //
#   config['chunk'] is at most 1024.
@deal.pre(_DEAL_POLICY_11.pre_06)
# Contract: Input/output relation: (result is an instance of list; and the
#   number of items in result equals 24 * len(config['seeds'])).
@deal.ensure(_DEAL_POLICY_13.ensure_07)
# Contract: Input/output relation: for every row in result, row is an instance
#   of Delayed.
@deal.ensure(_DEAL_POLICY_11.ensure_08)
# Contract: Input/output relation: the number of items in {row.key for row in
#   result} equals the number of items in result.
@deal.ensure(_DEAL_POLICY_04_COLLECTION.ensure_12)
# Contract: Input/output relation: for every row in result, row.key is truthy.
@deal.ensure(_DEAL_POLICY_11.ensure_10)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError, KeyError, NotImplementedError.
@deal.raises(
    ValueError,
    TypeError,
    OverflowError,
    ZeroDivisionError,
    KeyError,
    NotImplementedError,
)
# Contract: Allow only these declared Deal effects: network, import.
@deal.has('network', 'import')
# Contract: Input/output relation: the number of items in result is at least
#   24.
@deal.ensure(_DEAL_POLICY_09.ensure_15)
# Contract: Input/output relation: for every row in result, row.key is an
#   instance of str.
@deal.ensure(_DEAL_POLICY_11.ensure_14)
# Contract: Input/output relation: len(result) % 24 equals 0.
@deal.ensure(_DEAL_POLICY_09.ensure_13)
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
            block_seed = seed + 2000 + 100 * initial.r
            raw_blocks: list[object] = [
                delayed(sequential_block)(block_seed, index, size, initial.r)
                for index, size in enumerate(sizes)
            ]
            if not all(isinstance(item, Delayed) for item in raw_blocks):
                raise TypeError('Dask block graph must contain Delayed nodes')
            blocks = cast(list[Delayed], raw_blocks)
            for case in initial.cases:
                for mode, mean, variance in (
                    ('population', 0.0, case.population_variance),
                    ('conditional', case.mean, case.conditional_variance),
                ):
                    meta = {
                        'project': PROJECTS[2],
                        'replicate': replicate,
                        'seed': block_seed,
                        'n_samples': config['trials'],
                        'r': initial.r,
                        'k': case.k,
                        'mode': mode + ('_limit' if case.k == 0 else ''),
                        'theory_mean': mean,
                        'theory_variance': variance,
                    }
                    raw_row: object = delayed(finish_moment)(
                        meta, blocks, (case.k, mode),
                    )
                    if not isinstance(raw_row, Delayed):
                        raise TypeError('Dask summary must be a Delayed node')
                    rows.append(raw_row)
    return rows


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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator20 = (
    Callable[
        [str, list[dict[str, object]], ReferenceData, SimulationConfig],
        bool | str,
    ]
)
type _PolicyValidator21 = (
    Callable[
        [
            str,
            list[dict[str, object]],
            ReferenceData,
            SimulationConfig,
            AssetBuild,
        ],
        bool | str,
    ]
)


# Typed predicates for analyze_and_write; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyAnalyzeAndWrite(NamedTuple):
    """Immutable named validators for analyze and write."""

    pre_01: _PolicyValidator20 = lambda project, rows, reference, config: (
        project in PROJECTS
    )
    pre_02: Callable[
        [str, object, ReferenceData, SimulationConfig],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(rows, list) and bool(cast(Sequence[object], rows))
    )
    pre_03: Callable[
        [str, list[dict[str, object]], object, SimulationConfig],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(reference, dict)
        and cast(Mapping[object, object], reference)['project'] == project
    )
    ensure_04: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            result['project'] == project
        )
    )
    post_05: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and bool(cast(Mapping[object, object], result)['files'])
    )
    pre_08: Callable[
        [str, list[dict[str, object]], ReferenceData, object],
        bool | str,
    ] = lambda project, rows, reference, config: (
        isinstance(config, dict)
        and {'trials', 'chunk', 'seeds'}
        <= cast(Mapping[object, object], config).keys()
    )
    pre_10: _PolicyValidator20 = lambda project, rows, reference, config: (
        bool(config['seeds'])
        and len(set(config['seeds'])) == len(config['seeds'])
    )
    ensure_11: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: result['n_rows'] > 0
    )
    ensure_12: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            result['n_replicates'] == len(rows)
        )
    )
    ensure_13: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            len(result['files']) >= 3
        )
    )
    ensure_15: _PolicyValidator21 = (
        lambda project, rows, reference, config, result: (
            Path(
                result['directory'],
            ).name
            == 'simulation-data'
        )
    )


_DEAL_POLICY_15: Final[DealPolicyAnalyzeAndWrite] = DealPolicyAnalyzeAndWrite()


@dataclass(frozen=True, slots=True)
class DealPolicyAnalyzeAndWriteCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_09: _PolicyValidator20
    ensure_14: _PolicyValidator21


_DEAL_POLICY_15_COLLECTION: Final[
    DealPolicyAnalyzeAndWriteCollectionChecks
] = DealPolicyAnalyzeAndWriteCollectionChecks(
    pre_09=(
        lambda project, rows, reference, config: all(
            (
                isinstance(cast(object, row), dict)
                and row['project'] == project
                for row in rows
            ),
        )
    ),
    ensure_14=(
        lambda project, rows, reference, config, result: all(
            (Path(path).is_file() for path in result['files']),
        )
    ),
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_15.pre_01)
# Contract: Before call: (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_15.pre_02)
# Contract: Before call: (reference is an instance of dict; and
#   cast(Mapping[object, object], reference)['project'] equals project).
@deal.pre(_DEAL_POLICY_15.pre_03)
# Contract: Input/output relation: result['project'] equals project.
@deal.ensure(_DEAL_POLICY_15.ensure_04)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['files'] is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_15.post_05)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, OverflowError, csv.Error.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, OverflowError, csv.Error,
)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Contract: Before call: (config is an instance of dict; and {'trials',
#   'chunk', 'seeds'} is at most the keys of config).
@deal.pre(_DEAL_POLICY_15.pre_08)
# Contract: Before call: for every row in rows, (row is an instance of dict;
#   and row['project'] equals project).
@deal.pre(_DEAL_POLICY_15_COLLECTION.pre_09)
# Contract: Before call: (config['seeds'] is truthy (nonempty or nonzero); and
#   the number of items in the set of config['seeds'] equals the number of
#   items in config['seeds']).
@deal.pre(_DEAL_POLICY_15.pre_10)
# Contract: Input/output relation: result['n_rows'] is greater than 0.
@deal.ensure(_DEAL_POLICY_15.ensure_11)
# Contract: Input/output relation: result['n_replicates'] equals the number of
#   items in rows.
@deal.ensure(_DEAL_POLICY_15.ensure_12)
# Contract: Input/output relation: the number of items in result['files'] is at
#   least 3.
@deal.ensure(_DEAL_POLICY_15.ensure_13)
# Contract: Input/output relation: for every path in result['files'],
#   Path(path) is an existing file.
@deal.ensure(_DEAL_POLICY_15_COLLECTION.ensure_14)
# Contract: Input/output relation: Path(result['directory']).name equals
#   'simulation-data'.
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator22 = Callable[[SimulationPDF], bool | str]


# Typed predicates for build_report; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyBuildReport(NamedTuple):
    """Immutable named validators for build report."""

    pre_01: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['project'] in PROJECTS
    )
    post_02: _PolicyValidator22 = lambda result: (
        isinstance(cast(object, result), dict) and result['pdf_pages'] > 0
    )
    post_03: _PolicyValidator22 = lambda result: (
        len(result['pdf_sha256']) == 64
    )
    post_04: _PolicyValidator22 = lambda result: result['xelatex'] is True
    post_07: _PolicyValidator22 = lambda result: result['project'] in PROJECTS
    post_08: _PolicyValidator22 = lambda result: result['pdf'].endswith('.pdf')
    post_09: _PolicyValidator22 = lambda result: result['pdf'].startswith(
        'analyses/',
    )
    post_10: _PolicyValidator22 = lambda result: result['pdf_sha256'].isascii()
    post_12: _PolicyValidator22 = lambda result: exact_python_int(
        result['pdf_pages'],
    )
    post_13: _PolicyValidator22 = lambda result: Path(
        ROOT.joinpath(result['pdf']),
    ).is_file()
    post_14: _PolicyValidator22 = lambda result: (
        set(result) == {'project', 'xelatex', 'pdf_pages', 'pdf_sha256', 'pdf'}
    )
    post_15: _PolicyValidator22 = lambda result: result['pdf_pages'] < 200


_DEAL_POLICY_16: Final[DealPolicyBuildReport] = DealPolicyBuildReport()


@dataclass(frozen=True, slots=True)
class DealPolicyBuildReportCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_11: _PolicyValidator22


_DEAL_POLICY_16_COLLECTION: Final[DealPolicyBuildReportCollectionChecks] = (
    DealPolicyBuildReportCollectionChecks(
        post_11=(
            lambda result: all(
                (
                    character in '0123456789abcdef'
                    for character in result['pdf_sha256']
                ),
            )
        ),
    )
)


# Contract: Before call: (result is an instance of dict; and
#   cast(Mapping[object, object], result)['project'] belongs to PROJECTS).
@deal.pre(_DEAL_POLICY_16.pre_01)
# Contract: On return: (result is an instance of dict; and result['pdf_pages']
#   is greater than 0).
@deal.post(_DEAL_POLICY_16.post_02)
# Contract: On return: the number of items in result['pdf_sha256'] equals 64.
@deal.post(_DEAL_POLICY_16.post_03)
# Contract: On return: result['xelatex'] is identical to True.
@deal.post(_DEAL_POLICY_16.post_04)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, TypeError, ValueError, SubprocessError,
#   CalledProcessError, TimeoutExpired, PermissionError, UnicodeDecodeError.
@deal.raises(
    OSError,
    FileNotFoundError,
    TypeError,
    ValueError,
    SubprocessError,
    CalledProcessError,
    TimeoutExpired,
    PermissionError,
    UnicodeDecodeError,
)
# Contract: Allow only these declared Deal effects: network, read, write,
#   syscall.
@deal.has('network', 'read', 'write', 'syscall')
# Contract: On return: result['project'] belongs to PROJECTS.
@deal.post(_DEAL_POLICY_16.post_07)
# Contract: On return: result['pdf'] ends with '.pdf'.
@deal.post(_DEAL_POLICY_16.post_08)
# Contract: On return: result['pdf'] starts with 'analyses/'.
@deal.post(_DEAL_POLICY_16.post_09)
# Contract: On return: result['pdf_sha256'] contains only ASCII characters.
@deal.post(_DEAL_POLICY_16.post_10)
# Contract: On return: for every character in result['pdf_sha256'], character
#   belongs to '0123456789abcdef'.
@deal.post(_DEAL_POLICY_16_COLLECTION.post_11)
# Contract: On return: result['pdf_pages'] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_16.post_12)
# Contract: On return: Path(ROOT.joinpath(result['pdf'])) is an existing file.
@deal.post(_DEAL_POLICY_16.post_13)
# Contract: On return: the set of result equals {'project', 'xelatex',
#   'pdf_pages', 'pdf_sha256', 'pdf'}.
@deal.post(_DEAL_POLICY_16.post_14)
# Contract: On return: result['pdf_pages'] is less than 200.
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
    typeset_report(
        directory, ROOT.joinpath('reporting'), stem,
        log_directory.joinpath('build.log'), force=False,
    )
    pdf = directory.joinpath('output/pdf', stem + '.pdf')
    info = report_pdf_text(pdf, first_page=False).stdout
    pages = int(
        next(
            line.split(':', 1)[1]
            for line in info.splitlines()
            if line.startswith('Pages:')
        ),
    )
    render = directory.joinpath('tmp', 'pdfs', stem)
    render_report_pages(pdf, render, clean_stale=False)
    return {
        'project': project,
        'xelatex': True,
        'pdf_pages': pages,
        'pdf_sha256': digest(pdf),
        'pdf': str(pdf.relative_to(ROOT)),
    }


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator23 = Callable[[SimulationRun], bool | str]
type _PolicyValidator24 = (
    Callable[
        [
            list[AssetBuild | SimulationPDF],
            SimulationConfig,
            int,
            SimulationRun,
        ],
        bool | str,
    ]
)


# Typed predicates for finalize_run; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyFinalizeRun(NamedTuple):
    """Immutable named validators for finalize run."""

    pre_01: Callable[[object, SimulationConfig, int], bool | str] = (
        lambda results, config, task_count: (
            isinstance(results, list)
            and len(cast(Sequence[object], results)) == 3
        )
    )
    pre_02: Callable[
        [list[AssetBuild | SimulationPDF], object, int],
        bool | str,
    ] = lambda results, config, task_count: (
        isinstance(config, dict)
        and exact_python_int(task_count)
        and (task_count > 0)
    )
    post_03: _PolicyValidator23 = lambda result: (
        result['schema'] == 'dask-simulation-reports-v1'
    )
    post_04: _PolicyValidator23 = lambda result: (
        len(result['results']) == 3 and bool(result['outputs'])
    )
    ensure_05: _PolicyValidator24 = (
        lambda results, config, task_count, result: (
            result['config'] == config and result['results'] == results
        )
    )
    ensure_06: _PolicyValidator24 = (
        lambda results, config, task_count, result: (
            result['graph_tasks'] == task_count
        )
    )
    post_10: _PolicyValidator23 = lambda result: (
        result['matplotlib_used'] is False
    )
    post_11: _PolicyValidator23 = lambda result: len(result['sources']) > 0
    post_12: _PolicyValidator23 = lambda result: len(result['outputs']) > 0
    post_14: _PolicyValidator23 = lambda result: result['graph_tasks'] > 0


_DEAL_POLICY_17: Final[DealPolicyFinalizeRun] = DealPolicyFinalizeRun()


@dataclass(frozen=True, slots=True)
class DealPolicyFinalizeRunCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_07: _PolicyValidator23
    post_13: _PolicyValidator23
    post_15: _PolicyValidator23


_DEAL_POLICY_17_COLLECTION: Final[DealPolicyFinalizeRunCollectionChecks] = (
    DealPolicyFinalizeRunCollectionChecks(
        post_07=(
            lambda result: all(
                (
                    len(entry['sha256']) == 64
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
        post_13=(
            lambda result: all(
                (
                    entry['path'] and (not entry['path'].startswith('/'))
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
        post_15=(
            lambda result: all(
                (
                    set(entry) == {'path', 'sha256'}
                    for entry in result['sources'] + result['outputs']
                ),
            )
        ),
    )
)


# Contract: Before call: (results is an instance of list; and the number of
#   items in results equals 3).
@deal.pre(_DEAL_POLICY_17.pre_01)
# Contract: Before call: (config is an instance of dict; and task_count has the
#   exact built-in integer type; and task_count is greater than 0).
@deal.pre(_DEAL_POLICY_17.pre_02)
# Contract: On return: result['schema'] equals 'dask-simulation-reports-v1'.
@deal.post(_DEAL_POLICY_17.post_03)
# Contract: On return: (the number of items in result['results'] equals 3; and
#   result['outputs'] is truthy (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_17.post_04)
# Contract: Input/output relation: (result['config'] equals config; and
#   result['results'] equals results).
@deal.ensure(_DEAL_POLICY_17.ensure_05)
# Contract: Input/output relation: result['graph_tasks'] equals task_count.
@deal.ensure(_DEAL_POLICY_17.ensure_06)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], the number of items in entry['sha256'] equals 64.
@deal.post(_DEAL_POLICY_17_COLLECTION.post_07)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError.
@deal.raises(OSError, ValueError, TypeError)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Contract: On return: result['matplotlib_used'] is identical to False.
@deal.post(_DEAL_POLICY_17.post_10)
# Contract: On return: the number of items in result['sources'] is greater than
#   0.
@deal.post(_DEAL_POLICY_17.post_11)
# Contract: On return: the number of items in result['outputs'] is greater than
#   0.
@deal.post(_DEAL_POLICY_17.post_12)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], (entry['path'] is truthy; and it is not the case that
#   entry['path'] starts with '/').
@deal.post(_DEAL_POLICY_17_COLLECTION.post_13)
# Contract: On return: result['graph_tasks'] is greater than 0.
@deal.post(_DEAL_POLICY_17.post_14)
# Contract: On return: for every entry in result['sources'] +
#   result['outputs'], the set of entry equals {'path', 'sha256'}.
@deal.post(_DEAL_POLICY_17_COLLECTION.post_15)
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

    argv_strings: _MainValidator1
    nonempty_arguments: _MainValidator1
    argument_length: _MainValidator1
    no_literal_nul: Callable[[_R75BoundMainEnsure], bool | str]
    no_whitespace_arguments: _PolicyValidator25
    string_arguments: _PolicyValidator25
    project_directories: _PolicyValidator2


_DEAL_POLICY_20_COLLECTION: Final[DealPolicyMainCollectionChecks] = (
    DealPolicyMainCollectionChecks(
        argv_strings=(
            lambda _: (
                _['argv'] is None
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
            )
        ),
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
@deal.pre(_DEAL_POLICY_20_COLLECTION.argv_strings)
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
@deal.pre(_DEAL_POLICY_20_COLLECTION.argv_strings)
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

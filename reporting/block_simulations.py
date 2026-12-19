"""Bounded-memory, block-aggregated Dask Monte Carlo kernel.

Each Dask delayed task owns one independent, explicitly seeded NumPy block,
evaluates every coupled experimental case on that block, and returns only
compact sufficient statistics. Neither whole samples nor a separate Dask
task for every scalar reduction cross worker boundaries. The deterministic
Chan--Golub--LeVeque/parallel-variance merge preserves between-block
variation; it does NOT average block standard deviations.

Changing chunk size changes the block-addressed PRNG streams. All samples
are synthetic Gaussian-model draws, not empirical IQ measurements. This
module does not write reports or alter existing recorded simulation assets.

Researcher/requester: Anders Hellström.
AI disclosure: OpenAI ChatGPT/Codex assisted algorithms, contracts, and tests.
"""

# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import math
from collections.abc import Callable, Mapping, Sequence
from typing import Final, TypeVar, TypedDict, cast

import deal
import numpy as np

from library.python.statistics import event_result, moment_result

# Public compatibility imports preserve the original worker/test interface.
from library.python.moments import (
    MomentSummary,
    partial_moment as partial_moment,
    merge_moments as merge_moments,
)

# Vectorized worker tasks own these blocks; only dictionaries of scalar
# sufficient statistics are transferred to the Dask scheduler.
COUNTS = (1, 2, 3, 4, 5, 10, 100, 1000)


# Ordered cells correspond to neither, A only, B only, and both.
# Integers are exact sample counts, not estimated probabilities.
EventCounts = tuple[int, int, int, int]

# Hoeflin blocks use integer battery sizes; sequential blocks use a
# (future-count, mode) pair. One finalizer preserves the key type.
MomentKey = TypeVar('MomentKey', int, tuple[int, str])


class ReferenceCase(TypedDict):
    """One calibrated or nominal Gaussian admission case for block tasks.

    Each case retains its theoretical joint probability, both marginal
    probabilities, standardized thresholds, and stable report identity.
    """

    case_index: int
    case: str
    label: str
    p_a: float
    p_b: float
    cutoff_a: float
    cutoff_b: float
    theory_joint: float


class ReferenceData(TypedDict):
    """Serializable numerical-reference payload shared by Dask workers.

    The sources record content-addressed calculation inputs. Non-Towers
    projects carry empty case and source lists; Towers carries five cases.
    """

    project: str
    sources: list[dict[str, str]]
    cases: list[ReferenceCase]


# Retain exact case-key checks as ensures: Deal's static postcondition
# evaluator inferred the initially empty dictionaries at the loop exits
# in R23 (DEL012), without accounting for their indexed assignments.
# This keeps the exact key checks active at runtime and leaves the
# independent lint gate and negative control intact. Other result-only
# checks remain posts; conservation and count bounds remain ensures.
# Exact keys determine cardinality, so check finite M2 independently.
# Typed predicates for hoeflin_block: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_hoeflin_block_pre_01: Final[
    Callable[[int, int, int, float], bool | str]
] = (
    lambda seed, block_index, size, rare_threshold: type(seed) is int
    and 0 <= seed < 2**32
)

_check_hoeflin_block_pre_02: Final[
    Callable[[int, int, int, float], bool | str]
] = (
    lambda seed, block_index, size, rare_threshold: type(block_index) is int
    and block_index >= 0
)

_check_hoeflin_block_pre_03: Final[
    Callable[[int, int, int, float], bool | str]
] = (
    lambda seed, block_index, size, rare_threshold: type(size) is int
    and 1 <= size <= 2_000_000
)

_check_hoeflin_block_pre_04: Final[
    Callable[[int, int, int, float], bool | str]
] = (
    lambda seed, block_index, size, rare_threshold: type(rare_threshold)
    is float
    and math.isfinite(rare_threshold)
    and rare_threshold > 3
)

_check_hoeflin_block_ensure_01: Final[
    Callable[[int, int, int, float, object], bool | str]
] = lambda seed, block_index, size, rare_threshold, result: isinstance(
    result, dict,
) and set(
    cast(Mapping[object, object], result),
) == set(
    COUNTS,
)

_check_hoeflin_block_ensure_02: Final[
    Callable[[int, int, int, float, dict[int, MomentSummary]], bool | str]
] = lambda seed, block_index, size, rare_threshold, result: all(
    type(row['n']) is int and row['n'] == size for row in result.values()
)

_check_hoeflin_block_post_01: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(
    row['m2'] >= 0 and row['mse_sum'] >= 0 for row in result.values()
)

_check_hoeflin_block_post_02: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(
    row['counts'][0] >= row['counts'][1] >= row['counts'][2] >= 0
    for row in result.values()
)

_check_hoeflin_block_ensure_03: Final[
    Callable[[int, int, int, float, dict[int, MomentSummary]], bool | str]
] = lambda seed, block_index, size, rare_threshold, result: all(
    row['counts'][0] <= size for row in result.values()
)

_check_hoeflin_block_post_03: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(math.isfinite(row['mean']) for row in result.values())

_check_hoeflin_block_post_04: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(math.isfinite(row['m2']) for row in result.values())

_check_hoeflin_block_post_05: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(
    len(row['counts']) == 3
    and all(type(count) is int for count in row['counts'])
    for row in result.values()
)

_check_hoeflin_block_post_06: Final[
    Callable[[dict[int, MomentSummary]], bool | str]
] = lambda result: all(
    math.isfinite(row['mse_sum']) for row in result.values()
)


@deal.pre(_check_hoeflin_block_pre_01)
@deal.pre(_check_hoeflin_block_pre_02)
@deal.pre(_check_hoeflin_block_pre_03)
@deal.pre(_check_hoeflin_block_pre_04)
@deal.ensure(_check_hoeflin_block_ensure_01)
@deal.ensure(_check_hoeflin_block_ensure_02)
@deal.post(_check_hoeflin_block_post_01)
@deal.post(_check_hoeflin_block_post_02)
@deal.ensure(_check_hoeflin_block_ensure_03)
@deal.post(_check_hoeflin_block_post_03)
@deal.post(_check_hoeflin_block_post_04)
@deal.raises(ValueError, TypeError, OverflowError, ZeroDivisionError)
@deal.has('network', 'random', 'import')
@deal.post(_check_hoeflin_block_post_05)
@deal.post(_check_hoeflin_block_post_06)
def hoeflin_block(
    seed: int, block_index: int, size: int, rare_threshold: float,
) -> dict[int, MomentSummary]:
    """Compute all eight composite-score cases from one common pair of draws.

    The Gaussian aggregate law uses one normal latent factor and one normal
    residual. This is equivalent in distribution to drawing all constituent
    tests for each size and avoids gigabytes of unnecessary score matrices.
    """
    rng = np.random.default_rng(
        np.random.SeedSequence((seed, block_index, 1001)),
    )
    latent = rng.standard_normal(size)
    residual = rng.standard_normal(size)
    result: dict[int, MomentSummary] = {}
    for count in COUNTS:
        variance = 0.6 + 0.4 / count
        mean_score = (
            math.sqrt(0.6) * latent + math.sqrt(0.4 / count) * residual
        )
        composite = mean_score / math.sqrt(variance)
        estimate = math.sqrt(0.6) * mean_score / variance
        result[count] = partial_moment(
            composite, (estimate - latent) ** 2, rare_threshold,
        )
    return result


# Typed predicates for towers_block: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_towers_block_pre_01: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = (
    lambda seed, block_index, size, reference: type(seed) is int
    and 0 <= seed < 2**32
)

_check_towers_block_pre_02: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = (
    lambda seed, block_index, size, reference: type(block_index) is int
    and block_index >= 0
)

_check_towers_block_pre_03: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = (
    lambda seed, block_index, size, reference: type(size) is int
    and 1 <= size <= 2_000_000
)

_check_towers_block_pre_04: Final[
    Callable[[int, int, int, object], bool | str]
] = (
    lambda seed, block_index, size, reference: isinstance(reference, dict)
    and cast(Mapping[object, object], reference).get('project')
    == 'towers-multiple-test-admissions'
)

_check_towers_block_pre_05: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = (lambda seed, block_index, size, reference: len(reference['cases']) == 5)

_check_towers_block_pre_06: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = lambda seed, block_index, size, reference: all(
    0 < case['p_a'] < 1 and 0 < case['p_b'] < 1 for case in reference['cases']
)

_check_towers_block_ensure_01: Final[
    Callable[[int, int, int, ReferenceData, object], bool | str]
] = lambda seed, block_index, size, reference, result: isinstance(
    result, dict,
) and set(
    cast(Mapping[object, object], result),
) == {
    1,
    2,
    3,
    4,
    5,
}

_check_towers_block_post_01: Final[
    Callable[[dict[int, EventCounts]], bool | str]
] = lambda result: all(len(counts) == 4 for counts in result.values())

_check_towers_block_ensure_02: Final[
    Callable[
        [int, int, int, ReferenceData, dict[int, EventCounts]], bool | str,
    ]
] = lambda seed, block_index, size, reference, result: all(
    sum(counts) == size for counts in result.values()
)

_check_towers_block_post_02: Final[
    Callable[[dict[int, EventCounts]], bool | str]
] = lambda result: all(
    all(type(count) is int and count >= 0 for count in counts)
    for counts in result.values()
)

_check_towers_block_ensure_03: Final[
    Callable[
        [int, int, int, ReferenceData, dict[int, EventCounts]], bool | str,
    ]
] = lambda seed, block_index, size, reference, result: len(result) == len(
    reference['cases'],
)

_check_towers_block_pre_07: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = lambda seed, block_index, size, reference: all(
    math.isfinite(float(case['cutoff_a'])) for case in reference['cases']
)

_check_towers_block_pre_08: Final[
    Callable[[int, int, int, ReferenceData], bool | str]
] = lambda seed, block_index, size, reference: all(
    math.isfinite(float(case['cutoff_b'])) for case in reference['cases']
)


@deal.pre(_check_towers_block_pre_01)
@deal.pre(_check_towers_block_pre_02)
@deal.pre(_check_towers_block_pre_03)
@deal.pre(_check_towers_block_pre_04)
@deal.pre(_check_towers_block_pre_05)
@deal.pre(_check_towers_block_pre_06)
# Match the actual reference case enumeration, including its one-based
# indexing, rather than relying on a static inference of the accumulator.
@deal.ensure(_check_towers_block_ensure_01)
@deal.post(_check_towers_block_post_01)
@deal.ensure(_check_towers_block_ensure_02)
@deal.post(_check_towers_block_post_02)
@deal.ensure(_check_towers_block_ensure_03)
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
@deal.has('network', 'random', 'import')
@deal.pre(_check_towers_block_pre_07)
@deal.pre(_check_towers_block_pre_08)
def towers_block(
    seed: int, block_index: int, size: int, reference: ReferenceData,
) -> dict[int, EventCounts]:
    """Classify each paired observation once per admission rule, in one task.

    Cutoffs are computed once by the shared lazy reference task and passed
    to all blocks. The four cells form an exhaustive disjoint partition.
    """
    rng = np.random.default_rng(
        np.random.SeedSequence((seed, block_index, 1002)),
    )
    first = rng.standard_normal(size)
    second = 0.7 * first + math.sqrt(1 - 0.7**2) * rng.standard_normal(size)
    result: dict[int, EventCounts] = {}
    for index, case in enumerate(reference['cases'], 1):
        above_a, above_b = first > case['cutoff_a'], second > case['cutoff_b']
        result[index] = (
            int(np.count_nonzero(~above_a & ~above_b)),
            int(np.count_nonzero(above_a & ~above_b)),
            int(np.count_nonzero(~above_a & above_b)),
            int(np.count_nonzero(above_a & above_b)),
        )
    return result


# Exact key coverage includes both limit cases and fixes cardinality.
# Check the integer types of the zero tail counts as a distinct invariant:
# Python considers False and 0.0 equal to zero.
# Typed predicates for sequential_block: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_sequential_block_pre_01: Final[
    Callable[[int, int, int, int], bool | str]
] = (
    lambda seed, block_index, size, r: type(seed) is int and 0 <= seed < 2**32
)

_check_sequential_block_pre_02: Final[
    Callable[[int, int, int, int], bool | str]
] = (
    lambda seed, block_index, size, r: type(block_index) is int
    and block_index >= 0
)

_check_sequential_block_pre_03: Final[
    Callable[[int, int, int, int], bool | str]
] = (
    lambda seed, block_index, size, r: type(size) is int
    and 1 <= size <= 2_000_000
)

_check_sequential_block_pre_04: Final[
    Callable[[int, int, int, int], bool | str]
] = lambda seed, block_index, size, r: type(r) is int and r in (1, 2, 3)

# Runtime return-class validation must be able to inspect an arbitrary object.
_check_sequential_block_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
)

_check_sequential_block_ensure_01: Final[
    Callable[
        [int, int, int, int, dict[tuple[int, str], MomentSummary]], bool | str,
    ]
] = lambda seed, block_index, size, r, result: set(result) == {
    (k, mode) for k in (1, 2, 10, 0) for mode in ('population', 'conditional')
}

_check_sequential_block_ensure_02: Final[
    Callable[
        [int, int, int, int, dict[tuple[int, str], MomentSummary]], bool | str,
    ]
] = lambda seed, block_index, size, r, result: all(
    type(row['n']) is int and row['n'] == size for row in result.values()
)

_check_sequential_block_post_02: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(
    row['m2'] >= 0 and row['mse_sum'] == 0 for row in result.values()
)

_check_sequential_block_post_03: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(row['counts'] == (0, 0, 0) for row in result.values())

_check_sequential_block_post_04: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(math.isfinite(row['mean']) for row in result.values())

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_check_sequential_block_post_05: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(
    isinstance(cast(object, row['counts']), tuple)
    and all(type(count) is int for count in row['counts'])
    for row in result.values()
)

_check_sequential_block_post_06: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(
    set(row) == {'n', 'mean', 'm2', 'mse_sum', 'counts'}
    for row in result.values()
)

_check_sequential_block_post_07: Final[
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
] = lambda result: all(math.isfinite(row['m2']) for row in result.values())


@deal.pre(_check_sequential_block_pre_01)
@deal.pre(_check_sequential_block_pre_02)
@deal.pre(_check_sequential_block_pre_03)
@deal.pre(_check_sequential_block_pre_04)
@deal.post(_check_sequential_block_post_01)
# Preserve the complete finite/limit case set in a runtime ensure, as
# for the other two loop-populated dictionaries (R23 lint limitation).
@deal.ensure(_check_sequential_block_ensure_01)
@deal.ensure(_check_sequential_block_ensure_02)
@deal.post(_check_sequential_block_post_02)
@deal.post(_check_sequential_block_post_03)
@deal.post(_check_sequential_block_post_04)
@deal.post(_check_sequential_block_post_05)
@deal.raises(ValueError, TypeError, OverflowError, ZeroDivisionError)
@deal.has('network', 'random', 'import')
@deal.post(_check_sequential_block_post_06)
@deal.post(_check_sequential_block_post_07)
def sequential_block(
    seed: int, block_index: int, size: int, r: int,
) -> dict[tuple[int, str], MomentSummary]:
    """Compute all eight conditional/population cases for one starting count.

    The task generates full finite residual vectors for the three requested
    future counts, sharing latent factors and prefix noise as in the recorded
    array method. The k=0 labels denote separate analytic limit laws, not
    a finite empty test battery. Here r is an integer initial-score count,
    not a correlation coefficient. No arrays leave the worker task.
    """
    rng = np.random.default_rng(
        np.random.SeedSequence((seed, block_index, 1003, r)),
    )
    latent = rng.standard_normal(size)
    population_noise = rng.standard_normal((size, r + 10))
    future_noise = rng.standard_normal((size, 10))
    dr = 1 + (r - 1) * 0.6
    posterior = (
        r * math.sqrt(0.6) * (10.0 / 3.0) / dr + math.sqrt(0.4 / dr) * latent
    )
    result: dict[tuple[int, str], MomentSummary] = {}
    for k in (1, 2, 10, 0):
        if k:
            total = r + k
            population = math.sqrt(0.6) * latent + math.sqrt(
                0.4,
            ) * population_noise[:, :total].mean(axis=1)
            conditional = (
                r * (10.0 / 3.0)
                + k * math.sqrt(0.6) * posterior
                + math.sqrt(0.4) * future_noise[:, :k].sum(axis=1)
            ) / total
        else:
            population = math.sqrt(0.6) * latent
            conditional = math.sqrt(0.6) * posterior
        result[k, 'population'] = partial_moment(population)
        result[k, 'conditional'] = partial_moment(conditional)
    return result


# These validators do not index a mapping by the generic MomentKey.
# Unused arguments accept object; used mappings preserve their known types.
# Key-dependent validators below inspect both concrete key schemas.
# The protected generic function still couples its key and block types.
_r78_finish_moment_pre_01: Final[
    Callable[[Mapping[str, object], object, object], bool | str]
] = (
    lambda meta, parts, key: isinstance(meta, dict)
    and {'n_samples', 'project', 'theory_mean', 'theory_variance'}
    <= meta.keys()
)

_r78_finish_moment_pre_02: Final[
    Callable[
        [
            object,
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            object,
        ],
        bool | str,
    ]
] = lambda meta, parts, key: isinstance(parts, list) and bool(parts)

_r78_finish_moment_pre_03: Final[
    Callable[
        [
            object,
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
        ],
        bool | str,
    ]
] = lambda meta, parts, key: all(
    isinstance(block, dict) and key in block for block in parts
)

_r78_finish_moment_pre_04: Final[
    Callable[[Mapping[str, object], object, object], bool | str]
] = (
    lambda meta, parts, key: type(meta['n_samples']) is int
    and meta['n_samples'] >= 2
)

_r78_finish_moment_pre_05: Final[
    Callable[[Mapping[str, object], object, object], bool | str]
] = (
    lambda meta, parts, key: isinstance(meta['theory_variance'], (int, float))
    and not isinstance(meta['theory_variance'], bool)
    and meta['theory_variance'] >= 0
)

_r78_finish_moment_ensure_06: Final[
    Callable[[Mapping[str, object], object, object, object], bool | str]
] = (
    lambda meta, parts, key, result: isinstance(result, dict)
    and cast(Mapping[object, object], result)['n_samples'] == meta['n_samples']
)

_r78_finish_moment_ensure_07: Final[
    Callable[[object, object, object, dict[str, object]], bool | str]
] = lambda meta, parts, key, result: all(
    isinstance(value, float) and value >= 0
    for value in (result['variance'], result['mse'])
)

_r78_finish_moment_ensure_08: Final[
    Callable[[object, object, object, dict[str, object]], bool | str]
] = (
    lambda meta, parts, key, result: type(result['count2']) is int
    and type(result['count3']) is int
    and type(result['count_rare']) is int
    and result['count2'] >= result['count3'] >= result['count_rare'] >= 0
)

_r78_finish_moment_ensure_09: Final[
    Callable[[object, object, object, dict[str, object]], bool | str]
] = lambda meta, parts, key, result: all(
    isinstance(value, float) and value >= 0
    for value in (result['mean_se'], result['mean_error_se'])
)

_r78_finish_moment_ensure_10: Final[
    Callable[[object, object, object, dict[str, object]], bool | str]
] = lambda meta, parts, key, result: all(
    isinstance(value, float) and math.isfinite(value)
    for value in (result['mean'], result['variance'])
)

_r78_finish_moment_ensure_11: Final[
    Callable[
        [Mapping[str, object], object, object, dict[str, object]], bool | str,
    ]
] = lambda meta, parts, key, result: all(
    result[field] == meta[field] for field in ('replicate', 'seed', 'project')
)

# A module-level lambda cannot bind the function's type variable. Use
# the two concrete block schemas and compare their actual keys before
# reading the selected summary. Missing keys fail independently; iterating
# the tiny per-block case map preserves exactly one selected row per block.
_r86_finish_moment_pre_count: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
        ],
        bool,
    ]
] = (
    lambda meta, parts, key: all(key in block for block in parts)
    and sum(
        row['n']
        for block in parts
        for case_key, row in block.items()
        if case_key == key
    )
    == meta['n_samples']
)
_r86_finish_moment_ensure_rare: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
            dict[str, object],
        ],
        bool,
    ]
] = lambda meta, parts, key, result: all(
    key in block for block in parts
) and result[
    'count_rare'
] == sum(
    row['counts'][2]
    for block in parts
    for case_key, row in block.items()
    if case_key == key
)


@deal.pre(_r78_finish_moment_pre_01)
@deal.pre(_r78_finish_moment_pre_02)
@deal.pre(_r78_finish_moment_pre_03)
@deal.pre(_r78_finish_moment_pre_04)
@deal.pre(_r78_finish_moment_pre_05)
@deal.pre(_r86_finish_moment_pre_count)
@deal.ensure(_r78_finish_moment_ensure_06)
@deal.ensure(_r78_finish_moment_ensure_07)
@deal.ensure(_r78_finish_moment_ensure_08)
@deal.ensure(_r78_finish_moment_ensure_09)
@deal.ensure(_r78_finish_moment_ensure_10)
@deal.ensure(_r78_finish_moment_ensure_11)
@deal.raises(ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError)
@deal.has('network')
@deal.ensure(_r86_finish_moment_ensure_rare)
def finish_moment(
    meta: Mapping[str, object],
    parts: Sequence[Mapping[MomentKey, MomentSummary]],
    key: MomentKey,
) -> dict[str, object]:
    """Finalize merged blocks without changing their count or estimator.

    The exact merged size must agree with the experiment metadata before
    dividing the centered sums of squares. Retain the historical summary
    schema and delegate the common moment and interval calculations.
    """
    summary = merge_moments([block[key] for block in parts])
    # Do not depend exclusively on enabled runtime preconditions for
    # sample conservation or for the unbiased variance denominator.
    total = meta.get('n_samples')
    if type(total) is not int or total < 2 or summary['n'] != total:
        raise ValueError(
            'Merged blocks must conserve the declared sample size',
        )
    # Both layers now share the typed heterogeneous record interface.
    return moment_result(
        meta,
        summary['mean'],
        summary['m2'] / (summary['n'] - 1),
        summary['mse_sum'] / summary['n'],
        summary['counts'],
    )


# Typed predicates for finish_event: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_finish_event_pre_01: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference: isinstance(meta, dict)
    and {'n_samples', 'project', 'seed', 'replicate'} <= meta.keys()
)

_check_finish_event_pre_02: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference: meta['project']
    == 'towers-multiple-test-admissions'
)

_check_finish_event_pre_03: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = lambda meta, parts, index, reference: isinstance(parts, list) and bool(
    parts,
)

_check_finish_event_pre_04: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference: type(index) is int
    and 1 <= index <= 5
)

_check_finish_event_pre_05: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            object,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference: isinstance(reference, dict)
    and cast(Mapping[object, object], reference)['project'] == meta['project']
)

_check_finish_event_pre_06: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = lambda meta, parts, index, reference: len(reference['cases']) == 5 and all(
    index in block for block in parts
)

_check_finish_event_pre_07: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference: sum(
        sum(int(count) for count in block[index]) for block in parts
    )
    == meta['n_samples']
)

_check_finish_event_ensure_01: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            object,
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference, result: isinstance(result, dict)
    and cast(Mapping[object, object], result)['case_index'] == index
)

_check_finish_event_ensure_02: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference, result: result['n_samples']
    == meta['n_samples']
)

_check_finish_event_ensure_03: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
] = lambda meta, parts, index, reference, result: all(
    result[field] == sum(block[index][j] for block in parts)
    for j, field in enumerate(('neither', 'a_only', 'b_only', 'both'))
)

_check_finish_event_ensure_04: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference, result: result['replicate']
    == meta['replicate']
    and result['seed'] == meta['seed']
)

_check_finish_event_ensure_05: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference, result: isinstance(
        result['joint'], float,
    )
    and isinstance(result['union'], float)
    and 0 <= result['joint'] <= result['union'] <= 1
)

_check_finish_event_ensure_06: Final[
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
] = (
    lambda meta, parts, index, reference, result: isinstance(
        result['joint_low'], float,
    )
    and isinstance(result['joint'], float)
    and isinstance(result['joint_high'], float)
    and 0
    <= result['joint_low']
    <= result['joint']
    <= result['joint_high']
    <= 1
)


@deal.pre(_check_finish_event_pre_01)
@deal.pre(_check_finish_event_pre_02)
@deal.pre(_check_finish_event_pre_03)
@deal.pre(_check_finish_event_pre_04)
@deal.pre(_check_finish_event_pre_05)
@deal.pre(_check_finish_event_pre_06)
@deal.pre(_check_finish_event_pre_07)
@deal.ensure(_check_finish_event_ensure_01)
@deal.ensure(_check_finish_event_ensure_02)
@deal.ensure(_check_finish_event_ensure_03)
@deal.ensure(_check_finish_event_ensure_04)
@deal.ensure(_check_finish_event_ensure_05)
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
@deal.has('network')
@deal.ensure(_check_finish_event_ensure_06)
def finish_event(
    meta: Mapping[str, object],
    parts: Sequence[Mapping[int, EventCounts]],
    index: int,
    reference: ReferenceData,
) -> dict[str, object]:
    """Reduce validated disjoint block cells without concealing corruption.

    Each worker emits four nonnegative Python integer counts for each case.
    Reject invalid cells before summing, since a negative block count can
    otherwise cancel a positive count from another block. The aggregate
    must conserve the declared sample size. Individual block sizes are
    not carried by this interface, so only positivity and aggregate size
    can be established here, not each block's original requested size.
    """
    if type(index) is not int or not 1 <= index <= len(reference['cases']):
        raise ValueError('Invalid event case index')
    case = reference['cases'][index - 1]
    if case['case_index'] != index:
        raise ValueError(
            'Reference case identity does not match the requested index',
        )
    complete_meta: dict[str, object] = dict(meta)
    complete_meta.update(
        {
            'case_index': case['case_index'],
            'label': case['label'],
            'p_a': case['p_a'],
            'p_b': case['p_b'],
            'theory_joint': case['theory_joint'],
            'cutoff_a': case['cutoff_a'],
            'cutoff_b': case['cutoff_b'],
        },
    )
    total = meta.get('n_samples')
    if type(total) is not int or total < 2 or not parts:
        raise ValueError(
            'Event blocks require a declared sample of at least two '
            'observations',
        )
    cells = [0, 0, 0, 0]
    for block in parts:
        counts = block[index]
        if len(counts) != 4 or any(
            type(count) is not int or count < 0 for count in counts
        ):
            raise ValueError('An event block has invalid integer cells')
        if sum(counts) == 0:
            raise ValueError('An event block must contain observations')
        for j, count in enumerate(counts):
            cells[j] += count
    if sum(cells) != total:
        raise ValueError('Event blocks must conserve the declared sample size')
    # The public wrapper has the same typed, heterogeneous record shape.
    return event_result(complete_meta, tuple(cells))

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
The shared Dask compute and delayed adapters preserve the upstream callable
identities for all report and test graph builders.

Researcher/requester: Anders Hellström.
AI disclosure: OpenAI ChatGPT/Codex assisted algorithms, contracts, and tests.
"""

# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import math
from collections.abc import Callable, Mapping
from importlib import import_module
from typing import Final, NamedTuple, cast

import dask.base as dask_base
import deal
import numpy as np

# Public compatibility imports preserve the original worker/test interface.
from library.python import moments, statistics
from library.python.moments import MomentSummary
from library.python.numeric import exact_python_int
from reporting import block_finalization

# Maintain the established worker, reference-schema, and reducer API.
EventCounts = block_finalization.EventCounts
ReferenceCase = block_finalization.ReferenceCase
ReferenceData = block_finalization.ReferenceData
finish_moment = block_finalization.finish_moment
finish_event = block_finalization.finish_event
moment_result = statistics.moment_result
event_result = statistics.event_result

# Public identity-preserving aliases of the shared moment library.
merge_moments = moments.merge_moments
partial_moment = moments.partial_moment

# Keep Dask's public compute function; its inferred variadic interface
# is incomplete in the pinned release. Resolve the real results only at
# the checked tuple/schema boundary, never by asserting their contents.
_COMPUTE: Final[Callable[..., object]] = cast(
    Callable[..., object], dask_base.compute,
)
compute = _COMPUTE
# Access the canonical module rather than its identically named package
# attribute: dask.delayed is both a submodule and the public curry object.
# The pinned factory wraps supplied functions in callable Delayed leaves.
# Keep the exact factory identity and arguments; the Python call checks
# the returned wrapper's callability and each graph checks its actual
# resulting task. No result schema or concrete task type is asserted here.
_raw_delayed_factory: object = cast(
    object, import_module('dask.delayed').delayed,
)
if not callable(_raw_delayed_factory):
    raise TypeError('Dask delayed factory must be callable')
_DELAYED: Final[Callable[..., Callable[..., object]]] = cast(
    Callable[..., Callable[..., object]], _raw_delayed_factory,
)
delayed = _DELAYED
# Vectorized worker tasks own these blocks; only dictionaries of scalar
# sufficient statistics are transferred to the Dask scheduler.
COUNTS = (1, 2, 3, 4, 5, 10, 100, 1000)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[int, int, int, float], bool | str]
type _PolicyValidator2 = (
    Callable[
        [int, int, int, float, dict[int, MomentSummary]], bool | str,
    ]
)
type _PolicyValidator3 = Callable[[dict[int, MomentSummary]], bool | str]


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
class DealPolicyHoeflinBlock(NamedTuple):
    """Immutable named validators for hoeflin block."""

    pre_01: _PolicyValidator1
    pre_02: _PolicyValidator1
    pre_03: _PolicyValidator1
    pre_04: _PolicyValidator1
    ensure_01: Callable[[int, int, int, float, object], bool | str]
    ensure_02: _PolicyValidator2
    post_01: _PolicyValidator3
    post_02: _PolicyValidator3
    ensure_03: _PolicyValidator2
    post_03: _PolicyValidator3
    post_04: _PolicyValidator3
    post_05: _PolicyValidator3
    post_06: _PolicyValidator3


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1,
        Callable[[int, int, int, float, object], bool | str],
        _PolicyValidator2, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator2, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator3, _PolicyValidator3,
    ]
] = (
    # pre_01
    (
        lambda seed, block_index, size, rare_threshold: exact_python_int(seed)
        and 0 <= seed < 2**32
    ),
    # pre_02
    (
        lambda seed, block_index, size, rare_threshold: exact_python_int(
            block_index,
        )
        and block_index >= 0
    ),
    # pre_03
    (
        lambda seed, block_index, size, rare_threshold: exact_python_int(size)
        and 1 <= size <= 2000000
    ),
    # pre_04
    (
        lambda seed, block_index, size, rare_threshold: type(rare_threshold)
        is float
        and math.isfinite(rare_threshold)
        and (rare_threshold > 3)
    ),
    # ensure_01
    (
        lambda seed, block_index, size, rare_threshold, result: isinstance(
            result, dict,
        )
        and set(cast(Mapping[object, object], result)) == set(COUNTS)
    ),
    # ensure_02
    (
        lambda seed, block_index, size, rare_threshold, result: all(
            (
                exact_python_int(row['n']) and row['n'] == size
                for row in result.values()
            ),
        )
    ),
    # post_01
    (
        lambda result: all(
            (
                row['m2'] >= 0 and row['mse_sum'] >= 0
                for row in result.values()
            ),
        )
    ),
    # post_02
    (
        lambda result: all(
            (
                row['counts'][0] >= row['counts'][1] >= row['counts'][2] >= 0
                for row in result.values()
            ),
        )
    ),
    # ensure_03
    (
        lambda seed, block_index, size, rare_threshold, result: all(
            (row['counts'][0] <= size for row in result.values()),
        )
    ),
    # post_03
    (
        lambda result: all(
            (math.isfinite(row['mean']) for row in result.values()),
        )
    ),
    # post_04
    (
        lambda result: all(
            (math.isfinite(row['m2']) for row in result.values()),
        )
    ),
    # post_05
    (
        lambda result: all(
            (
                len(row['counts']) == 3
                and all((exact_python_int(count) for count in row['counts']))
                for row in result.values()
            ),
        )
    ),
    # post_06
    (
        lambda result: all(
            (math.isfinite(row['mse_sum']) for row in result.values()),
        )
    ),
)


_DEAL_POLICY_01: Final[DealPolicyHoeflinBlock] = (
    DealPolicyHoeflinBlock(*_DEAL_ARGS_01)
)


# Contract: Before call: (seed has the exact built-in integer type; and seed
#   lies in [0, 2 ** 32)).
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: (block_index has the exact built-in integer type; and
#   block_index is at least 0).
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: (size has the exact built-in integer type; and size
#   lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: (the exact runtime type of rare_threshold is identical
#   to float; and rare_threshold is finite; and rare_threshold is greater than
#   3).
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: Input/output relation: (result is an instance of dict; and the set
#   of result equals the set of COUNTS).
@deal.ensure(_DEAL_POLICY_01.ensure_01)
# Contract: Input/output relation: for every row in the values of result,
#   (row['n'] has the exact built-in integer type; and row['n'] equals size).
@deal.ensure(_DEAL_POLICY_01.ensure_02)
# Contract: On return: for every row in the values of result, (row['m2'] is at
#   least 0; and row['mse_sum'] is at least 0).
@deal.post(_DEAL_POLICY_01.post_01)
# Contract: On return: for every row in the values of result, row['counts'][0]
#   is at least row['counts'][1]; and row['counts'][1] is at least
#   row['counts'][2]; and row['counts'][2] is at least 0.
@deal.post(_DEAL_POLICY_01.post_02)
# Contract: Input/output relation: for every row in the values of result,
#   row['counts'][0] is at most size.
@deal.ensure(_DEAL_POLICY_01.ensure_03)
# Contract: On return: for every row in the values of result, row['mean'] is
#   finite.
@deal.post(_DEAL_POLICY_01.post_03)
# Contract: On return: for every row in the values of result, row['m2'] is
#   finite.
@deal.post(_DEAL_POLICY_01.post_04)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError.
@deal.raises(ValueError, TypeError, OverflowError, ZeroDivisionError)
# Contract: Allow only these declared Deal effects: network, random, import.
@deal.has('network', 'random', 'import')
# Contract: On return: for every row in the values of result, (the number of
#   items in row['counts'] equals 3; and for every count in row['counts'],
#   count has the exact built-in integer type).
@deal.post(_DEAL_POLICY_01.post_05)
# Contract: On return: for every row in the values of result, row['mse_sum'] is
#   finite.
@deal.post(_DEAL_POLICY_01.post_06)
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator4 = Callable[[int, int, int, ReferenceData], bool | str]
type _PolicyValidator5 = Callable[[dict[int, EventCounts]], bool | str]
type _PolicyValidator6 = (
    Callable[
        [int, int, int, ReferenceData, dict[int, EventCounts]], bool | str,
    ]
)


# Typed predicates for towers_block: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyTowersBlock(NamedTuple):
    """Immutable named validators for towers block."""

    pre_01: _PolicyValidator4
    pre_02: _PolicyValidator4
    pre_03: _PolicyValidator4
    pre_04: Callable[[int, int, int, object], bool | str]
    pre_05: _PolicyValidator4
    pre_06: _PolicyValidator4
    ensure_01: Callable[[int, int, int, ReferenceData, object], bool | str]
    post_01: _PolicyValidator5
    ensure_02: _PolicyValidator6
    post_02: _PolicyValidator5
    ensure_03: _PolicyValidator6
    pre_07: _PolicyValidator4
    pre_08: _PolicyValidator4


_DEAL_ARGS_02: Final[
    tuple[
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        Callable[[int, int, int, object], bool | str], _PolicyValidator4,
        _PolicyValidator4,
        Callable[[int, int, int, ReferenceData, object], bool | str],
        _PolicyValidator5, _PolicyValidator6, _PolicyValidator5,
        _PolicyValidator6, _PolicyValidator4, _PolicyValidator4,
    ]
] = (
    # pre_01
    (
        lambda seed, block_index, size, reference: exact_python_int(seed)
        and 0 <= seed < 2**32
    ),
    # pre_02
    (
        lambda seed, block_index, size, reference: exact_python_int(
            block_index,
        )
        and block_index >= 0
    ),
    # pre_03
    (
        lambda seed, block_index, size, reference: exact_python_int(size)
        and 1 <= size <= 2000000
    ),
    # pre_04
    (
        lambda seed, block_index, size, reference: isinstance(reference, dict)
        and cast(Mapping[object, object], reference).get('project')
        == 'towers-multiple-test-admissions'
    ),
    # pre_05
    (
        lambda seed, block_index, size, reference: len(reference['cases']) == 5
    ),
    # pre_06
    (
        lambda seed, block_index, size, reference: all(
            (
                0 < case['p_a'] < 1 and 0 < case['p_b'] < 1
                for case in reference['cases']
            ),
        )
    ),
    # ensure_01
    (
        lambda seed, block_index, size, reference, result: isinstance(
            result, dict,
        )
        and set(cast(Mapping[object, object], result)) == {1, 2, 3, 4, 5}
    ),
    # post_01
    (
        lambda result: all(len(counts) == 4 for counts in result.values())
    ),
    # ensure_02
    (
        lambda seed, block_index, size, reference, result: all(
            (sum(counts) == size for counts in result.values()),
        )
    ),
    # post_02
    (
        lambda result: all(
            (
                all(exact_python_int(count) and count >= 0 for count in counts)
                for counts in result.values()
            ),
        )
    ),
    # ensure_03
    (
        lambda seed, block_index, size, reference, result: len(result)
        == len(reference['cases'])
    ),
    # pre_07
    (
        lambda seed, block_index, size, reference: all(
            (
                math.isfinite(float(case['cutoff_a']))
                for case in reference['cases']
            ),
        )
    ),
    # pre_08
    (
        lambda seed, block_index, size, reference: all(
            (
                math.isfinite(float(case['cutoff_b']))
                for case in reference['cases']
            ),
        )
    ),
)


_DEAL_POLICY_02: Final[DealPolicyTowersBlock] = (
    DealPolicyTowersBlock(*_DEAL_ARGS_02)
)


# Contract: Before call: (seed has the exact built-in integer type; and seed
#   lies in [0, 2 ** 32)).
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: Before call: (block_index has the exact built-in integer type; and
#   block_index is at least 0).
@deal.pre(_DEAL_POLICY_02.pre_02)
# Contract: Before call: (size has the exact built-in integer type; and size
#   lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_02.pre_03)
# Contract: Before call: (reference is an instance of dict; and
#   cast(Mapping[object, object], reference).get('project') equals
#   'towers-multiple-test-admissions').
@deal.pre(_DEAL_POLICY_02.pre_04)
# Contract: Before call: the number of items in reference['cases'] equals 5.
@deal.pre(_DEAL_POLICY_02.pre_05)
# Contract: Before call: for every case in reference['cases'], (case['p_a']
#   lies in (0, 1); and case['p_b'] lies in (0, 1)).
@deal.pre(_DEAL_POLICY_02.pre_06)
# Match the actual reference case enumeration, including its one-based
# indexing, rather than relying on a static inference of the accumulator.
# Contract: Input/output relation: (result is an instance of dict; and the set
#   of result equals {1, 2, 3, 4, 5}).
@deal.ensure(_DEAL_POLICY_02.ensure_01)
# Contract: On return: for every counts in the values of result, the number of
#   items in counts equals 4.
@deal.post(_DEAL_POLICY_02.post_01)
# Contract: Input/output relation: for every counts in the values of result,
#   the sum of counts equals size.
@deal.ensure(_DEAL_POLICY_02.ensure_02)
# Contract: On return: for every counts in the values of result, for every
#   count in counts, (count has the exact built-in integer type; and count is
#   at least 0).
@deal.post(_DEAL_POLICY_02.post_02)
# Contract: Input/output relation: the number of items in result equals the
#   number of items in reference['cases'].
@deal.ensure(_DEAL_POLICY_02.ensure_03)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, KeyError.
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
# Contract: Allow only these declared Deal effects: network, random, import.
@deal.has('network', 'random', 'import')
# Contract: Before call: for every case in reference['cases'],
#   float(case['cutoff_a']) is finite.
@deal.pre(_DEAL_POLICY_02.pre_07)
# Contract: Before call: for every case in reference['cases'],
#   float(case['cutoff_b']) is finite.
@deal.pre(_DEAL_POLICY_02.pre_08)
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[int, int, int, int], bool | str]
type _PolicyValidator8 = (
    Callable[
        [int, int, int, int, dict[tuple[int, str], MomentSummary]], bool | str,
    ]
)
type _PolicyValidator9 = (
    Callable[[dict[tuple[int, str], MomentSummary]], bool | str]
)


# Exact key coverage includes both limit cases and fixes cardinality.
# Check the integer types of the zero tail counts as a distinct invariant:
# Python considers False and 0.0 equal to zero.
# Typed predicates for sequential_block: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySequentialBlock(NamedTuple):
    """Immutable named validators for sequential block."""

    pre_01: _PolicyValidator7
    pre_02: _PolicyValidator7
    pre_03: _PolicyValidator7
    pre_04: _PolicyValidator7
    post_01: Callable[[object], bool | str]
    ensure_01: _PolicyValidator8
    ensure_02: _PolicyValidator8
    post_02: _PolicyValidator9
    post_03: _PolicyValidator9
    post_04: _PolicyValidator9
    post_05: _PolicyValidator9
    post_06: _PolicyValidator9
    post_07: _PolicyValidator9


_DEAL_ARGS_03: Final[
    tuple[
        _PolicyValidator7, _PolicyValidator7, _PolicyValidator7,
        _PolicyValidator7, Callable[[object], bool | str], _PolicyValidator8,
        _PolicyValidator8, _PolicyValidator9, _PolicyValidator9,
        _PolicyValidator9, _PolicyValidator9, _PolicyValidator9,
        _PolicyValidator9,
    ]
] = (
    # pre_01
    (
        lambda seed, block_index, size, r: exact_python_int(seed)
        and 0 <= seed < 2**32
    ),
    # pre_02
    (
        lambda seed, block_index, size, r: exact_python_int(block_index)
        and block_index >= 0
    ),
    # pre_03
    (
        lambda seed, block_index, size, r: exact_python_int(size)
        and 1 <= size <= 2000000
    ),
    # pre_04
    (
        lambda seed, block_index, size, r: exact_python_int(r)
        and r in (1, 2, 3)
    ),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    # post_01
    (lambda result: isinstance(result, dict)),
    # ensure_01
    (
        lambda seed, block_index, size, r, result: set(result)
        == {
            (k, mode)
            for k in (1, 2, 10, 0)
            for mode in ('population', 'conditional')
        }
    ),
    # ensure_02
    (
        lambda seed, block_index, size, r, result: all(
            (
                exact_python_int(row['n']) and row['n'] == size
                for row in result.values()
            ),
        )
    ),
    # post_02
    (
        lambda result: all(
            (
                row['m2'] >= 0 and row['mse_sum'] == 0
                for row in result.values()
            ),
        )
    ),
    # post_03
    (
        lambda result: all(
            (row['counts'] == (0, 0, 0) for row in result.values()),
        )
    ),
    # post_04
    (
        lambda result: all(
            (math.isfinite(row['mean']) for row in result.values()),
        )
    ),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    # post_05
    (
        lambda result: all(
            (
                isinstance(cast(object, row['counts']), tuple)
                and all((exact_python_int(count) for count in row['counts']))
                for row in result.values()
            ),
        )
    ),
    # post_06
    (
        lambda result: all(
            (
                set(row) == {'n', 'mean', 'm2', 'mse_sum', 'counts'}
                for row in result.values()
            ),
        )
    ),
    # post_07
    (
        lambda result: all(
            (math.isfinite(row['m2']) for row in result.values()),
        )
    ),
)


_DEAL_POLICY_03: Final[DealPolicySequentialBlock] = (
    DealPolicySequentialBlock(*_DEAL_ARGS_03)
)


# Contract: Before call: (seed has the exact built-in integer type; and seed
#   lies in [0, 2 ** 32)).
@deal.pre(_DEAL_POLICY_03.pre_01)
# Contract: Before call: (block_index has the exact built-in integer type; and
#   block_index is at least 0).
@deal.pre(_DEAL_POLICY_03.pre_02)
# Contract: Before call: (size has the exact built-in integer type; and size
#   lies in [1, 2000000]).
@deal.pre(_DEAL_POLICY_03.pre_03)
# Contract: Before call: (r has the exact built-in integer type; and r belongs
#   to (1, 2, 3)).
@deal.pre(_DEAL_POLICY_03.pre_04)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_03.post_01)
# Preserve the complete finite/limit case set in a runtime ensure, as
# for the other two loop-populated dictionaries (R23 lint limitation).
# Contract: Input/output relation: the set of result equals {(k, mode) for k in
#   (1, 2, 10, 0) for mode in ('population', 'conditional')}.
@deal.ensure(_DEAL_POLICY_03.ensure_01)
# Contract: Input/output relation: for every row in the values of result,
#   (row['n'] has the exact built-in integer type; and row['n'] equals size).
@deal.ensure(_DEAL_POLICY_03.ensure_02)
# Contract: On return: for every row in the values of result, (row['m2'] is at
#   least 0; and row['mse_sum'] equals 0).
@deal.post(_DEAL_POLICY_03.post_02)
# Contract: On return: for every row in the values of result, row['counts']
#   equals (0, 0, 0).
@deal.post(_DEAL_POLICY_03.post_03)
# Contract: On return: for every row in the values of result, row['mean'] is
#   finite.
@deal.post(_DEAL_POLICY_03.post_04)
# Contract: On return: for every row in the values of result, (row['counts'] is
#   an instance of tuple; and for every count in row['counts'], count has the
#   exact built-in integer type).
@deal.post(_DEAL_POLICY_03.post_05)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, ZeroDivisionError.
@deal.raises(ValueError, TypeError, OverflowError, ZeroDivisionError)
# Contract: Allow only these declared Deal effects: network, random, import.
@deal.has('network', 'random', 'import')
# Contract: On return: for every row in the values of result, the set of row
#   equals {'n', 'mean', 'm2', 'mse_sum', 'counts'}.
@deal.post(_DEAL_POLICY_03.post_06)
# Contract: On return: for every row in the values of result, row['m2'] is
#   finite.
@deal.post(_DEAL_POLICY_03.post_07)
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

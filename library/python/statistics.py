"""Pure statistical summaries evaluated inside the Dask report task graph.

Dask Array supplies the sample reductions.  These small functions interpret
those reductions, reuse SciPy's maintained confidence-interval algorithms,
and preserve enough metadata to pool complete replicates correctly.  They
perform no I/O and never draw or replace random seeds after seeing a result.
"""

# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import json
import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, SupportsIndex, TypedDict, cast

import deal
from scipy.stats import binomtest, chi2, norm

from library.python.moments import MomentSummary, merge_moments
from library.python.numeric import exact_python_int

HOEFLIN = 'hoeflin-ferguson'
TOWERS = 'towers-multiple-test-admissions'
SEQUENTIAL = 'sequential-conditional-means'
PROJECTS = (HOEFLIN, TOWERS, SEQUENTIAL)
COMMON = {'project', 'n_samples', 'replicate', 'seed'}
MOMENT_META = COMMON | {'theory_mean', 'theory_variance'}
# The ordered reference projection drives graph construction; the same
# fields form the required event metadata schema, independent of order.
EVENT_CASE_FIELDS: Final[tuple[str, ...]] = (
    'case_index',
    'label',
    'p_a',
    'p_b',
    'theory_joint',
    'cutoff_a',
    'cutoff_b',
)
EVENT_META = COMMON | set(EVENT_CASE_FIELDS)


class AdmissionRow(TypedDict):
    """Analytic Gaussian admission probabilities and cutoffs for one case.

    The case label is textual; all other fields are real-valued model
    quantities. Declaration order matches ADMISSION_FIELDS for CSV output.
    """

    case: str
    rho: float
    cutoff_a_z: float
    cutoff_b_z: float
    p_a: float
    p_b: float
    joint: float
    union: float
    conditional_b_given_a: float
    conditional_a_given_b: float
    phi: float


class GridRow(TypedDict):
    """Historical BASIC grid comparison at one integer IQ cutoff.

    Continuous and discretized probabilities retain distinct field names.
    The schema mirrors GRID_FIELDS without changing the stored values.
    """

    cutoff_iq: int
    marginal_continuous: float
    joint_continuous: float
    conditional_continuous: float
    grid_joint: float
    grid_marginal: float
    grid_conditional: float
    published_rounded_denominator: float
    grid_div_rounded: float
    published_joint: float
    grid_minus_published: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[Mapping[str, object]], bool | str]
type _PolicyValidator2 = Callable[[object], bool | str]
type _PolicyValidator3 = Callable[[tuple[int, int, int]], bool | str]
type _PolicyValidator4 = (
    Callable[
        [Mapping[str, object], tuple[int, int, int]], bool | str,
    ]
)


# Validate and normalize stream identifiers at the statistical boundary.
# NumPy Integral values are accepted here and converted to exact Python
# integers; the downstream JSON report projection is deliberately stricter.
# Typed predicates for sample_identifiers: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySampleIdentifiers(NamedTuple):
    """Immutable named validators for sample identifiers."""

    pre_01: _PolicyValidator1
    pre_02: _PolicyValidator1
    pre_03: _PolicyValidator1
    pre_04: _PolicyValidator1
    post_01: _PolicyValidator2
    post_02: _PolicyValidator3
    post_03: _PolicyValidator3
    post_04: _PolicyValidator3
    post_05: _PolicyValidator3
    post_06: _PolicyValidator3
    post_07: _PolicyValidator3
    ensure_01: _PolicyValidator4
    ensure_02: _PolicyValidator4
    ensure_03: _PolicyValidator4


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator2, _PolicyValidator3,
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4,
    ]
] = (
    # pre_01
    (lambda meta: isinstance(meta, dict)),
    # pre_02
    (lambda meta: 'n_samples' in meta),
    # pre_03
    (lambda meta: 'replicate' in meta),
    # pre_04
    (lambda meta: 'seed' in meta),
    # post_01
    (
        lambda result: isinstance(result, tuple)
        and len(cast(Sequence[object], result)) == 3
    ),
    # post_02
    (lambda result: exact_python_int(result[0])),
    # post_03
    (lambda result: exact_python_int(result[1])),
    # post_04
    (lambda result: exact_python_int(result[2])),
    # post_05
    (lambda result: result[0] >= 2),
    # post_06
    (lambda result: result[1] >= 0),
    # post_07
    (lambda result: result[2] >= 0),
    # ensure_01
    (lambda meta, result: result[0] == meta['n_samples']),
    # ensure_02
    (lambda meta, result: result[1] == meta['replicate']),
    # ensure_03
    (lambda meta, result: result[2] == meta['seed']),
)


_DEAL_POLICY_01: Final[DealPolicySampleIdentifiers] = (
    DealPolicySampleIdentifiers(*_DEAL_ARGS_01)
)


@deal.pre(_DEAL_POLICY_01.pre_01)
@deal.pre(_DEAL_POLICY_01.pre_02)
@deal.pre(_DEAL_POLICY_01.pre_03)
@deal.pre(_DEAL_POLICY_01.pre_04)
@deal.post(_DEAL_POLICY_01.post_01)
@deal.post(_DEAL_POLICY_01.post_02)
@deal.post(_DEAL_POLICY_01.post_03)
@deal.post(_DEAL_POLICY_01.post_04)
@deal.post(_DEAL_POLICY_01.post_05)
@deal.post(_DEAL_POLICY_01.post_06)
@deal.post(_DEAL_POLICY_01.post_07)
@deal.ensure(_DEAL_POLICY_01.ensure_01)
@deal.ensure(_DEAL_POLICY_01.ensure_02)
@deal.ensure(_DEAL_POLICY_01.ensure_03)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def sample_identifiers(meta: Mapping[str, object]) -> tuple[int, int, int]:
    """Return the exact sample size, replicate index and stream seed.

    The minimum size of two is required for the unbiased sample variance
    and is also the established event-summary domain. Both identifiers
    are nonnegative. Reject bool before Integral membership and normalize
    NumPy integer scalars without passing them through binary64.
    Missing metadata is a domain error, not a lookup exception: the
    runtime preconditions require all three keys, and the body rejects
    absent values even if contracts are disabled. No identifier is invented
    or reassigned. The exception set agrees with both summary constructors.
    """
    values: list[int] = []
    for field in ('n_samples', 'replicate', 'seed'):
        # None is outside the identifier domain, whether absent or explicit.
        # Using get avoids introducing a KeyError into either constructor.
        value = meta.get(field)
        if isinstance(value, bool) or not isinstance(value, numbers.Integral):
            raise ValueError(f'{field} must be an integer')
        exact = int(value)
        if exact < (2 if field == 'n_samples' else 0):
            raise ValueError(f'{field} is outside its domain')
        values.append(exact)
    return values[0], values[1], values[2]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator5 = (
    Callable[[int, float, float, float, float, float], bool | str]
)
type _PolicyValidator6 = (
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
)


# Sequential reporting uses a single affine IQ scale. Keeping the
# transformation separate makes the model-independent moment logic clearer.
# Typed predicates for _sequential_iq_fields: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySequentialIqFields(NamedTuple):
    """Immutable named validators for sequential iq fields."""

    pre_01: _PolicyValidator5
    pre_02: _PolicyValidator5
    pre_03: _PolicyValidator5
    pre_04: _PolicyValidator5
    pre_05: _PolicyValidator5
    pre_06: _PolicyValidator5
    ensure_01: _PolicyValidator6
    ensure_02: _PolicyValidator6
    ensure_03: _PolicyValidator6
    ensure_04: _PolicyValidator6
    ensure_05: _PolicyValidator6
    post_01: Callable[[dict[str, float]], bool | str]
    ensure_06: _PolicyValidator6


_DEAL_ARGS_02: Final[
    tuple[
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator5,
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator5,
        _PolicyValidator6, _PolicyValidator6, _PolicyValidator6,
        _PolicyValidator6, _PolicyValidator6,
        Callable[[dict[str, float]], bool | str], _PolicyValidator6,
    ]
] = (
    # pre_01
    (
        lambda n, mean, mu, variance, v, se: exact_python_int(n) and n >= 2
    ),
    # pre_02
    (lambda n, mean, mu, variance, v, se: math.isfinite(mean)),
    # pre_03
    (lambda n, mean, mu, variance, v, se: math.isfinite(mu)),
    # pre_04
    (
        lambda n, mean, mu, variance, v, se: math.isfinite(variance)
        and variance >= 0
    ),
    # pre_05
    (
        lambda n, mean, mu, variance, v, se: math.isfinite(v) and v >= 0
    ),
    # pre_06
    (
        lambda n, mean, mu, variance, v, se: math.isfinite(se) and se >= 0
    ),
    # ensure_01
    (
        lambda n, mean, mu, variance, v, se, result: result['mean_iq']
        == 100 + 15 * mean
    ),
    # ensure_02
    (
        lambda n, mean, mu, variance, v, se, result: result[
            'theory_mean_iq'
        ]
        == 100 + 15 * mu
    ),
    # ensure_03
    (
        lambda n, mean, mu, variance, v, se, result: result['sd_iq']
        == 15 * math.sqrt(variance)
    ),
    # ensure_04
    (
        lambda n, mean, mu, variance, v, se, result: result['theory_sd_iq']
        == 15 * math.sqrt(v)
    ),
    # ensure_05
    (
        lambda n, mean, mu, variance, v, se, result: result['mean_se_iq']
        == 15 * se
    ),
    # post_01
    (
        lambda result: 0 <= result['sd_low_iq'] <= result['sd_high_iq']
    ),
    # ensure_06
    (
        lambda n, mean, mu, variance, v, se, result: variance != 0
        or result['sd_low_iq'] == result['sd_high_iq'] == 0
    ),
)


_DEAL_POLICY_02: Final[DealPolicySequentialIqFields] = (
    DealPolicySequentialIqFields(*_DEAL_ARGS_02)
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.pre(_DEAL_POLICY_02.pre_04)
@deal.pre(_DEAL_POLICY_02.pre_05)
@deal.pre(_DEAL_POLICY_02.pre_06)
@deal.ensure(_DEAL_POLICY_02.ensure_01)
@deal.ensure(_DEAL_POLICY_02.ensure_02)
@deal.ensure(_DEAL_POLICY_02.ensure_03)
@deal.ensure(_DEAL_POLICY_02.ensure_04)
@deal.ensure(_DEAL_POLICY_02.ensure_05)
@deal.post(_DEAL_POLICY_02.post_01)
@deal.ensure(_DEAL_POLICY_02.ensure_06)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def _sequential_iq_fields(
    n: int, mean: float, mu: float, variance: float, v: float, se: float,
) -> dict[str, float]:
    """Convert standardized sequential moments to IQ units and SD bounds.

    The affine shift applies only to means; standard deviations and standard
    errors scale by fifteen. The pointwise normal-model variance interval
    uses SciPy chi-square quantiles with n minus one degrees of freedom.
    Preserve zero-width intervals for a deterministic observed sample.
    """
    low = math.sqrt((n - 1) * variance / float(chi2.ppf(0.975, n - 1)))
    high = math.sqrt((n - 1) * variance / float(chi2.ppf(0.025, n - 1)))
    return {
        'mean_iq': 100 + 15 * mean,
        'theory_mean_iq': 100 + 15 * mu,
        'sd_iq': 15 * math.sqrt(variance),
        'theory_sd_iq': 15 * math.sqrt(v),
        'mean_se_iq': 15 * se,
        'sd_low_iq': 15 * low,
        'sd_high_iq': 15 * high,
    }


class MomentEstimates(TypedDict):
    """Common derived moment fields before project-specific rescaling.

    Mean, variance, MSE and SD are in the standardized simulation units.
    Counts remain exact integers. The rare-event interval is exact binomial;
    the two less extreme threshold intervals use Wilson's method.
    """

    mean: float
    variance: float
    mse: float
    mean_se: float
    mean_error_se: float
    observed_sd: float
    count2: int
    count3: int
    count_rare: int
    rate2: float
    rate3: float
    rate_rare: float
    rare_low: float
    rare_high: float
    rate2_low: float
    rate2_high: float
    rate3_low: float
    rate3_high: float
    theory_rate2: float
    theory_rate3: float
    theory_rate_rare: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = (
    Callable[
        [int, object, object, object, Sequence[object], Mapping[str, object]],
        bool | str,
    ]
)
type _PolicyValidator8 = (
    Callable[
        [
            int,
            object,
            object,
            object,
            Sequence[object],
            Mapping[str, object],
            MomentEstimates,
        ],
        bool | str,
    ]
)
type _PolicyValidator9 = Callable[[MomentEstimates], bool | str]


# Separate model-independent moment calculations from case metadata and
# project-specific IQ units. The flat publication record remains unchanged.
# Typed predicates for moment_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyMomentEstimates(NamedTuple):
    """Immutable named validators for moment estimates."""

    pre_01: _PolicyValidator7
    pre_02: _PolicyValidator7
    pre_03: _PolicyValidator7
    ensure_01: _PolicyValidator8
    ensure_02: _PolicyValidator8
    ensure_03: _PolicyValidator8
    ensure_04: _PolicyValidator8
    ensure_05: _PolicyValidator8
    post_01: _PolicyValidator9
    post_02: _PolicyValidator9
    post_03: _PolicyValidator9
    post_04: _PolicyValidator9
    post_05: _PolicyValidator9
    post_06: _PolicyValidator9
    post_07: _PolicyValidator9
    post_08: _PolicyValidator9


_DEAL_ARGS_03: Final[
    tuple[
        _PolicyValidator7, _PolicyValidator7, _PolicyValidator7,
        _PolicyValidator8, _PolicyValidator8, _PolicyValidator8,
        _PolicyValidator8, _PolicyValidator8, _PolicyValidator9,
        _PolicyValidator9, _PolicyValidator9, _PolicyValidator9,
        _PolicyValidator9, _PolicyValidator9, _PolicyValidator9,
        _PolicyValidator9,
    ]
] = (
    # pre_01
    (
        lambda n, mean, variance, mse, counts, meta: exact_python_int(n)
        and n >= 2
    ),
    # pre_02
    (
        lambda n, mean, variance, mse, counts, meta: isinstance(
            counts, (tuple, list),
        )
        and len(counts) == 3
    ),
    # pre_03
    (
        lambda n, mean, variance, mse, counts, meta: isinstance(meta, dict)
        and {'theory_mean', 'theory_variance'} <= meta.keys()
    ),
    # ensure_01
    (
        lambda n, mean, variance, mse, counts, meta, result: (
            result['count2'],
            result['count3'],
            result['count_rare'],
        )
        == tuple(counts)
    ),
    # ensure_02
    (
        lambda n, mean, variance, mse, counts, meta, result: 0
        <= result['count_rare']
        <= result['count3']
        <= result['count2']
        <= n
    ),
    # ensure_03
    (
        lambda n, mean, variance, mse, counts, meta, result: result['rate2']
        == result['count2'] / n
    ),
    # ensure_04
    (
        lambda n, mean, variance, mse, counts, meta, result: result['rate3']
        == result['count3'] / n
    ),
    # ensure_05
    (
        lambda n, mean, variance, mse, counts, meta, result: result[
            'rate_rare'
        ]
        == result['count_rare'] / n
    ),
    # post_01
    (lambda result: math.isfinite(result['mean'])),
    # post_02
    (
        lambda result: math.isfinite(result['variance'])
        and result['variance'] >= 0
    ),
    # post_03
    (
        lambda result: math.isfinite(result['mse']) and result['mse'] >= 0
    ),
    # post_04
    (
        lambda result: result['observed_sd'] == math.sqrt(result['variance'])
    ),
    # post_05
    (lambda result: result['mean_se'] >= 0),
    # post_06
    (lambda result: result['mean_error_se'] >= 0),
    # post_07
    (
        lambda result: 0
        <= result['rare_low']
        <= result['rate_rare']
        <= result['rare_high']
        <= 1
    ),
    # post_08
    (lambda result: result['theory_rate_rare'] == 1e-06),
)


_DEAL_POLICY_03: Final[DealPolicyMomentEstimates] = (
    DealPolicyMomentEstimates(*_DEAL_ARGS_03)
)


@deal.pre(_DEAL_POLICY_03.pre_01)
@deal.pre(_DEAL_POLICY_03.pre_02)
@deal.pre(_DEAL_POLICY_03.pre_03)
@deal.ensure(_DEAL_POLICY_03.ensure_01)
@deal.ensure(_DEAL_POLICY_03.ensure_02)
@deal.ensure(_DEAL_POLICY_03.ensure_03)
@deal.ensure(_DEAL_POLICY_03.ensure_04)
@deal.ensure(_DEAL_POLICY_03.ensure_05)
@deal.post(_DEAL_POLICY_03.post_01)
@deal.post(_DEAL_POLICY_03.post_02)
@deal.post(_DEAL_POLICY_03.post_03)
@deal.post(_DEAL_POLICY_03.post_04)
@deal.post(_DEAL_POLICY_03.post_05)
@deal.post(_DEAL_POLICY_03.post_06)
@deal.post(_DEAL_POLICY_03.post_07)
@deal.post(_DEAL_POLICY_03.post_08)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def moment_estimates(
    n: int,
    mean: object,
    variance: object,
    mse: object,
    counts: Sequence[object],
    meta: Mapping[str, object],
) -> MomentEstimates:
    """Calculate common moment estimates from checked real observations.

    Normalize real inputs once to the binary64 scale used by the estimators.
    Reject Boolean, nonreal, nonfinite and out-of-range values. Normalize
    tail counts separately to Python integers, so nesting and bounds never
    depend on floating-point conversion. Preserve the existing SciPy
    confidence intervals and deterministic-law tolerance.
    """
    raw = (
        mean,
        variance,
        mse,
        meta.get('theory_mean'),
        meta.get('theory_variance'),
    )
    values: list[float] = []
    for index, value in enumerate(raw):
        # Check the type before converting exactly once, and retain the
        # original real-domain bounds before rounding to binary64.
        # A tiny negative Fraction or longdouble must not become a valid
        # zero variance merely by underflow. Compare the Real itself to
        # exact integer endpoints; reject all invalid types and values
        # through the same diagnostic while preserving short circuiting.
        if (
            isinstance(value, bool)
            or not isinstance(value, numbers.Real)
            or not math.isfinite(numeric := float(value))
            or value < -(10**12)
            or not value <= 10**12
        ):
            raise ValueError(
                'Moment inputs must be finite bounded real values',
            )
        if index in (1, 2, 4) and value < 0:
            raise ValueError(
                'Variances and mean squared errors must be nonnegative',
            )
        values.append(numeric)
    observed_mean, observed_variance, observed_mse = (
        values[0], values[1], values[2],
    )
    mu, v = values[3], values[4]
    if observed_variance < 0 or observed_mse < 0 or v < 0:
        raise ValueError(
            'Variances and mean squared errors must be nonnegative',
        )
    tails: list[int] = []
    for count in counts:
        # Normalize only actual integral values; the conversion runs once
        # after the type check, with both failures sharing one diagnostic.
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or not 0 <= (exact := int(count)) <= n
        ):
            raise ValueError(
                'Tail counts must be nonnegative integers bounded by the '
                'sample size',
            )
        tails.append(exact)
    if len(tails) != 3:
        raise ValueError('Exactly three nested tail counts are required')
    c2, c3, cr = tails[0], tails[1], tails[2]
    if not c2 >= c3 >= cr:
        raise ValueError('Nested threshold counts are inconsistent')
    se = math.sqrt(v / n)
    if se == 0 and (
        abs(observed_mean - mu) > 1e-8 or observed_variance > 1e-8
    ):
        raise ValueError(
            'A deterministic law produced nonconstant moment summaries',
        )
    rare = binomtest(cr, n).proportion_ci(
        confidence_level=0.95, method='exact',
    )
    interval2 = binomtest(c2, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    interval3 = binomtest(c3, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    return {
        'mean': observed_mean,
        'variance': observed_variance,
        'mse': observed_mse,
        'mean_se': se,
        'mean_error_se': abs(observed_mean - mu) / se if se else 0.0,
        'observed_sd': math.sqrt(observed_variance),
        'count2': c2,
        'count3': c3,
        'count_rare': cr,
        'rate2': c2 / n,
        'rate3': c3 / n,
        'rate_rare': cr / n,
        'rare_low': float(rare.low),
        'rare_high': float(rare.high),
        'rate2_low': float(interval2.low),
        'rate2_high': float(interval2.high),
        'rate3_low': float(interval3.low),
        'rate3_high': float(interval3.high),
        'theory_rate2': float(norm.sf(2)),
        'theory_rate3': float(norm.sf(3)),
        'theory_rate_rare': 1e-6,
    }


# Typed predicates for moment_result; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundMomentResultPre:
    """Immutable named validators for R75Bound moment result pre."""

    post_04: Callable[[object], bool | str]
    post_08: Callable[[dict[str, object]], bool | str]
    post_09: Callable[[dict[str, object]], bool | str]
    post_12: Callable[[dict[str, object]], bool | str]
    post_13: Callable[[dict[str, object]], bool | str]
    post_14: Callable[[dict[str, object]], bool | str]
    post_15: Callable[[dict[str, object]], bool | str]


_DEAL_POLICY_04: Final[DealPolicyR75boundMomentResultPre] = (
    DealPolicyR75boundMomentResultPre(
        post_04=(
            lambda result: isinstance(result, dict)
            and isinstance(
                cast(Mapping[object, object], result)['_meta'], dict,
            )
        ),
        post_08=(
            lambda result: all(
                (
                    isinstance(value, float) and value >= 0
                    for value in (
                        result['variance'],
                        result['mse'],
                        result['mean_error_se'],
                    )
                ),
            )
        ),
        post_09=(
            lambda result: isinstance(result['rare_low'], float)
            and isinstance(result['rate_rare'], float)
            and isinstance(result['rare_high'], float)
            and (
                0
                <= result['rare_low']
                <= result['rate_rare']
                <= result['rare_high']
                <= 1
            )
        ),
        post_12=(
            lambda result: isinstance(result['rate2'], float)
            and 0 <= result['rate2'] <= 1
        ),
        post_13=(
            lambda result: isinstance(result['rate3'], float)
            and 0 <= result['rate3'] <= 1
        ),
        post_14=(
            lambda result: exact_python_int(result['count2'])
            and exact_python_int(result['count3'])
            and (exact_python_int(result['count_rare']))
            and (result['count2'] >= result['count3'] >= result['count_rare'])
        ),
        post_15=(
            lambda result: exact_python_int(result['n_samples'])
            and result['n_samples'] >= 2
        ),
    )
)


# Typed predicates for moment_result; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundMomentResultPre(TypedDict):
    """Exact bound pre argument record for moment_result."""

    meta: Mapping[str, object]
    mean: object
    variance: object
    mse: object
    counts: Sequence[object]


class _R75BoundMomentResultEnsure(TypedDict):
    """Exact bound ensure argument record for moment_result."""

    meta: Mapping[str, object]
    mean: object
    variance: object
    mse: object
    counts: Sequence[object]
    result: dict[str, object]


type _MomentResultValidator1 = Callable[[_R75BoundMomentResultPre], bool | str]
type _MomentResultValidator2 = Callable[
    [_R75BoundMomentResultEnsure],
    bool | str,
]


class DealPolicyMomentResult(NamedTuple):
    """Guard moment metadata, numeric observations and tail-count identity."""

    metadata_mapping: _MomentResultValidator1
    moment_project: _MomentResultValidator1
    triple_counts: _MomentResultValidator1
    metadata_preserved: _MomentResultValidator2
    numeric_observations: _MomentResultValidator2
    counts_preserved: _MomentResultValidator2


_DEAL_ARGS_06: Final[
    tuple[
        _MomentResultValidator1, _MomentResultValidator1,
        _MomentResultValidator1, _MomentResultValidator2,
        _MomentResultValidator2, _MomentResultValidator2,
    ]
] = (
    # metadata_mapping
    lambda _: isinstance(_['meta'], dict),
    # moment_project
    (
        lambda _: _['meta'].keys() >= MOMENT_META
        and _['meta']['project'] in (HOEFLIN, SEQUENTIAL)
    ),
    # triple_counts
    (
        lambda _: isinstance(_['counts'], (list, tuple))
        and len(_['counts']) == 3
    ),
    # metadata_preserved
    (
        lambda _: all(
            (_['result'][key] == value for key, value in _['meta'].items()),
        )
    ),
    # numeric_observations
    (
        lambda _: all(
            (
                isinstance(value, numbers.Real)
                and _['result'][key] == float(value)
                for key, value in (
                    ('mean', _['mean']),
                    ('variance', _['variance']),
                    ('mse', _['mse']),
                )
            ),
        )
    ),
    # counts_preserved
    (
        lambda _: (
            _['result']['count2'],
            _['result']['count3'],
            _['result']['count_rare'],
        )
        == tuple(_['counts'])
    ),
)


_DEAL_POLICY_06: Final[DealPolicyMomentResult] = (
    DealPolicyMomentResult(*_DEAL_ARGS_06)
)


@deal.pre(_DEAL_POLICY_06.metadata_mapping)
@deal.pre(_DEAL_POLICY_06.moment_project)
@deal.pre(_DEAL_POLICY_06.triple_counts)
@deal.post(_DEAL_POLICY_04.post_04)
@deal.ensure(_DEAL_POLICY_06.metadata_preserved)
@deal.ensure(_DEAL_POLICY_06.numeric_observations)
@deal.ensure(_DEAL_POLICY_06.counts_preserved)
@deal.post(_DEAL_POLICY_04.post_08)
@deal.post(_DEAL_POLICY_04.post_09)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
@deal.post(_DEAL_POLICY_04.post_12)
@deal.post(_DEAL_POLICY_04.post_13)
@deal.post(_DEAL_POLICY_04.post_14)
@deal.post(_DEAL_POLICY_04.post_15)
def moment_result(
    meta: Mapping[str, object],
    mean: object,
    variance: object,
    mse: object = 0.0,
    counts: Sequence[object] = (0, 0, 0),
) -> dict[str, object]:
    """Interpret unbiased variance, fixed-model mean error and tail counts.

    Hoeflin reductions concern standardized composites Z; observed_sd converts
    their empirical SD back to the raw arithmetic-mean scale. Sequential
    reductions already concern actual standardized means and are also reported
    on the affine IQ scale. A deterministic theoretical law is checked without
    division by a zero standard error.
    """
    # Preserve the public case-domain checks even when Deal is disabled.
    if not meta.keys() >= MOMENT_META or meta.get('project') not in (
        HOEFLIN,
        SEQUENTIAL,
    ):
        raise ValueError(
            'Moment metadata must identify a complete moment case',
        )
    n = sample_identifiers(meta)[0]
    estimates = moment_estimates(n, mean, variance, mse, counts, meta)
    row: dict[str, object] = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value) if isinstance(value, numbers.Real) else value
        )
        for key, value in meta.items()
    }
    json.dumps(row, allow_nan=False)
    # Merge the derived values in their historical order, then apply
    # the project-specific unit transformation without changing metadata.
    row.update(_meta=dict(row), **estimates)
    if meta['project'] == HOEFLIN:
        # Reject nonreal scale parameters before converting them. The
        # normalized metadata remains untouched in the public record.
        battery, scale, target = (
            meta.get('n'),
            meta.get('theory_sd'),
            meta.get('theory_mse'),
        )
        if (
            isinstance(battery, bool)
            or not isinstance(battery, numbers.Integral)
            or int(battery) < 1
        ):
            raise ValueError(
                'Hoeflin metadata must include the raw-mean scale and MSE '
                'target',
            )
        if (
            isinstance(scale, bool)
            or not isinstance(scale, numbers.Real)
            or isinstance(target, bool)
            or not isinstance(target, numbers.Real)
        ):
            raise ValueError(
                'Hoeflin metadata must include the raw-mean scale and MSE '
                'target',
            )
        if not 0 < float(scale) <= 1 or not 0 <= float(target) <= 1:
            raise ValueError(
                'Hoeflin metadata must include the raw-mean scale and MSE '
                'target',
            )
        row['observed_sd'] = estimates['observed_sd'] * float(scale)
    else:
        r, k, mode = (meta.get('r'), meta.get('k'), meta.get('mode'))
        if (
            isinstance(r, bool)
            or not isinstance(r, numbers.Integral)
            or isinstance(k, bool)
            or not isinstance(k, numbers.Integral)
        ):
            raise ValueError(
                'Sequential metadata must identify its starting block and '
                'count',
            )
        if (
            int(r) < 1
            or int(k) < 0
            or not isinstance(mode, str)
            or not mode
        ):
            raise ValueError(
                'Sequential metadata must identify its starting block and '
                'count',
            )
        # The common kernel already validates these model parameters.
        # Narrow their normalized values independently for the IQ transform.
        mu, v = row['theory_mean'], row['theory_variance']
        if not isinstance(mu, (int, float)) or not isinstance(v, (int, float)):
            raise ValueError(
                'Sequential theory parameters must be real numbers',
            )
        row.update(
            _sequential_iq_fields(
                n,
                estimates['mean'],
                float(mu),
                estimates['variance'],
                float(v),
                estimates['mean_se'],
            ),
        )
    return row


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator10 = Callable[[int, int], bool | str]
type _PolicyValidator11 = (
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
)
type _PolicyValidator12 = (
    Callable[
        [int, int, tuple[float | None, float | None, float | None]],
        bool | str,
    ]
)


# The same selected-denominator calculation applies in both directions.
# A zero denominator has no conditional probability or confidence interval.
# Typed predicates for _conditional_wilson: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyConditionalWilson(NamedTuple):
    """Immutable named validators for conditional wilson."""

    pre_01: _PolicyValidator10
    pre_02: _PolicyValidator10
    pre_03: _PolicyValidator10
    pre_04: _PolicyValidator10
    ensure_01: _PolicyValidator11
    ensure_02: _PolicyValidator11
    ensure_03: _PolicyValidator11
    ensure_04: _PolicyValidator12
    ensure_05: _PolicyValidator12
    ensure_06: _PolicyValidator11
    ensure_07: _PolicyValidator11
    ensure_08: _PolicyValidator11


_DEAL_ARGS_07: Final[
    tuple[
        _PolicyValidator10, _PolicyValidator10, _PolicyValidator10,
        _PolicyValidator10, _PolicyValidator11, _PolicyValidator11,
        _PolicyValidator11, _PolicyValidator12, _PolicyValidator12,
        _PolicyValidator11, _PolicyValidator11, _PolicyValidator11,
    ]
] = (
    # pre_01
    (lambda both, selected: exact_python_int(both)),
    # pre_02
    (lambda both, selected: exact_python_int(selected)),
    # pre_03
    (lambda both, selected: both >= 0),
    # pre_04
    (lambda both, selected: both <= selected),
    # ensure_01
    (
        lambda both, selected, result: selected != 0
        or result == (None, None, None)
    ),
    # ensure_02
    (
        lambda both, selected, result: selected == 0
        or result[0] == both / selected
    ),
    # ensure_03
    (
        lambda both, selected, result: selected == 0
        or all(isinstance(value, float) for value in result)
    ),
    # ensure_04
    (
        lambda both, selected, result: selected == 0
        or (
            result[1] is not None
            and result[0] is not None
            and (0 <= result[1] <= result[0])
        )
    ),
    # ensure_05
    (
        lambda both, selected, result: selected == 0
        or (
            result[0] is not None
            and result[2] is not None
            and (result[0] <= result[2] <= 1)
        )
    ),
    # ensure_06
    (
        lambda both, selected, result: selected == 0
        or both != 0
        or result[1] == 0
    ),
    # ensure_07
    (
        lambda both, selected, result: selected == 0
        or both != selected
        or result[2] == 1
    ),
    # ensure_08
    (
        lambda both, selected, result: selected == 0
        or both != 0
        or (result[2] is not None and result[2] > 0)
    ),
)


_DEAL_POLICY_07: Final[DealPolicyConditionalWilson] = (
    DealPolicyConditionalWilson(*_DEAL_ARGS_07)
)


@deal.pre(_DEAL_POLICY_07.pre_01)
@deal.pre(_DEAL_POLICY_07.pre_02)
@deal.pre(_DEAL_POLICY_07.pre_03)
@deal.pre(_DEAL_POLICY_07.pre_04)
@deal.post(_DEAL_POLICY_01.post_01)
@deal.ensure(_DEAL_POLICY_07.ensure_01)
@deal.ensure(_DEAL_POLICY_07.ensure_02)
@deal.ensure(_DEAL_POLICY_07.ensure_03)
# Bounds must independently establish defined endpoints before comparing
# them. A prior decorator cannot narrow the result inside this validator.
@deal.ensure(_DEAL_POLICY_07.ensure_04)
@deal.ensure(_DEAL_POLICY_07.ensure_05)
@deal.ensure(_DEAL_POLICY_07.ensure_06)
@deal.ensure(_DEAL_POLICY_07.ensure_07)
@deal.ensure(_DEAL_POLICY_07.ensure_08)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def _conditional_wilson(
    both: int, selected: int,
) -> tuple[float, float, float] | tuple[None, None, None]:
    """Return the conditional rate and pointwise 95 percent Wilson bounds.

    The number selected by the conditioning event is the binomial
    denominator, not the full simulation size. SciPy supplies the bounds;
    an empty conditioning event returns three undefined values.
    """
    if not selected:
        return None, None, None
    interval = binomtest(both, selected).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    return both / selected, float(interval.low), float(interval.high)


class EventEstimates(TypedDict):
    """Derived event statistics independent of arbitrary case metadata.

    Counts are exact Python integers. Conditional probabilities and phi
    are None when their denominators vanish. The public summary retains
    these fields in the historical flat record.
    """

    neither: int
    a_only: int
    b_only: int
    both: int
    marginal_a: int
    marginal_b: int
    union_count: int
    joint: float
    union: float
    theory_union: float
    joint_low: float
    joint_high: float
    union_low: float
    union_high: float
    exact_joint_low: float
    exact_joint_high: float
    conditional_b_given_a: float | None
    conditional_a_given_b: float | None
    conditional_b_given_a_low: float | None
    conditional_b_given_a_high: float | None
    conditional_a_given_b_low: float | None
    conditional_a_given_b_high: float | None
    theory_conditional_b_given_a: float
    theory_conditional_a_given_b: float
    phi: float | None
    theory_phi: float
    mean_error_se: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator13 = (
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
)
type _PolicyValidator14 = (
    Callable[
        [int, Sequence[object], Mapping[str, object], EventEstimates],
        bool | str,
    ]
)
type _PolicyValidator15 = Callable[[EventEstimates], bool | str]


# The typed numerical kernel neither reads nor rewrites provenance.
# Typed predicates for event_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyEventEstimates(NamedTuple):
    """Immutable named validators for event estimates."""

    pre_01: _PolicyValidator13
    pre_02: _PolicyValidator13
    pre_03: _PolicyValidator13
    pre_04: _PolicyValidator13
    ensure_01: _PolicyValidator14
    post_01: _PolicyValidator15
    post_02: _PolicyValidator15
    post_03: _PolicyValidator15
    post_04: _PolicyValidator15
    ensure_02: _PolicyValidator14
    ensure_03: _PolicyValidator14
    post_05: _PolicyValidator15
    post_06: _PolicyValidator15
    post_07: _PolicyValidator15
    post_08: _PolicyValidator15
    post_09: _PolicyValidator15
    post_10: _PolicyValidator15


_DEAL_ARGS_08: Final[
    tuple[
        _PolicyValidator13, _PolicyValidator13, _PolicyValidator13,
        _PolicyValidator13, _PolicyValidator14, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15, _PolicyValidator15,
        _PolicyValidator14, _PolicyValidator14, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15,
    ]
] = (
    # pre_01
    (lambda n, counts, meta: exact_python_int(n) and n >= 2),
    # pre_02
    (
        lambda n, counts, meta: isinstance(counts, (tuple, list))
        and len(counts) == 4
    ),
    # pre_03
    (lambda n, counts, meta: isinstance(meta, dict)),
    # pre_04
    (
        lambda n, counts, meta: {'p_a', 'p_b', 'theory_joint'} <= meta.keys()
    ),
    # ensure_01
    (
        lambda n, counts, meta, result: result['neither']
        + result['a_only']
        + result['b_only']
        + result['both']
        == n
    ),
    # post_01
    (
        lambda result: min(
            result['neither'],
            result['a_only'],
            result['b_only'],
            result['both'],
        )
        >= 0
    ),
    # post_02
    (
        lambda result: result['marginal_a']
        == result['a_only'] + result['both']
    ),
    # post_03
    (
        lambda result: result['marginal_b']
        == result['b_only'] + result['both']
    ),
    # post_04
    (
        lambda result: result['union_count']
        == result['a_only'] + result['b_only'] + result['both']
    ),
    # ensure_02
    (
        lambda n, counts, meta, result: result['joint'] == result['both'] / n
    ),
    # ensure_03
    (
        lambda n, counts, meta, result: result['union']
        == result['union_count'] / n
    ),
    # post_05
    (
        lambda result: 0
        <= result['joint_low']
        <= result['joint']
        <= result['joint_high']
        <= 1
    ),
    # post_06
    (
        lambda result: 0
        <= result['union_low']
        <= result['union']
        <= result['union_high']
        <= 1
    ),
    # post_07
    (
        lambda result: 0
        <= result['exact_joint_low']
        <= result['joint']
        <= result['exact_joint_high']
        <= 1
    ),
    # post_08
    (
        lambda result: result['marginal_a'] != 0
        or result['conditional_b_given_a'] is None
    ),
    # post_09
    (
        lambda result: result['marginal_b'] != 0
        or result['conditional_a_given_b'] is None
    ),
    # post_10
    (lambda result: result['mean_error_se'] >= 0),
)


_DEAL_POLICY_08: Final[DealPolicyEventEstimates] = (
    DealPolicyEventEstimates(*_DEAL_ARGS_08)
)


@deal.pre(_DEAL_POLICY_08.pre_01)
@deal.pre(_DEAL_POLICY_08.pre_02)
@deal.pre(_DEAL_POLICY_08.pre_03)
@deal.pre(_DEAL_POLICY_08.pre_04)
@deal.ensure(_DEAL_POLICY_08.ensure_01)
@deal.post(_DEAL_POLICY_08.post_01)
@deal.post(_DEAL_POLICY_08.post_02)
@deal.post(_DEAL_POLICY_08.post_03)
@deal.post(_DEAL_POLICY_08.post_04)
@deal.ensure(_DEAL_POLICY_08.ensure_02)
@deal.ensure(_DEAL_POLICY_08.ensure_03)
@deal.post(_DEAL_POLICY_08.post_05)
@deal.post(_DEAL_POLICY_08.post_06)
@deal.post(_DEAL_POLICY_08.post_07)
@deal.post(_DEAL_POLICY_08.post_08)
@deal.post(_DEAL_POLICY_08.post_09)
@deal.post(_DEAL_POLICY_08.post_10)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def event_estimates(
    n: int,
    counts: Sequence[object],
    meta: Mapping[str, object],
) -> EventEstimates:
    """Compute statistics from validated count cells and probabilities.

    Compute event statistics from validated integer cells and real
    probabilities.

    Validate the partition before any interval or rate calculation. Reuse
    SciPy for Wilson and exact binomial bounds and the common conditional
    helper for both directions. Preserve the original floating operation
    order and exact integer conservation checks.
    """
    # Mixed signed and unsigned NumPy scalars can promote a sum to float.
    # Validate each cell before converting, and sum only exact Python integers.
    cells: list[int] = []
    for count in counts:
        if isinstance(count, bool) or not isinstance(count, numbers.Integral):
            raise ValueError(
                'Four event cells must be a nonnegative integer partition '
                'of the sample',
            )
        exact_count = int(count)
        if not 0 <= exact_count <= n:
            raise ValueError(
                'Four event cells must be a nonnegative integer partition '
                'of the sample',
            )
        cells.append(exact_count)
    if len(cells) != 4 or sum(cells) != n:
        raise ValueError(
            'Four event cells must be a nonnegative integer partition of '
            'the sample',
        )
    # Model probabilities must be real values, not coercible text.
    probabilities: list[float] = []
    for key in ('p_a', 'p_b', 'theory_joint'):
        value = meta.get(key)
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise ValueError(
                'Theoretical event probabilities must be real numbers',
            )
        probabilities.append(float(value))
    pa, pb, j = probabilities[0], probabilities[1], probabilities[2]
    if (
        not all(math.isfinite(value) for value in (pa, pb, j))
        or not 0 < pa < 1
        or not 0 < pb < 1
        or not max(0, pa + pb - 1) <= j <= min(pa, pb)
    ):
        raise ValueError(
            'Theoretical event probabilities violate their domain',
        )
    neither, aonly, bonly, both = cells[0], cells[1], cells[2], cells[3]
    na, nb, nu = aonly + both, bonly + both, aonly + bonly + both
    joint, union, theory_union = both / n, nu / n, pa + pb - j
    jci = binomtest(both, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    uci = binomtest(nu, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    exact = binomtest(both, n).proportion_ci(
        confidence_level=0.95, method='exact',
    )
    b_given_a, a_low, a_high = _conditional_wilson(both, na)
    a_given_b, b_low, b_high = _conditional_wilson(both, nb)
    empirical_denominator = math.sqrt(
        (na / n) * (1 - na / n) * (nb / n) * (1 - nb / n),
    )
    errors: list[float] = []
    for observed, expected in ((joint, j), (union, theory_union)):
        se = math.sqrt(expected * (1 - expected) / n)
        if not se and abs(observed - expected) > 1e-12:
            raise ValueError(
                'A deterministic event probability has inconsistent counts',
            )
        errors.append(abs(observed - expected) / se if se else 0.0)
    return {
        'neither': neither,
        'a_only': aonly,
        'b_only': bonly,
        'both': both,
        'marginal_a': na,
        'marginal_b': nb,
        'union_count': nu,
        'joint': joint,
        'union': union,
        'theory_union': theory_union,
        'joint_low': float(jci.low),
        'joint_high': float(jci.high),
        'union_low': float(uci.low),
        'union_high': float(uci.high),
        'exact_joint_low': float(exact.low),
        'exact_joint_high': float(exact.high),
        'conditional_b_given_a': b_given_a,
        'conditional_a_given_b': a_given_b,
        'conditional_b_given_a_low': a_low,
        'conditional_b_given_a_high': a_high,
        'conditional_a_given_b_low': b_low,
        'conditional_a_given_b_high': b_high,
        'theory_conditional_b_given_a': j / pa,
        'theory_conditional_a_given_b': j / pb,
        'phi': (
            (joint - na * nb / (n * n)) / empirical_denominator
            if empirical_denominator
            else None
        ),
        'theory_phi': (j - pa * pb) / math.sqrt(pa * (1 - pa) * pb * (1 - pb)),
        'mean_error_se': max(errors),
    }


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator16 = (
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex]], bool | str,
    ]
)
type _PolicyValidator17 = (
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
)
type _PolicyValidator18 = Callable[[dict[str, object]], bool | str]


# Typed predicates for event_result: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyEventResult(NamedTuple):
    """Immutable named validators for event result."""

    pre_01: _PolicyValidator16
    pre_02: _PolicyValidator16
    pre_03: _PolicyValidator16
    ensure_01: _PolicyValidator17
    ensure_02: _PolicyValidator17
    ensure_03: _PolicyValidator17
    post_02: _PolicyValidator18
    post_03: _PolicyValidator18
    ensure_04: _PolicyValidator17
    ensure_05: _PolicyValidator17
    post_04: _PolicyValidator18
    post_05: _PolicyValidator18


_DEAL_ARGS_09: Final[
    tuple[
        _PolicyValidator16, _PolicyValidator16, _PolicyValidator16,
        _PolicyValidator17, _PolicyValidator17, _PolicyValidator17,
        _PolicyValidator18, _PolicyValidator18, _PolicyValidator17,
        _PolicyValidator17, _PolicyValidator18, _PolicyValidator18,
    ]
] = (
    # pre_01
    (
        lambda meta, counts: isinstance(meta, dict)
        and meta.keys() >= EVENT_META
    ),
    # pre_02
    (lambda meta, counts: meta['project'] == TOWERS),
    # pre_03
    (
        lambda meta, counts: isinstance(counts, (tuple, list))
        and len(counts) == 4
    ),
    # ensure_01
    (
        lambda meta, counts, result: sum(int(count) for count in counts)
        == result['n_samples']
    ),
    # ensure_02
    (
        lambda meta, counts, result: (
            result['neither'],
            result['a_only'],
            result['b_only'],
            result['both'],
        )
        == tuple(counts)
    ),
    # ensure_03
    (
        lambda meta, counts, result: result['joint']
        == int(counts[3]) / sample_identifiers(meta)[0]
    ),
    # post_02
    (
        lambda result: isinstance(result['joint_low'], float)
        and isinstance(result['joint'], float)
        and isinstance(result['joint_high'], float)
        and (
            0
            <= result['joint_low']
            <= result['joint']
            <= result['joint_high']
            <= 1
        )
    ),
    # post_03
    (
        lambda result: isinstance(result['union_low'], float)
        and isinstance(result['union'], float)
        and isinstance(result['union_high'], float)
        and (
            0
            <= result['union_low']
            <= result['union']
            <= result['union_high']
            <= 1
        )
    ),
    # ensure_04
    (
        lambda meta, counts, result: result['conditional_b_given_a']
        == (
            int(counts[3]) / (int(counts[1]) + int(counts[3]))
            if int(counts[1]) + int(counts[3])
            else None
        )
    ),
    # ensure_05
    (
        lambda meta, counts, result: result['conditional_a_given_b']
        == (
            int(counts[3]) / (int(counts[2]) + int(counts[3]))
            if int(counts[2]) + int(counts[3])
            else None
        )
    ),
    # post_04
    (
        lambda result: exact_python_int(result['a_only'])
        and exact_python_int(result['both'])
        and (result['marginal_a'] == result['a_only'] + result['both'])
    ),
    # post_05
    (
        lambda result: exact_python_int(result['b_only'])
        and exact_python_int(result['both'])
        and (result['marginal_b'] == result['b_only'] + result['both'])
    ),
)


_DEAL_POLICY_09: Final[DealPolicyEventResult] = (
    DealPolicyEventResult(*_DEAL_ARGS_09)
)


@deal.pre(_DEAL_POLICY_09.pre_01)
@deal.pre(_DEAL_POLICY_09.pre_02)
@deal.pre(_DEAL_POLICY_09.pre_03)
@deal.post(_DEAL_POLICY_04.post_04)
@deal.ensure(_DEAL_POLICY_09.ensure_01)
@deal.ensure(_DEAL_POLICY_09.ensure_02)
@deal.ensure(_DEAL_POLICY_09.ensure_03)
@deal.post(_DEAL_POLICY_09.post_02)
@deal.post(_DEAL_POLICY_09.post_03)
@deal.ensure(_DEAL_POLICY_09.ensure_04)
@deal.ensure(_DEAL_POLICY_09.ensure_05)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
@deal.post(_DEAL_POLICY_09.post_04)
@deal.post(_DEAL_POLICY_09.post_05)
def event_result(
    meta: Mapping[str, object],
    counts: Sequence[SupportsIndex],
) -> dict[str, object]:
    """Summarize a four-cell partition using the actual selected denominators.

    An undefined conditional probability is None, never an invented zero. The
    pointwise Wilson intervals use SciPy, and rare-joint exact intervals use
    binomial inversion. Neither interpretation proves pseudorandom normality.
    """
    # Reject a wrong analysis identity even when Deal is disabled.
    if meta.get('project') != TOWERS or not meta.keys() >= EVENT_META:
        raise ValueError(
            'Event metadata must identify the complete Towers case',
        )
    n = sample_identifiers(meta)[0]
    estimates = event_estimates(n, counts, meta)
    row: dict[str, object] = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value) if isinstance(value, numbers.Real) else value
        )
        for key, value in meta.items()
    }
    json.dumps(row, allow_nan=False)
    # Metadata can include additional JSON-compatible fields; advertise the
    # heterogeneous mapping rather than claiming a closed TypedDict schema.
    # Retain the metadata keys, insertion order and flat JSON schema.
    row.update(_meta=dict(row), **estimates)
    return row


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator19 = (
    Callable[
        [Mapping[str, object], list[MomentSummary]], bool | str,
    ]
)
type _PolicyValidator20 = (
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
)


# This boundary receives sufficient statistics already validated by pool_rows.
# Reuse MomentSummary for the two-pass merge rather than duplicate its schema.
# Typed predicates for _pool_moment_group: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPoolMomentGroup(NamedTuple):
    """Immutable named validators for pool moment group."""

    check_pool_moment_group_pre_01: _PolicyValidator19
    check_pool_moment_group_pre_02: _PolicyValidator19
    check_pool_moment_group_pre_03: Callable[
        [Mapping[str, object], object], bool | str,
    ]
    check_pool_moment_group_pre_04: _PolicyValidator19
    check_pool_moment_group_pre_05: _PolicyValidator19
    check_pool_moment_group_post_01: _PolicyValidator2
    check_pool_moment_group_post_02: _PolicyValidator18
    check_pool_moment_group_ensure_01: _PolicyValidator20
    check_pool_moment_group_ensure_02: _PolicyValidator20
    check_pool_moment_group_ensure_03: _PolicyValidator20
    check_pool_moment_group_ensure_04: _PolicyValidator20
    r72_check_pool_moment_group_ensure_09: _PolicyValidator20
    r72_check_pool_moment_group_ensure_10: _PolicyValidator20
    r72_check_pool_moment_group_ensure_11: _PolicyValidator20


_DEAL_ARGS_10: Final[
    tuple[
        _PolicyValidator19, _PolicyValidator19,
        Callable[[Mapping[str, object], object], bool | str],
        _PolicyValidator19, _PolicyValidator19, _PolicyValidator2,
        _PolicyValidator18, _PolicyValidator20, _PolicyValidator20,
        _PolicyValidator20, _PolicyValidator20, _PolicyValidator20,
        _PolicyValidator20, _PolicyValidator20,
    ]
] = (
    # check_pool_moment_group_pre_01
    (
        lambda meta, group: isinstance(meta, dict)
        and meta.keys() >= MOMENT_META
    ),
    # check_pool_moment_group_pre_02
    (
        lambda meta, group: meta['project'] in (HOEFLIN, SEQUENTIAL)
    ),
    # check_pool_moment_group_pre_03
    (
        lambda meta, group: isinstance(group, list)
        and bool(cast(Sequence[object], group))
    ),
    # check_pool_moment_group_pre_04
    (
        lambda meta, group: exact_python_int(meta['n_samples'])
        and meta['n_samples'] >= 2
    ),
    # check_pool_moment_group_pre_05
    (
        lambda meta, group: meta['n_samples']
        == sum(part['n'] for part in group)
    ),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    # check_pool_moment_group_post_01
    (lambda result: isinstance(result, dict)),
    # check_pool_moment_group_post_02
    (
        lambda result: all(
            (
                isinstance(value, float) and value >= 0
                for value in (result['variance'], result['mse'])
            ),
        )
    ),
    # check_pool_moment_group_ensure_01
    (
        lambda meta, group, result: result['n_samples'] == meta['n_samples']
    ),
    # check_pool_moment_group_ensure_02
    (
        lambda meta, group, result: result['count2']
        == sum(part['counts'][0] for part in group)
    ),
    # check_pool_moment_group_ensure_03
    (
        lambda meta, group, result: result['count3']
        == sum(part['counts'][1] for part in group)
    ),
    # check_pool_moment_group_ensure_04
    (
        lambda meta, group, result: result['count_rare']
        == sum(part['counts'][2] for part in group)
    ),
    # Typed predicates for _pool_moment_group; input and result types mirror
    # its signature.
    # Preserve the complete original lambda and its runtime argument names.
    # r72_check_pool_moment_group_ensure_09
    (
        lambda meta, group, result: result['mean']
        == math.fsum(part['n'] * part['mean'] for part in group)
        / sum(part['n'] for part in group)
    ),
    # r72_check_pool_moment_group_ensure_10
    (
        lambda meta, group, result: isinstance(result['mean'], float)
        and result['variance']
        == (
            math.fsum(part['m2'] for part in group)
            + math.fsum(
                (
                    part['n'] * (part['mean'] - result['mean']) ** 2
                    for part in group
                ),
            )
        )
        / (sum(part['n'] for part in group) - 1)
    ),
    # r72_check_pool_moment_group_ensure_11
    (
        lambda meta, group, result: result['mse']
        == math.fsum(part['mse_sum'] for part in group)
        / sum(part['n'] for part in group)
    ),
)


_DEAL_POLICY_10: Final[DealPolicyPoolMomentGroup] = (
    DealPolicyPoolMomentGroup(*_DEAL_ARGS_10)
)


@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_01)
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_02)
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_03)
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_04)
@deal.pre(_DEAL_POLICY_10.check_pool_moment_group_pre_05)
@deal.post(_DEAL_POLICY_10.check_pool_moment_group_post_01)
@deal.post(_DEAL_POLICY_10.check_pool_moment_group_post_02)
@deal.ensure(_DEAL_POLICY_10.check_pool_moment_group_ensure_01)
@deal.ensure(_DEAL_POLICY_10.r72_check_pool_moment_group_ensure_09)
@deal.ensure(_DEAL_POLICY_10.r72_check_pool_moment_group_ensure_10)
@deal.ensure(_DEAL_POLICY_10.r72_check_pool_moment_group_ensure_11)
@deal.ensure(_DEAL_POLICY_10.check_pool_moment_group_ensure_02)
@deal.ensure(_DEAL_POLICY_10.check_pool_moment_group_ensure_03)
@deal.ensure(_DEAL_POLICY_10.check_pool_moment_group_ensure_04)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
def _pool_moment_group(
    meta: Mapping[str, object],
    group: list[MomentSummary],
) -> dict[str, object]:
    """Pool validated replicate sufficient statistics using the two-pass merge.

    The centered sums and weighted errors were reconstructed from the
    unbiased replicate variances and MSEs by pool_rows. The original
    within-plus-between summation order and public result schema remain.
    """
    total = meta.get('n_samples')
    if not exact_python_int(total) or total < 2 or not group:
        raise ValueError(
            'Merged moments must conserve at least two observations',
        )
    merged = merge_moments(group, method='two_pass')
    if merged['n'] != total:
        raise ValueError(
            'Merged moments must conserve at least two observations',
        )
    try:
        variance = merged['m2'] / (total - 1)
        mse = merged['mse_sum'] / total
    except ZeroDivisionError as error:
        raise ValueError('Invalid pooled moment denominator') from error
    return moment_result(meta, merged['mean'], variance, mse, merged['counts'])


# Individual event partitions and moment summaries are checked before
# pooling, so corruption cannot be hidden by compensation across replicates.
_PoolingRow = Mapping[str, object]
_PoolingRowPre = Callable[[_PoolingRow, int], bool | str]
_Partition = tuple[int, int, int, int]
_PartitionPost = Callable[[_Partition], bool | str]
_PartitionEnsure = Callable[[_PoolingRow, int, _Partition], bool | str]


class DealPolicyReplicatePartition(NamedTuple):
    """Check exact count types, conservation, and every partition cell."""

    row_type: Callable[[object, int], bool | str]
    size_type: Callable[[_PoolingRow, object], bool | str]
    size_domain: _PoolingRowPre
    tuple_type: _PolicyValidator2
    cell_count: _PartitionPost
    integer_cells: _PartitionPost
    nonnegative_cells: _PartitionPost
    total: _PartitionEnsure
    bounds: _PartitionEnsure
    neither: _PartitionEnsure
    a_only: _PartitionEnsure
    b_only: _PartitionEnsure
    both: _PartitionEnsure
    input_counts: _PartitionEnsure


_DEAL_ARGS_PARTITION: Final[
    tuple[
        Callable[[object, int], bool | str],
        Callable[[_PoolingRow, object], bool | str], _PoolingRowPre,
        _PolicyValidator2, _PartitionPost, _PartitionPost, _PartitionPost,
        _PartitionEnsure, _PartitionEnsure, _PartitionEnsure, _PartitionEnsure,
        _PartitionEnsure, _PartitionEnsure, _PartitionEnsure,
    ]
] = (
    # row_type
    lambda row, size: isinstance(row, Mapping),
    # size_type
    lambda row, size: exact_python_int(size),
    # size_domain
    lambda row, size: size >= 2,
    # tuple_type
    lambda result: isinstance(result, tuple),
    # cell_count
    lambda result: len(result) == 4,
    # integer_cells
    lambda result: (
        all(exact_python_int(cell) for cell in result)
    ),
    # nonnegative_cells
    lambda result: all(cell >= 0 for cell in result),
    # total
    lambda row, size, result: sum(result) == size,
    # bounds
    lambda row, size, result: all(cell <= size for cell in result),
    # neither
    lambda row, size, result: result[0] == row['neither'],
    # a_only
    lambda row, size, result: result[1] == row['a_only'],
    # b_only
    lambda row, size, result: result[2] == row['b_only'],
    # both
    lambda row, size, result: result[3] == row['both'],
    # input_counts
    lambda row, size, result: all(
        isinstance(row[key], numbers.Integral)
        and not isinstance(row[key], bool)
        for key in ('neither', 'a_only', 'b_only', 'both')
    ),
)


_DEAL_POLICY_PARTITION: Final[DealPolicyReplicatePartition] = (
    DealPolicyReplicatePartition(*_DEAL_ARGS_PARTITION)
)


@deal.pre(_DEAL_POLICY_PARTITION.row_type)
@deal.pre(_DEAL_POLICY_PARTITION.size_type)
@deal.pre(_DEAL_POLICY_PARTITION.size_domain)
@deal.post(_DEAL_POLICY_PARTITION.tuple_type)
@deal.post(_DEAL_POLICY_PARTITION.cell_count)
@deal.post(_DEAL_POLICY_PARTITION.integer_cells)
@deal.post(_DEAL_POLICY_PARTITION.nonnegative_cells)
@deal.ensure(_DEAL_POLICY_PARTITION.total)
@deal.ensure(_DEAL_POLICY_PARTITION.bounds)
@deal.ensure(_DEAL_POLICY_PARTITION.neither)
@deal.ensure(_DEAL_POLICY_PARTITION.a_only)
@deal.ensure(_DEAL_POLICY_PARTITION.b_only)
@deal.ensure(_DEAL_POLICY_PARTITION.both)
@deal.ensure(_DEAL_POLICY_PARTITION.input_counts)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
def _replicate_partition(row: _PoolingRow, size: int) -> _Partition:
    """Recover one disjoint four-cell count partition without coercion.

    Verify each input before converting to a Python integer. The sum and
    original cell order must match that replicate's exact sample count.
    No aggregation can hide an individually invalid partition.
    """
    cells: list[int] = []
    for name in ('neither', 'a_only', 'b_only', 'both'):
        count = row[name]
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or not 0 <= int(count) <= size
        ):
            raise ValueError(
                'An individual replicate has an invalid event '
                'partition',
            )
        cells.append(int(count))
    if sum(cells) != size:
        raise ValueError(
            'An individual replicate has an invalid event '
            'partition',
        )
    return cells[0], cells[1], cells[2], cells[3]


_MomentPartPost = Callable[[MomentSummary], bool | str]
_MomentPartEnsure = Callable[[_PoolingRow, int, MomentSummary], bool | str]


class DealPolicyReplicateMoments(NamedTuple):
    """Protect one replicate's exact centered sufficient statistics."""

    fields: _MomentPartPost
    sample_count: _MomentPartEnsure
    mean: _MomentPartEnsure
    mean_finite: _MomentPartPost
    centered_moment: _MomentPartEnsure
    prediction_error: _MomentPartEnsure
    count_types: _MomentPartPost
    tail_order: _MomentPartPost
    tail_bounds: _MomentPartEnsure
    count_two: _MomentPartEnsure
    count_three: _MomentPartEnsure
    rare_count: _MomentPartEnsure


_DEAL_ARGS_REPLICATE_MOMENTS: Final[
    tuple[
        _MomentPartPost, _MomentPartEnsure, _MomentPartEnsure, _MomentPartPost,
        _MomentPartEnsure, _MomentPartEnsure, _MomentPartPost, _MomentPartPost,
        _MomentPartEnsure, _MomentPartEnsure, _MomentPartEnsure,
        _MomentPartEnsure,
    ]
] = (
    # fields
    lambda result: set(result) == {
        'n', 'mean', 'm2', 'mse_sum', 'counts',
    },
    # sample_count
    lambda row, size, result: result['n'] == size,
    # mean
    lambda row, size, result: result['mean'] == row['mean'],
    # mean_finite
    lambda result: math.isfinite(result['mean']),
    # centered_moment
    lambda row, size, result: (
        isinstance(variance := row['variance'], (int, float))
        and result['m2'] == (size - 1) * variance
    ),
    # prediction_error
    lambda row, size, result: (
        isinstance(mse := row['mse'], (int, float))
        and result['mse_sum'] == size * mse
    ),
    # count_types
    lambda result: all(
        exact_python_int(cell) for cell in result['counts']
    ),
    # tail_order
    lambda result: (
        result['counts'][0] >= result['counts'][1]
        >= result['counts'][2] >= 0
    ),
    # tail_bounds
    lambda row, size, result: all(
        cell <= size for cell in result['counts']
    ),
    # count_two
    lambda row, size, result: (
        result['counts'][0] == row['count2']
    ),
    # count_three
    lambda row, size, result: (
        result['counts'][1] == row['count3']
    ),
    # rare_count
    lambda row, size, result: (
        result['counts'][2] == row['count_rare']
    ),
)


_DEAL_POLICY_REPLICATE_MOMENTS: Final[DealPolicyReplicateMoments] = (
    DealPolicyReplicateMoments(*_DEAL_ARGS_REPLICATE_MOMENTS)
)


@deal.pre(_DEAL_POLICY_PARTITION.row_type)
@deal.pre(_DEAL_POLICY_PARTITION.size_type)
@deal.pre(_DEAL_POLICY_PARTITION.size_domain)
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.fields)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.sample_count)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.mean)
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.mean_finite)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.centered_moment)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.prediction_error)
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.count_types)
@deal.post(_DEAL_POLICY_REPLICATE_MOMENTS.tail_order)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.tail_bounds)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.count_two)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.count_three)
@deal.ensure(_DEAL_POLICY_REPLICATE_MOMENTS.rare_count)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
def _replicate_moments(row: _PoolingRow, size: int) -> MomentSummary:
    """Reconstruct centered and nested statistics for a single replicate.

    Validate the original scalar domain, then convert sample variance and
    mean squared error to the sufficient statistics used by merge_moments.
    Preserve exact integer events and the previous validation order.
    """
    mean, variance, mse = (
        row[name] for name in ('mean', 'variance', 'mse')
    )
    if (
        isinstance(mean, bool)
        or not isinstance(mean, (int, float))
        or isinstance(variance, bool)
        or not isinstance(variance, (int, float))
    ):
        raise ValueError(
            'An individual replicate has invalid moment summaries',
        )
    if (
        isinstance(mse, bool)
        or not isinstance(mse, (int, float))
        or not all(
            math.isfinite(value) for value in (mean, variance, mse)
        )
        or variance < 0
        or mse < 0
    ):
        raise ValueError(
            'An individual replicate has invalid moment summaries',
        )
    tails: list[int] = []
    for name in ('count2', 'count3', 'count_rare'):
        count = row[name]
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or not 0 <= int(count) <= size
        ):
            raise ValueError(
                'An individual replicate has invalid nested '
                'event counts',
            )
        tails.append(int(count))
    c2, c3, rare = tails[0], tails[1], tails[2]
    # Compare exact Python ints, not mixed signed/unsigned
    # NumPy scalars.
    if not c2 >= c3 >= rare:
        raise ValueError(
            'An individual replicate has invalid nested event '
            'counts',
        )
    return {
        'n': size,
        'mean': mean,
        'm2': (size - 1) * variance,
        'mse_sum': size * mse,
        'counts': (c2, c3, rare),
    }


_PoolingGroup = list[_PoolingRow]
_PoolingGroupPre = Callable[[str, _PoolingGroup], bool | str]
_PoolingGroupPost = Callable[[dict[str, object]], bool | str]
_PoolingGroupEnsure = Callable[
    [str, _PoolingGroup, dict[str, object]], bool | str,
]


class DealPolicyPoolCase(NamedTuple):
    """Check a complete case's identity, totals, and stream provenance."""

    project: _PoolingGroupPre
    group_type: Callable[[str, object], bool | str]
    nonempty: _PoolingGroupPre
    project_matches: _PoolingGroupPre
    project_preserved: _PoolingGroupEnsure
    aggregate_samples: _PoolingGroupEnsure
    pooled_replicate: _PoolingGroupPost
    pooled_seed: _PoolingGroupPost
    group_size: _PoolingGroupEnsure
    stream_order: _PoolingGroupEnsure
    metadata_type: _PoolingGroupPost
    count_fields: _PoolingGroupPost


_DEAL_ARGS_POOL_CASE: Final[
    tuple[
        _PoolingGroupPre, Callable[[str, object], bool | str],
        _PoolingGroupPre, _PoolingGroupPre, _PoolingGroupEnsure,
        _PoolingGroupEnsure, _PoolingGroupPost, _PoolingGroupPost,
        _PoolingGroupEnsure, _PoolingGroupEnsure, _PoolingGroupPost,
        _PoolingGroupPost,
    ]
] = (
    # project
    lambda project, group: project in PROJECTS,
    # group_type
    lambda project, group: isinstance(group, list),
    # nonempty
    lambda project, group: bool(group),
    # project_matches
    lambda project, group: all(
        row.get('project') == project for row in group
    ),
    # project_preserved
    lambda project, group, result: (
        result.get('project') == project
    ),
    # aggregate_samples
    lambda project, group, result: (
        result.get('n_samples') == sum(
            sample_identifiers(row)[0] for row in group
        )
    ),
    # pooled_replicate
    lambda result: result.get('replicate') == 0,
    # pooled_seed
    lambda result: result.get('seed') == 0,
    # group_size
    lambda project, group, result: (
        result.get('replicates') == len(group)
    ),
    # stream_order
    lambda project, group, result: (
        result.get('seeds') == [
            seed for _, _, seed in sorted(
                (sample_identifiers(row) for row in group),
                key=lambda item: item[1],
            )
        ]
    ),
    # metadata_type
    lambda result: isinstance(result.get('_meta'), dict),
    # count_fields
    lambda result: (
        {'n_samples', 'replicate', 'seed'} <= result.keys()
    ),
)


_DEAL_POLICY_POOL_CASE: Final[DealPolicyPoolCase] = (
    DealPolicyPoolCase(*_DEAL_ARGS_POOL_CASE)
)


@deal.pre(_DEAL_POLICY_POOL_CASE.project)
@deal.pre(_DEAL_POLICY_POOL_CASE.group_type)
@deal.pre(_DEAL_POLICY_POOL_CASE.nonempty)
@deal.pre(_DEAL_POLICY_POOL_CASE.project_matches)
@deal.post(_DEAL_POLICY_10.check_pool_moment_group_post_01)
@deal.ensure(_DEAL_POLICY_POOL_CASE.project_preserved)
@deal.ensure(_DEAL_POLICY_POOL_CASE.aggregate_samples)
@deal.post(_DEAL_POLICY_POOL_CASE.pooled_replicate)
@deal.post(_DEAL_POLICY_POOL_CASE.pooled_seed)
@deal.ensure(_DEAL_POLICY_POOL_CASE.group_size)
@deal.ensure(_DEAL_POLICY_POOL_CASE.stream_order)
@deal.post(_DEAL_POLICY_POOL_CASE.metadata_type)
@deal.post(_DEAL_POLICY_POOL_CASE.count_fields)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
def _pool_case_group(project: str, group: _PoolingGroup) -> dict[str, object]:
    """Pool one already identified case and preserve its stream ordering.

    Reject duplicate stream identifiers before validating each row. Keep
    the existing metadata compatibility, parameter identity, and analytic
    estimators; do not collapse invalid individual records into totals.
    """
    identifiers = [sample_identifiers(row) for row in group]
    if len({replicate for _, replicate, _ in identifiers}) != len(group):
        raise ValueError('A case contains duplicate replicate identifiers')
    if len({seed for _, _, seed in identifiers}) != len(group):
        raise ValueError('A case contains duplicate stream seeds')
    first = group[0]
    meta: dict[str, object]
    # Preserve legacy records that predate the nested metadata field.
    if '_meta' not in first:
        required = (
            EVENT_META
            if project == TOWERS
            else MOMENT_META
            | (
                {'n', 'theory_sd', 'theory_mse'}
                if project == HOEFLIN
                else {'r', 'k', 'mode'}
            )
        )
        meta = {name: first[name] for name in required}
    else:
        raw_meta = first['_meta']
        if not isinstance(raw_meta, dict):
            raise ValueError(
                'Replicate metadata must be a dictionary with string keys',
            )
        # Validate every key before narrowing the read-only mapping.
        raw_mapping = cast(Mapping[object, object], raw_meta)
        if not all(isinstance(name, str) for name in raw_mapping):
            raise ValueError(
                'Replicate metadata must be a dictionary with string keys',
            )
        meta = dict(cast(Mapping[str, object], raw_mapping))
    identity = {
        name: value
        for name, value in meta.items()
        if name not in {'n_samples', 'replicate', 'seed'}
    }
    parts: list[MomentSummary] = []
    event_totals = [0, 0, 0, 0]
    for row, (size, _, _) in zip(group, identifiers, strict=True):
        if any(row.get(name) != value for name, value in identity.items()):
            raise ValueError(
                'Replicates disagree about their case identity or '
                'theoretical model',
            )
        if project == TOWERS:
            cells = _replicate_partition(row, size)
            # The four exact integer additions retain the old cell order.
            event_totals = [
                left + right for left, right in zip(
                    event_totals, cells, strict=True,
                )
            ]
        else:
            parts.append(_replicate_moments(row, size))
    meta.update(
        n_samples=sum(size for size, _, _ in identifiers),
        replicate=0, seed=0,
    )
    if project == TOWERS:
        pooled = event_result(meta, tuple(event_totals))
    else:
        pooled = _pool_moment_group(meta, parts)
    # Report seed order follows exact replicate indices, not input order.
    pooled.update(
        replicates=len(group),
        seeds=[seed for _, _, seed in sorted(
            identifiers, key=lambda identity: identity[1],
        )],
    )
    return pooled


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator21 = (
    Callable[
        [str, Sequence[Mapping[str, object]]], bool | str,
    ]
)
type _PolicyValidator22 = Callable[[list[dict[str, object]]], bool | str]
type _PolicyValidator23 = (
    Callable[
        [str, Sequence[Mapping[str, object]], list[dict[str, object]]],
        bool | str,
    ]
)


# Typed predicates for pool_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPoolRows(NamedTuple):
    """Immutable named validators for pool rows."""

    check_pool_rows_pre_01: _PolicyValidator21
    check_pool_rows_pre_02: _PolicyValidator21
    check_pool_rows_pre_03: _PolicyValidator21
    check_pool_rows_post_01: _PolicyValidator2
    check_pool_rows_post_02: _PolicyValidator22
    check_pool_rows_ensure_01: _PolicyValidator23
    check_pool_rows_ensure_02: _PolicyValidator23
    check_pool_rows_post_03: _PolicyValidator22
    check_pool_rows_post_04: _PolicyValidator22
    check_pool_rows_post_05: _PolicyValidator22
    check_pool_rows_post_06: _PolicyValidator22
    check_pool_rows_post_07: _PolicyValidator22
    r72_check_pool_rows_post_08: _PolicyValidator22


_DEAL_ARGS_11: Final[
    tuple[
        _PolicyValidator21, _PolicyValidator21, _PolicyValidator21,
        _PolicyValidator2, _PolicyValidator22, _PolicyValidator23,
        _PolicyValidator23, _PolicyValidator22, _PolicyValidator22,
        _PolicyValidator22, _PolicyValidator22, _PolicyValidator22,
        _PolicyValidator22,
    ]
] = (
    # check_pool_rows_pre_01
    (lambda project, rows: project in PROJECTS),
    # check_pool_rows_pre_02
    (
        lambda project, rows: isinstance(rows, list)
        and bool(rows)
        and all(isinstance(row, dict) for row in rows)
    ),
    # check_pool_rows_pre_03
    (
        lambda project, rows: all(
            (row.get('project') == project for row in rows),
        )
    ),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    # check_pool_rows_post_01
    (lambda result: isinstance(result, list)),
    # check_pool_rows_post_02
    (
        lambda result: all(
            (row['replicate'] == 0 and row['seed'] == 0 for row in result),
        )
    ),
    # check_pool_rows_ensure_01
    (
        lambda project, rows, result: sum(
            (sample_identifiers(row)[0] for row in result),
        )
        == sum(sample_identifiers(row)[0] for row in rows)
    ),
    # check_pool_rows_ensure_02
    (
        lambda project, rows, result: bool(result) and len(result) <= len(rows)
    ),
    # check_pool_rows_post_03
    (
        lambda result: all(
            (
                exact_python_int(row['n_samples']) and row['n_samples'] >= 2
                for row in result
            ),
        )
    ),
    # check_pool_rows_post_04
    (
        lambda result: all(
            (
                '_meta' in row and isinstance(row['_meta'], dict)
                for row in result
            ),
        )
    ),
    # check_pool_rows_post_05
    (
        lambda result: all(row['project'] in PROJECTS for row in result)
    ),
    # check_pool_rows_post_06
    (
        lambda result: all(
            (
                'seeds' in row and isinstance(row['seeds'], list)
                for row in result
            ),
        )
    ),
    # check_pool_rows_post_07
    (
        lambda result: all(
            (
                isinstance(row['seeds'], list)
                and len(set(cast(Sequence[object], row['seeds'])))
                == row['replicates']
                for row in result
            ),
        )
    ),
    # Typed predicates for pool_rows; input and result types mirror its
    # signature.
    # Preserve the complete original lambda and its runtime argument names.
    # r72_check_pool_rows_post_08
    (
        lambda result: all(
            (
                exact_python_int(row['replicates'])
                and row['replicates'] >= 1
                and isinstance(row['seeds'], list)
                and (
                    row['replicates']
                    == len(cast(Sequence[object], row['seeds']))
                )
                for row in result
            ),
        )
    ),
)


_DEAL_POLICY_11: Final[DealPolicyPoolRows] = (
    DealPolicyPoolRows(*_DEAL_ARGS_11)
)


@deal.pre(_DEAL_POLICY_11.check_pool_rows_pre_01)
@deal.pre(_DEAL_POLICY_11.check_pool_rows_pre_02)
@deal.pre(_DEAL_POLICY_11.check_pool_rows_pre_03)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_01)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_02)
@deal.ensure(_DEAL_POLICY_11.check_pool_rows_ensure_01)
@deal.ensure(_DEAL_POLICY_11.check_pool_rows_ensure_02)
@deal.post(_DEAL_POLICY_11.r72_check_pool_rows_post_08)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_03)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_04)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_05)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_06)
@deal.post(_DEAL_POLICY_11.check_pool_rows_post_07)
def pool_rows(
    project: str,
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Pool equal-design replicates without losing between-run variation.

    Pool complete equal-design replicates without losing between-run
    variation.

    Validate case keys, stream identities and individual partitions before
    aggregation. Convert integer cells exactly. Moment records produced by
    the public constructors contain Python real scalars; retain that
    canonical int/float domain when reconstructing sufficient statistics.
    Do not coerce text or arbitrary objects into published observations.
    """
    if project not in PROJECTS or not rows:
        raise ValueError(
            'Pooling requires a supported project and nonempty rows',
        )
    groups: dict[
        tuple[int] | tuple[int, int, str], list[Mapping[str, object]],
    ] = {}
    for row in rows:
        if row.get('project') != project:
            raise ValueError(
                'Replicate project does not match the requested analysis',
            )
        if project == SEQUENTIAL:
            r, k, mode = row.get('r'), row.get('k'), row.get('mode')
            if (
                isinstance(r, bool)
                or not isinstance(r, numbers.Integral)
                or isinstance(k, bool)
                or not isinstance(k, numbers.Integral)
            ):
                raise ValueError(
                    'Invalid sequential case identity',
                )
            if (
                int(r) < 1
                or int(k) < 0
                or not isinstance(mode, str)
                or not mode
            ):
                raise ValueError('Invalid sequential case identity')
            key: tuple[int] | tuple[int, int, str] = (int(r), int(k), mode)
        else:
            index = row.get('n' if project == HOEFLIN else 'case_index')
            if (
                isinstance(index, bool)
                or not isinstance(index, numbers.Integral)
                or int(index) < (1 if project == HOEFLIN else 0)
            ):
                raise ValueError('Invalid pooled case index')
            key = (int(index),)
        groups.setdefault(key, []).append(row)
    result: list[dict[str, object]] = []
    for key in sorted(groups):
        result.append(_pool_case_group(project, groups[key]))
    return result


# Compatibility names for earlier consumers of these shared estimators.
_event_estimates = event_estimates
_moment_estimates = moment_estimates
_sample_identifiers = sample_identifiers

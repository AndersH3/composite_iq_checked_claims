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
from typing import Final, SupportsIndex, TypedDict, cast

import deal
from scipy.stats import binomtest, chi2, norm

from library.python.moments import MomentSummary, merge_moments

HOEFLIN = 'hoeflin-ferguson'
TOWERS = 'towers-multiple-test-admissions'
SEQUENTIAL = 'sequential-conditional-means'
PROJECTS = (HOEFLIN, TOWERS, SEQUENTIAL)
COMMON = {'project', 'n_samples', 'replicate', 'seed'}
MOMENT_META = COMMON | {'theory_mean', 'theory_variance'}
EVENT_META = COMMON | {
    'case_index',
    'label',
    'p_a',
    'p_b',
    'theory_joint',
    'cutoff_a',
    'cutoff_b',
}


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


# Validate and normalize stream identifiers at the statistical boundary.
# NumPy Integral values are accepted here and converted to exact Python
# integers; the downstream JSON report projection is deliberately stricter.
# Typed predicates for sample_identifiers: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_sample_identifiers_pre_01: Final[
    Callable[[Mapping[str, object]], bool | str]
] = lambda meta: isinstance(meta, dict)

_check_sample_identifiers_pre_02: Final[
    Callable[[Mapping[str, object]], bool | str]
] = (lambda meta: 'n_samples' in meta)

_check_sample_identifiers_pre_03: Final[
    Callable[[Mapping[str, object]], bool | str]
] = (lambda meta: 'replicate' in meta)

_check_sample_identifiers_pre_04: Final[
    Callable[[Mapping[str, object]], bool | str]
] = (lambda meta: 'seed' in meta)

_check_sample_identifiers_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, tuple)
    and len(cast(Sequence[object], result)) == 3
)

_check_sample_identifiers_post_02: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: type(result[0]) is int)

_check_sample_identifiers_post_03: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: type(result[1]) is int)

_check_sample_identifiers_post_04: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: type(result[2]) is int)

_check_sample_identifiers_post_05: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: result[0] >= 2)

_check_sample_identifiers_post_06: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: result[1] >= 0)

_check_sample_identifiers_post_07: Final[
    Callable[[tuple[int, int, int]], bool | str]
] = (lambda result: result[2] >= 0)

_check_sample_identifiers_ensure_01: Final[
    Callable[[Mapping[str, object], tuple[int, int, int]], bool | str]
] = (lambda meta, result: result[0] == meta['n_samples'])

_check_sample_identifiers_ensure_02: Final[
    Callable[[Mapping[str, object], tuple[int, int, int]], bool | str]
] = (lambda meta, result: result[1] == meta['replicate'])

_check_sample_identifiers_ensure_03: Final[
    Callable[[Mapping[str, object], tuple[int, int, int]], bool | str]
] = (lambda meta, result: result[2] == meta['seed'])


@deal.pre(_check_sample_identifiers_pre_01)
@deal.pre(_check_sample_identifiers_pre_02)
@deal.pre(_check_sample_identifiers_pre_03)
@deal.pre(_check_sample_identifiers_pre_04)
@deal.post(_check_sample_identifiers_post_01)
@deal.post(_check_sample_identifiers_post_02)
@deal.post(_check_sample_identifiers_post_03)
@deal.post(_check_sample_identifiers_post_04)
@deal.post(_check_sample_identifiers_post_05)
@deal.post(_check_sample_identifiers_post_06)
@deal.post(_check_sample_identifiers_post_07)
@deal.ensure(_check_sample_identifiers_ensure_01)
@deal.ensure(_check_sample_identifiers_ensure_02)
@deal.ensure(_check_sample_identifiers_ensure_03)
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


# Sequential reporting uses a single affine IQ scale. Keeping the
# transformation separate makes the model-independent moment logic clearer.
# Typed predicates for _sequential_iq_fields: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_sequential_iq_fields_pre_01: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = (lambda n, mean, mu, variance, v, se: type(n) is int and n >= 2)

_check_sequential_iq_fields_pre_02: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = lambda n, mean, mu, variance, v, se: math.isfinite(mean)

_check_sequential_iq_fields_pre_03: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = lambda n, mean, mu, variance, v, se: math.isfinite(mu)

_check_sequential_iq_fields_pre_04: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = (
    lambda n, mean, mu, variance, v, se: math.isfinite(variance)
    and variance >= 0
)

_check_sequential_iq_fields_pre_05: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = (lambda n, mean, mu, variance, v, se: math.isfinite(v) and v >= 0)

_check_sequential_iq_fields_pre_06: Final[
    Callable[[int, float, float, float, float, float], bool | str]
] = (lambda n, mean, mu, variance, v, se: math.isfinite(se) and se >= 0)

_check_sequential_iq_fields_ensure_01: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = (
    lambda n, mean, mu, variance, v, se, result: result['mean_iq']
    == 100 + 15 * mean
)

_check_sequential_iq_fields_ensure_02: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = (
    lambda n, mean, mu, variance, v, se, result: result['theory_mean_iq']
    == 100 + 15 * mu
)

_check_sequential_iq_fields_ensure_03: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = lambda n, mean, mu, variance, v, se, result: result[
    'sd_iq'
] == 15 * math.sqrt(
    variance,
)

_check_sequential_iq_fields_ensure_04: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = lambda n, mean, mu, variance, v, se, result: result[
    'theory_sd_iq'
] == 15 * math.sqrt(
    v,
)

_check_sequential_iq_fields_ensure_05: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = (
    lambda n, mean, mu, variance, v, se, result: result['mean_se_iq']
    == 15 * se
)

_check_sequential_iq_fields_post_01: Final[
    Callable[[dict[str, float]], bool | str]
] = (lambda result: 0 <= result['sd_low_iq'] <= result['sd_high_iq'])

_check_sequential_iq_fields_ensure_06: Final[
    Callable[
        [int, float, float, float, float, float, dict[str, float]], bool | str,
    ]
] = (
    lambda n, mean, mu, variance, v, se, result: variance != 0
    or result['sd_low_iq'] == result['sd_high_iq'] == 0
)


@deal.pre(_check_sequential_iq_fields_pre_01)
@deal.pre(_check_sequential_iq_fields_pre_02)
@deal.pre(_check_sequential_iq_fields_pre_03)
@deal.pre(_check_sequential_iq_fields_pre_04)
@deal.pre(_check_sequential_iq_fields_pre_05)
@deal.pre(_check_sequential_iq_fields_pre_06)
@deal.ensure(_check_sequential_iq_fields_ensure_01)
@deal.ensure(_check_sequential_iq_fields_ensure_02)
@deal.ensure(_check_sequential_iq_fields_ensure_03)
@deal.ensure(_check_sequential_iq_fields_ensure_04)
@deal.ensure(_check_sequential_iq_fields_ensure_05)
@deal.post(_check_sequential_iq_fields_post_01)
@deal.ensure(_check_sequential_iq_fields_ensure_06)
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
    return dict(
        mean_iq=100 + 15 * mean,
        theory_mean_iq=100 + 15 * mu,
        sd_iq=15 * math.sqrt(variance),
        theory_sd_iq=15 * math.sqrt(v),
        mean_se_iq=15 * se,
        sd_low_iq=15 * low,
        sd_high_iq=15 * high,
    )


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


# Separate model-independent moment calculations from case metadata and
# project-specific IQ units. The flat publication record remains unchanged.
# Typed predicates for moment_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_moment_estimates_pre_01: Final[
    Callable[
        [int, object, object, object, Sequence[object], Mapping[str, object]],
        bool | str,
    ]
] = (
    lambda n, mean, variance, mse, counts, meta: type(n) is int and n >= 2
)

_check_moment_estimates_pre_02: Final[
    Callable[
        [int, object, object, object, Sequence[object], Mapping[str, object]],
        bool | str,
    ]
] = (
    lambda n, mean, variance, mse, counts, meta: isinstance(
        counts, (tuple, list),
    )
    and len(counts) == 3
)

_check_moment_estimates_pre_03: Final[
    Callable[
        [int, object, object, object, Sequence[object], Mapping[str, object]],
        bool | str,
    ]
] = (
    lambda n, mean, variance, mse, counts, meta: isinstance(meta, dict)
    and {'theory_mean', 'theory_variance'} <= meta.keys()
)

_check_moment_estimates_ensure_01: Final[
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
] = lambda n, mean, variance, mse, counts, meta, result: (
    result['count2'],
    result['count3'],
    result['count_rare'],
) == tuple(
    counts,
)

_check_moment_estimates_ensure_02: Final[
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
] = (
    lambda n, mean, variance, mse, counts, meta, result: 0
    <= result['count_rare']
    <= result['count3']
    <= result['count2']
    <= n
)

_check_moment_estimates_ensure_03: Final[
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
] = (
    lambda n, mean, variance, mse, counts, meta, result: result['rate2']
    == result['count2'] / n
)

_check_moment_estimates_ensure_04: Final[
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
] = (
    lambda n, mean, variance, mse, counts, meta, result: result['rate3']
    == result['count3'] / n
)

_check_moment_estimates_ensure_05: Final[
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
] = (
    lambda n, mean, variance, mse, counts, meta, result: result['rate_rare']
    == result['count_rare'] / n
)

_check_moment_estimates_post_01: Final[
    Callable[[MomentEstimates], bool | str]
] = lambda result: math.isfinite(result['mean'])

_check_moment_estimates_post_02: Final[
    Callable[[MomentEstimates], bool | str]
] = (
    lambda result: math.isfinite(result['variance'])
    and result['variance'] >= 0
)

_check_moment_estimates_post_03: Final[
    Callable[[MomentEstimates], bool | str]
] = (lambda result: math.isfinite(result['mse']) and result['mse'] >= 0)

_check_moment_estimates_post_04: Final[
    Callable[[MomentEstimates], bool | str]
] = lambda result: result['observed_sd'] == math.sqrt(result['variance'])

_check_moment_estimates_post_05: Final[
    Callable[[MomentEstimates], bool | str]
] = (lambda result: result['mean_se'] >= 0)

_check_moment_estimates_post_06: Final[
    Callable[[MomentEstimates], bool | str]
] = (lambda result: result['mean_error_se'] >= 0)

_check_moment_estimates_post_07: Final[
    Callable[[MomentEstimates], bool | str]
] = (
    lambda result: 0
    <= result['rare_low']
    <= result['rate_rare']
    <= result['rare_high']
    <= 1
)

_check_moment_estimates_post_08: Final[
    Callable[[MomentEstimates], bool | str]
] = (lambda result: result['theory_rate_rare'] == 1e-6)


@deal.pre(_check_moment_estimates_pre_01)
@deal.pre(_check_moment_estimates_pre_02)
@deal.pre(_check_moment_estimates_pre_03)
@deal.ensure(_check_moment_estimates_ensure_01)
@deal.ensure(_check_moment_estimates_ensure_02)
@deal.ensure(_check_moment_estimates_ensure_03)
@deal.ensure(_check_moment_estimates_ensure_04)
@deal.ensure(_check_moment_estimates_ensure_05)
@deal.post(_check_moment_estimates_post_01)
@deal.post(_check_moment_estimates_post_02)
@deal.post(_check_moment_estimates_post_03)
@deal.post(_check_moment_estimates_post_04)
@deal.post(_check_moment_estimates_post_05)
@deal.post(_check_moment_estimates_post_06)
@deal.post(_check_moment_estimates_post_07)
@deal.post(_check_moment_estimates_post_08)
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
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise ValueError(
                'Moment inputs must be finite bounded real values',
            )
        numeric = float(value)
        # Preserve the original real-domain bounds before rounding to
        # binary64. In particular a tiny negative Fraction or longdouble
        # must not become a valid zero variance merely by underflow.
        # Compare the Real itself to exact integer endpoints. The abstract
        # __abs__ return type is less precise than Real's ordering protocol.
        if (
            not math.isfinite(numeric)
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
    observed_mean, observed_variance, observed_mse, mu, v = values
    if observed_variance < 0 or observed_mse < 0 or v < 0:
        raise ValueError(
            'Variances and mean squared errors must be nonnegative',
        )
    tails: list[int] = []
    for count in counts:
        if isinstance(count, bool) or not isinstance(count, numbers.Integral):
            raise ValueError(
                'Tail counts must be nonnegative integers bounded by the '
                'sample size',
            )
        exact = int(count)
        if not 0 <= exact <= n:
            raise ValueError(
                'Tail counts must be nonnegative integers bounded by the '
                'sample size',
            )
        tails.append(exact)
    if len(tails) != 3:
        raise ValueError('Exactly three nested tail counts are required')
    c2, c3, cr = tails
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
_r72_check_moment_result_post_04: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
    and isinstance(cast(Mapping[object, object], result)['_meta'], dict)
)

_r72_check_moment_result_post_08: Final[
    Callable[[dict[str, object]], bool | str]
] = lambda result: all(
    isinstance(value, float) and value >= 0
    for value in (result['variance'], result['mse'], result['mean_error_se'])
)

_r72_check_moment_result_post_09: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: isinstance(result['rare_low'], float)
    and isinstance(result['rate_rare'], float)
    and isinstance(result['rare_high'], float)
    and 0
    <= result['rare_low']
    <= result['rate_rare']
    <= result['rare_high']
    <= 1
)

_r72_check_moment_result_post_12: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: isinstance(result['rate2'], float)
    and 0 <= result['rate2'] <= 1
)

_r72_check_moment_result_post_13: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: isinstance(result['rate3'], float)
    and 0 <= result['rate3'] <= 1
)

_r72_check_moment_result_post_14: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: type(result['count2']) is int
    and type(result['count3']) is int
    and type(result['count_rare']) is int
    and result['count2'] >= result['count3'] >= result['count_rare']
)

_r72_check_moment_result_post_15: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: type(result['n_samples']) is int
    and result['n_samples'] >= 2
)


# Typed predicates for moment_result; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_moment_result_pre(TypedDict):
    """Exact bound pre argument record for moment_result."""

    meta: Mapping[str, object]
    mean: object
    variance: object
    mse: object
    counts: Sequence[object]


_r75_check_moment_result_pre_01: Final[
    Callable[[_R75Bound_moment_result_pre], bool | str]
] = lambda _: (isinstance(_['meta'], dict))

_r75_check_moment_result_pre_02: Final[
    Callable[[_R75Bound_moment_result_pre], bool | str]
] = lambda _: (
    MOMENT_META <= _['meta'].keys()
    and _['meta']['project'] in (HOEFLIN, SEQUENTIAL)
)

_r75_check_moment_result_pre_03: Final[
    Callable[[_R75Bound_moment_result_pre], bool | str]
] = lambda _: (
    isinstance(_['counts'], (list, tuple)) and len(_['counts']) == 3
)


class _R75Bound_moment_result_ensure(TypedDict):
    """Exact bound ensure argument record for moment_result."""

    meta: Mapping[str, object]
    mean: object
    variance: object
    mse: object
    counts: Sequence[object]
    result: dict[str, object]


_r75_check_moment_result_ensure_05: Final[
    Callable[[_R75Bound_moment_result_ensure], bool | str]
] = lambda _: (
    all(_['result'][key] == value for key, value in _['meta'].items())
)

_r75_check_moment_result_ensure_06: Final[
    Callable[[_R75Bound_moment_result_ensure], bool | str]
] = lambda _: (
    all(
        isinstance(value, numbers.Real) and _['result'][key] == float(value)
        for key, value in (
            ('mean', _['mean']),
            ('variance', _['variance']),
            ('mse', _['mse']),
        )
    )
)

_r75_check_moment_result_ensure_07: Final[
    Callable[[_R75Bound_moment_result_ensure], bool | str]
] = lambda _: (
    (_['result']['count2'], _['result']['count3'], _['result']['count_rare'])
    == tuple(_['counts'])
)


@deal.pre(_r75_check_moment_result_pre_01)
@deal.pre(_r75_check_moment_result_pre_02)
@deal.pre(_r75_check_moment_result_pre_03)
@deal.post(_r72_check_moment_result_post_04)
@deal.ensure(_r75_check_moment_result_ensure_05)
@deal.ensure(_r75_check_moment_result_ensure_06)
@deal.ensure(_r75_check_moment_result_ensure_07)
@deal.post(_r72_check_moment_result_post_08)
@deal.post(_r72_check_moment_result_post_09)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
@deal.post(_r72_check_moment_result_post_12)
@deal.post(_r72_check_moment_result_post_13)
@deal.post(_r72_check_moment_result_post_14)
@deal.post(_r72_check_moment_result_post_15)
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
    if not MOMENT_META <= meta.keys() or meta.get('project') not in (
        HOEFLIN,
        SEQUENTIAL,
    ):
        raise ValueError(
            'Moment metadata must identify a complete moment case',
        )
    n, _, _ = sample_identifiers(meta)
    estimates = moment_estimates(n, mean, variance, mse, counts, meta)
    clean = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value) if isinstance(value, numbers.Real) else value
        )
        for key, value in meta.items()
    }
    json.dumps(clean, allow_nan=False)
    # Merge the derived values in their historical order, then apply
    # the project-specific unit transformation without changing metadata.
    row: dict[str, object] = dict(clean)
    row.update(_meta=dict(clean), **estimates)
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
            or isinstance(scale, bool)
            or not isinstance(scale, numbers.Real)
            or isinstance(target, bool)
            or not isinstance(target, numbers.Real)
            or not 0 < float(scale) <= 1
            or not 0 <= float(target) <= 1
        ):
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
            or int(r) < 1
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
        mu, v = clean['theory_mean'], clean['theory_variance']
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


# The same selected-denominator calculation applies in both directions.
# A zero denominator has no conditional probability or confidence interval.
# Typed predicates for _conditional_wilson: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_conditional_wilson_pre_01: Final[Callable[[int, int], bool | str]] = (
    lambda both, selected: type(both) is int
)

_check_conditional_wilson_pre_02: Final[Callable[[int, int], bool | str]] = (
    lambda both, selected: type(selected) is int
)

_check_conditional_wilson_pre_03: Final[Callable[[int, int], bool | str]] = (
    lambda both, selected: both >= 0
)

_check_conditional_wilson_pre_04: Final[Callable[[int, int], bool | str]] = (
    lambda both, selected: both <= selected
)

_check_conditional_wilson_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, tuple)
    and len(cast(Sequence[object], result)) == 3
)

_check_conditional_wilson_ensure_01: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = lambda both, selected, result: selected != 0 or result == (
    None,
    None,
    None,
)

_check_conditional_wilson_ensure_02: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = (
    lambda both, selected, result: selected == 0
    or result[0] == both / selected
)

_check_conditional_wilson_ensure_03: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = lambda both, selected, result: selected == 0 or all(
    isinstance(value, float) for value in result
)

_check_conditional_wilson_ensure_04: Final[
    Callable[
        [int, int, tuple[float | None, float | None, float | None]],
        bool | str,
    ]
] = lambda both, selected, result: selected == 0 or (
    result[1] is not None
    and result[0] is not None
    and 0 <= result[1] <= result[0]
)

_check_conditional_wilson_ensure_05: Final[
    Callable[
        [int, int, tuple[float | None, float | None, float | None]],
        bool | str,
    ]
] = lambda both, selected, result: selected == 0 or (
    result[0] is not None
    and result[2] is not None
    and result[0] <= result[2] <= 1
)

_check_conditional_wilson_ensure_06: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = (
    lambda both, selected, result: selected == 0 or both != 0 or result[1] == 0
)

_check_conditional_wilson_ensure_07: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = (
    lambda both, selected, result: selected == 0
    or both != selected
    or result[2] == 1
)

_check_conditional_wilson_ensure_08: Final[
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
] = (
    lambda both, selected, result: selected == 0
    or both != 0
    or (result[2] is not None and result[2] > 0)
)


@deal.pre(_check_conditional_wilson_pre_01)
@deal.pre(_check_conditional_wilson_pre_02)
@deal.pre(_check_conditional_wilson_pre_03)
@deal.pre(_check_conditional_wilson_pre_04)
@deal.post(_check_conditional_wilson_post_01)
@deal.ensure(_check_conditional_wilson_ensure_01)
@deal.ensure(_check_conditional_wilson_ensure_02)
@deal.ensure(_check_conditional_wilson_ensure_03)
# Bounds must independently establish defined endpoints before comparing
# them. A prior decorator cannot narrow the result inside this validator.
@deal.ensure(_check_conditional_wilson_ensure_04)
@deal.ensure(_check_conditional_wilson_ensure_05)
@deal.ensure(_check_conditional_wilson_ensure_06)
@deal.ensure(_check_conditional_wilson_ensure_07)
@deal.ensure(_check_conditional_wilson_ensure_08)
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


# The typed numerical kernel neither reads nor rewrites provenance.
# Typed predicates for event_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_event_estimates_pre_01: Final[
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
] = (lambda n, counts, meta: type(n) is int and n >= 2)

_check_event_estimates_pre_02: Final[
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
] = (
    lambda n, counts, meta: isinstance(counts, (tuple, list))
    and len(counts) == 4
)

_check_event_estimates_pre_03: Final[
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
] = lambda n, counts, meta: isinstance(meta, dict)

_check_event_estimates_pre_04: Final[
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
] = (lambda n, counts, meta: {'p_a', 'p_b', 'theory_joint'} <= meta.keys())

_check_event_estimates_ensure_01: Final[
    Callable[
        [int, Sequence[object], Mapping[str, object], EventEstimates],
        bool | str,
    ]
] = (
    lambda n, counts, meta, result: result['neither']
    + result['a_only']
    + result['b_only']
    + result['both']
    == n
)

_check_event_estimates_post_01: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: min(
        result['neither'], result['a_only'], result['b_only'], result['both'],
    )
    >= 0
)

_check_event_estimates_post_02: Final[
    Callable[[EventEstimates], bool | str]
] = (lambda result: result['marginal_a'] == result['a_only'] + result['both'])

_check_event_estimates_post_03: Final[
    Callable[[EventEstimates], bool | str]
] = (lambda result: result['marginal_b'] == result['b_only'] + result['both'])

_check_event_estimates_post_04: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: result['union_count']
    == result['a_only'] + result['b_only'] + result['both']
)

_check_event_estimates_ensure_02: Final[
    Callable[
        [int, Sequence[object], Mapping[str, object], EventEstimates],
        bool | str,
    ]
] = (
    lambda n, counts, meta, result: result['joint'] == result['both'] / n
)

_check_event_estimates_ensure_03: Final[
    Callable[
        [int, Sequence[object], Mapping[str, object], EventEstimates],
        bool | str,
    ]
] = (
    lambda n, counts, meta, result: result['union']
    == result['union_count'] / n
)

_check_event_estimates_post_05: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: 0
    <= result['joint_low']
    <= result['joint']
    <= result['joint_high']
    <= 1
)

_check_event_estimates_post_06: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: 0
    <= result['union_low']
    <= result['union']
    <= result['union_high']
    <= 1
)

_check_event_estimates_post_07: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: 0
    <= result['exact_joint_low']
    <= result['joint']
    <= result['exact_joint_high']
    <= 1
)

_check_event_estimates_post_08: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: result['marginal_a'] != 0
    or result['conditional_b_given_a'] is None
)

_check_event_estimates_post_09: Final[
    Callable[[EventEstimates], bool | str]
] = (
    lambda result: result['marginal_b'] != 0
    or result['conditional_a_given_b'] is None
)

_check_event_estimates_post_10: Final[
    Callable[[EventEstimates], bool | str]
] = (lambda result: result['mean_error_se'] >= 0)


@deal.pre(_check_event_estimates_pre_01)
@deal.pre(_check_event_estimates_pre_02)
@deal.pre(_check_event_estimates_pre_03)
@deal.pre(_check_event_estimates_pre_04)
@deal.ensure(_check_event_estimates_ensure_01)
@deal.post(_check_event_estimates_post_01)
@deal.post(_check_event_estimates_post_02)
@deal.post(_check_event_estimates_post_03)
@deal.post(_check_event_estimates_post_04)
@deal.ensure(_check_event_estimates_ensure_02)
@deal.ensure(_check_event_estimates_ensure_03)
@deal.post(_check_event_estimates_post_05)
@deal.post(_check_event_estimates_post_06)
@deal.post(_check_event_estimates_post_07)
@deal.post(_check_event_estimates_post_08)
@deal.post(_check_event_estimates_post_09)
@deal.post(_check_event_estimates_post_10)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def event_estimates(
    n: int,
    counts: Sequence[object],
    meta: Mapping[str, object],
) -> EventEstimates:
    """Compute event statistics from validated integer cells and real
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
    pa, pb, j = probabilities
    if (
        not all(math.isfinite(value) for value in (pa, pb, j))
        or not 0 < pa < 1
        or not 0 < pb < 1
        or not max(0, pa + pb - 1) <= j <= min(pa, pb)
    ):
        raise ValueError(
            'Theoretical event probabilities violate their domain',
        )
    neither, aonly, bonly, both = cells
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


# Typed predicates for event_result: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_event_result_pre_01: Final[
    Callable[[Mapping[str, object], Sequence[SupportsIndex]], bool | str]
] = (lambda meta, counts: isinstance(meta, dict) and EVENT_META <= meta.keys())

_check_event_result_pre_02: Final[
    Callable[[Mapping[str, object], Sequence[SupportsIndex]], bool | str]
] = (lambda meta, counts: meta['project'] == TOWERS)

_check_event_result_pre_03: Final[
    Callable[[Mapping[str, object], Sequence[SupportsIndex]], bool | str]
] = (
    lambda meta, counts: isinstance(counts, (tuple, list)) and len(counts) == 4
)

_check_event_result_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
    and isinstance(cast(Mapping[object, object], result)['_meta'], dict)
)

_check_event_result_ensure_01: Final[
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
] = (
    lambda meta, counts, result: sum(int(count) for count in counts)
    == result['n_samples']
)

_check_event_result_ensure_02: Final[
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
] = lambda meta, counts, result: (
    result['neither'],
    result['a_only'],
    result['b_only'],
    result['both'],
) == tuple(
    counts,
)

_check_event_result_ensure_03: Final[
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
] = (
    lambda meta, counts, result: result['joint']
    == int(counts[3]) / sample_identifiers(meta)[0]
)

_check_event_result_post_02: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: isinstance(result['joint_low'], float)
    and isinstance(result['joint'], float)
    and isinstance(result['joint_high'], float)
    and 0
    <= result['joint_low']
    <= result['joint']
    <= result['joint_high']
    <= 1
)

_check_event_result_post_03: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: isinstance(result['union_low'], float)
    and isinstance(result['union'], float)
    and isinstance(result['union_high'], float)
    and 0
    <= result['union_low']
    <= result['union']
    <= result['union_high']
    <= 1
)

_check_event_result_ensure_04: Final[
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
] = lambda meta, counts, result: result['conditional_b_given_a'] == (
    int(counts[3]) / (int(counts[1]) + int(counts[3]))
    if int(counts[1]) + int(counts[3])
    else None
)

_check_event_result_ensure_05: Final[
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
] = lambda meta, counts, result: result['conditional_a_given_b'] == (
    int(counts[3]) / (int(counts[2]) + int(counts[3]))
    if int(counts[2]) + int(counts[3])
    else None
)

_check_event_result_post_04: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: type(result['a_only']) is int
    and type(result['both']) is int
    and result['marginal_a'] == result['a_only'] + result['both']
)

_check_event_result_post_05: Final[
    Callable[[dict[str, object]], bool | str]
] = (
    lambda result: type(result['b_only']) is int
    and type(result['both']) is int
    and result['marginal_b'] == result['b_only'] + result['both']
)


@deal.pre(_check_event_result_pre_01)
@deal.pre(_check_event_result_pre_02)
@deal.pre(_check_event_result_pre_03)
@deal.post(_check_event_result_post_01)
@deal.ensure(_check_event_result_ensure_01)
@deal.ensure(_check_event_result_ensure_02)
@deal.ensure(_check_event_result_ensure_03)
@deal.post(_check_event_result_post_02)
@deal.post(_check_event_result_post_03)
@deal.ensure(_check_event_result_ensure_04)
@deal.ensure(_check_event_result_ensure_05)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
@deal.post(_check_event_result_post_04)
@deal.post(_check_event_result_post_05)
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
    if meta.get('project') != TOWERS or not EVENT_META <= meta.keys():
        raise ValueError(
            'Event metadata must identify the complete Towers case',
        )
    n, _, _ = sample_identifiers(meta)
    estimates = event_estimates(n, counts, meta)
    clean = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value) if isinstance(value, numbers.Real) else value
        )
        for key, value in meta.items()
    }
    json.dumps(clean, allow_nan=False)
    # Metadata can include additional JSON-compatible fields; advertise the
    # heterogeneous mapping rather than claiming a closed TypedDict schema.
    row: dict[str, object] = dict(clean)
    # Retain the metadata keys, insertion order and flat JSON schema.
    row.update(_meta=dict(clean), **estimates)
    return row


# This boundary receives sufficient statistics already validated by pool_rows.
# Reuse MomentSummary for the two-pass merge rather than duplicate its schema.
# Typed predicates for _pool_moment_group: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_pool_moment_group_pre_01: Final[
    Callable[[Mapping[str, object], list[MomentSummary]], bool | str]
] = (lambda meta, group: isinstance(meta, dict) and MOMENT_META <= meta.keys())

_check_pool_moment_group_pre_02: Final[
    Callable[[Mapping[str, object], list[MomentSummary]], bool | str]
] = lambda meta, group: meta['project'] in (HOEFLIN, SEQUENTIAL)

_check_pool_moment_group_pre_03: Final[
    Callable[[Mapping[str, object], object], bool | str]
] = lambda meta, group: isinstance(group, list) and bool(
    cast(Sequence[object], group),
)

_check_pool_moment_group_pre_04: Final[
    Callable[[Mapping[str, object], list[MomentSummary]], bool | str]
] = (
    lambda meta, group: type(meta['n_samples']) is int
    and meta['n_samples'] >= 2
)

_check_pool_moment_group_pre_05: Final[
    Callable[[Mapping[str, object], list[MomentSummary]], bool | str]
] = lambda meta, group: meta['n_samples'] == sum(part['n'] for part in group)

# Runtime return-class validation must be able to inspect an arbitrary object.
_check_pool_moment_group_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
)

_check_pool_moment_group_post_02: Final[
    Callable[[dict[str, object]], bool | str]
] = lambda result: all(
    isinstance(value, float) and value >= 0
    for value in (result['variance'], result['mse'])
)

_check_pool_moment_group_ensure_01: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = (
    lambda meta, group, result: result['n_samples'] == meta['n_samples']
)

_check_pool_moment_group_ensure_02: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: result['count2'] == sum(
    part['counts'][0] for part in group
)

_check_pool_moment_group_ensure_03: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: result['count3'] == sum(
    part['counts'][1] for part in group
)

_check_pool_moment_group_ensure_04: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: result['count_rare'] == sum(
    part['counts'][2] for part in group
)

# Typed predicates for _pool_moment_group; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_pool_moment_group_ensure_09: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: result['mean'] == math.fsum(
    part['n'] * part['mean'] for part in group
) / sum(
    part['n'] for part in group
)

_r72_check_pool_moment_group_ensure_10: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: isinstance(result['mean'], float) and result[
    'variance'
] == (
    math.fsum(part['m2'] for part in group)
    + math.fsum(
        part['n'] * (part['mean'] - result['mean']) ** 2 for part in group
    )
) / (
    sum(part['n'] for part in group) - 1
)

_r72_check_pool_moment_group_ensure_11: Final[
    Callable[
        [Mapping[str, object], list[MomentSummary], dict[str, object]],
        bool | str,
    ]
] = lambda meta, group, result: result['mse'] == math.fsum(
    part['mse_sum'] for part in group
) / sum(
    part['n'] for part in group
)


@deal.pre(_check_pool_moment_group_pre_01)
@deal.pre(_check_pool_moment_group_pre_02)
@deal.pre(_check_pool_moment_group_pre_03)
@deal.pre(_check_pool_moment_group_pre_04)
@deal.pre(_check_pool_moment_group_pre_05)
@deal.post(_check_pool_moment_group_post_01)
@deal.post(_check_pool_moment_group_post_02)
@deal.ensure(_check_pool_moment_group_ensure_01)
@deal.ensure(_r72_check_pool_moment_group_ensure_09)
@deal.ensure(_r72_check_pool_moment_group_ensure_10)
@deal.ensure(_r72_check_pool_moment_group_ensure_11)
@deal.ensure(_check_pool_moment_group_ensure_02)
@deal.ensure(_check_pool_moment_group_ensure_03)
@deal.ensure(_check_pool_moment_group_ensure_04)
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
    if type(total) is not int or total < 2 or not group:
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


# Typed predicates for pool_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_check_pool_rows_pre_01: Final[
    Callable[[str, Sequence[Mapping[str, object]]], bool | str]
] = (lambda project, rows: project in PROJECTS)

_check_pool_rows_pre_02: Final[
    Callable[[str, Sequence[Mapping[str, object]]], bool | str]
] = (
    lambda project, rows: isinstance(rows, list)
    and bool(rows)
    and all(isinstance(row, dict) for row in rows)
)

_check_pool_rows_pre_03: Final[
    Callable[[str, Sequence[Mapping[str, object]]], bool | str]
] = lambda project, rows: all(row.get('project') == project for row in rows)

# Runtime return-class validation must be able to inspect an arbitrary object.
_check_pool_rows_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, list)
)

_check_pool_rows_post_02: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    row['replicate'] == 0 and row['seed'] == 0 for row in result
)

_check_pool_rows_ensure_01: Final[
    Callable[
        [str, Sequence[Mapping[str, object]], list[dict[str, object]]],
        bool | str,
    ]
] = lambda project, rows, result: sum(
    sample_identifiers(row)[0] for row in result
) == sum(
    sample_identifiers(row)[0] for row in rows
)

_check_pool_rows_ensure_02: Final[
    Callable[
        [str, Sequence[Mapping[str, object]], list[dict[str, object]]],
        bool | str,
    ]
] = lambda project, rows, result: bool(result) and len(result) <= len(rows)

_check_pool_rows_post_03: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    type(row['n_samples']) is int and row['n_samples'] >= 2 for row in result
)

_check_pool_rows_post_04: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    '_meta' in row and isinstance(row['_meta'], dict) for row in result
)

_check_pool_rows_post_05: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(row['project'] in PROJECTS for row in result)

_check_pool_rows_post_06: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    'seeds' in row and isinstance(row['seeds'], list) for row in result
)

_check_pool_rows_post_07: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    isinstance(row['seeds'], list)
    and len(set(cast(Sequence[object], row['seeds']))) == row['replicates']
    for row in result
)

# Typed predicates for pool_rows; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_pool_rows_post_08: Final[
    Callable[[list[dict[str, object]]], bool | str]
] = lambda result: all(
    type(row['replicates']) is int
    and row['replicates'] >= 1
    and isinstance(row['seeds'], list)
    and row['replicates'] == len(cast(Sequence[object], row['seeds']))
    for row in result
)


@deal.pre(_check_pool_rows_pre_01)
@deal.pre(_check_pool_rows_pre_02)
@deal.pre(_check_pool_rows_pre_03)
@deal.post(_check_pool_rows_post_01)
@deal.post(_check_pool_rows_post_02)
@deal.ensure(_check_pool_rows_ensure_01)
@deal.ensure(_check_pool_rows_ensure_02)
@deal.post(_r72_check_pool_rows_post_08)
@deal.raises(ValueError, TypeError, KeyError, OverflowError)
@deal.has('network')
@deal.post(_check_pool_rows_post_03)
@deal.post(_check_pool_rows_post_04)
@deal.post(_check_pool_rows_post_05)
@deal.post(_check_pool_rows_post_06)
@deal.post(_check_pool_rows_post_07)
def pool_rows(
    project: str,
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Pool complete equal-design replicates without losing between-run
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
                or int(r) < 1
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
        group = groups[key]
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
                for j, cell in enumerate(cells):
                    event_totals[j] += cell
            else:
                mean, variance, mse = (
                    row[name] for name in ('mean', 'variance', 'mse')
                )
                if (
                    isinstance(mean, bool)
                    or not isinstance(mean, (int, float))
                    or isinstance(variance, bool)
                    or not isinstance(variance, (int, float))
                    or isinstance(mse, bool)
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
                c2, c3, rare = tails
                # Compare exact Python ints, not mixed signed/unsigned
                # NumPy scalars.
                if not c2 >= c3 >= rare:
                    raise ValueError(
                        'An individual replicate has invalid nested event '
                        'counts',
                    )
                parts.append(
                    {
                        'n': size,
                        'mean': mean,
                        'm2': (size - 1) * variance,
                        'mse_sum': size * mse,
                        'counts': (c2, c3, rare),
                    },
                )
        total = sum(size for size, _, _ in identifiers)
        meta.update(n_samples=total, replicate=0, seed=0)
        if project == TOWERS:
            pooled = event_result(meta, tuple(event_totals))
        else:
            pooled = _pool_moment_group(meta, parts)
        # Report seed order follows exact replicate indices, not input order.
        ordered = sorted(identifiers, key=lambda identity: identity[1])
        pooled.update(
            replicates=len(group), seeds=[seed for _, _, seed in ordered],
        )
        result.append(pooled)
    return result


# Compatibility names for earlier consumers of these shared estimators.
_event_estimates = event_estimates
_moment_estimates = moment_estimates
_sample_identifiers = sample_identifiers

"""Gaussian moment estimates and sequential IQ-unit transformations.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import json
import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypedDict, cast

import deal
from scipy.stats import binomtest, chi2, norm

from library.python.numeric import exact_python_int
from library.python.statistics_schema import (
    HOEFLIN,
    MOMENT_META,
    SEQUENTIAL,
    sample_identifiers,
)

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
# Typed predicates for sequential_iq_fields: preserve the original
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
def sequential_iq_fields(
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
            sequential_iq_fields(
                n,
                estimates['mean'],
                float(mu),
                estimates['variance'],
                float(v),
                estimates['mean_se'],
            ),
        )
    return row

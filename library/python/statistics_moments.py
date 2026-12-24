"""Gaussian moment estimates and sequential IQ-unit transformations.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypedDict, cast

import deal
from scipy.stats import binomtest, chi2, norm

from library.python.numeric import exact_python_int
from library.python.statistics_moment_inputs import moment_inputs
from library.python.statistics_schema import (
    HOEFLIN,
    MOMENT_META,
    SEQUENTIAL,
    metadata_projection,
    sample_identifiers,
)


class SequentialIQRequest(NamedTuple):
    """Fixed moment inputs for the affine IQ-scale transformation."""

    n: int
    mean: float
    mu: float
    variance: float
    v: float
    se: float


type _PolicyValidator5 = Callable[[SequentialIQRequest], bool | str]
type _PolicyValidator6 = Callable[
    [SequentialIQRequest, dict[str, float]], bool | str,
]


# Sequential reporting uses a single affine IQ scale. Keeping the
# transformation separate makes the model-independent moment logic clearer.
# Typed predicates for sequential_iq_fields: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySequentialIqFields(NamedTuple):
    """Immutable named validators for sequential iq fields."""

    pre_01: _PolicyValidator5 = lambda request: (
        exact_python_int(request.n) and request.n >= 2
    )
    pre_02: _PolicyValidator5 = lambda request: (
        math.isfinite(request.mean)
    )
    pre_03: _PolicyValidator5 = lambda request: (
        math.isfinite(request.mu)
    )
    pre_04: _PolicyValidator5 = lambda request: (
        math.isfinite(request.variance) and request.variance >= 0
    )
    pre_05: _PolicyValidator5 = lambda request: (
        math.isfinite(request.v) and request.v >= 0
    )
    pre_06: _PolicyValidator5 = lambda request: (
        math.isfinite(request.se) and request.se >= 0
    )
    ensure_01: _PolicyValidator6 = (
        lambda request, result: (
            result['mean_iq'] == 100 + 15 * request.mean
        )
    )
    ensure_02: _PolicyValidator6 = (
        lambda request, result: (
            result['theory_mean_iq'] == 100 + 15 * request.mu
        )
    )
    ensure_03: _PolicyValidator6 = (
        lambda request, result: (
            result['sd_iq'] == 15 * math.sqrt(request.variance)
        )
    )
    ensure_04: _PolicyValidator6 = (
        lambda request, result: (
            result['theory_sd_iq'] == 15 * math.sqrt(request.v)
        )
    )
    ensure_05: _PolicyValidator6 = (
        lambda request, result: (
            result['mean_se_iq'] == 15 * request.se
        )
    )
    post_01: Callable[[dict[str, float]], bool | str] = lambda result: (
        0 <= result['sd_low_iq'] <= result['sd_high_iq']
    )
    ensure_06: _PolicyValidator6 = lambda request, result: (
        request.variance != 0
        or result['sd_low_iq'] == result['sd_high_iq'] == 0
    )


_DEAL_POLICY_02: Final[DealPolicySequentialIqFields] = (
    DealPolicySequentialIqFields()
)


# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 2).
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: Before call: mean is finite.
@deal.pre(_DEAL_POLICY_02.pre_02)
# Contract: Before call: mu is finite.
@deal.pre(_DEAL_POLICY_02.pre_03)
# Contract: Before call: (variance is finite; and variance is at least 0).
@deal.pre(_DEAL_POLICY_02.pre_04)
# Contract: Before call: (v is finite; and v is at least 0).
@deal.pre(_DEAL_POLICY_02.pre_05)
# Contract: Before call: (se is finite; and se is at least 0).
@deal.pre(_DEAL_POLICY_02.pre_06)
# Contract: Input/output relation: result['mean_iq'] equals 100 + 15 * mean.
@deal.ensure(_DEAL_POLICY_02.ensure_01)
# Contract: Input/output relation: result['theory_mean_iq'] equals 100 + 15 *
#   mu.
@deal.ensure(_DEAL_POLICY_02.ensure_02)
# Contract: Input/output relation: result['sd_iq'] equals 15 *
#   math.sqrt(variance).
@deal.ensure(_DEAL_POLICY_02.ensure_03)
# Contract: Input/output relation: result['theory_sd_iq'] equals 15 *
#   math.sqrt(v).
@deal.ensure(_DEAL_POLICY_02.ensure_04)
# Contract: Input/output relation: result['mean_se_iq'] equals 15 * se.
@deal.ensure(_DEAL_POLICY_02.ensure_05)
# Contract: On return: result['sd_low_iq'] lies in [0, result['sd_high_iq']].
@deal.post(_DEAL_POLICY_02.post_01)
# Contract: Input/output relation: if variance equals 0, then
#   result['sd_low_iq'] equals result['sd_high_iq']; and result['sd_high_iq']
#   equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_06)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def sequential_iq_fields(
    request: SequentialIQRequest,
) -> dict[str, float]:
    """Convert standardized sequential moments to IQ units and SD bounds.

    The affine shift applies only to means; standard deviations and standard
    errors scale by fifteen. The pointwise normal-model variance interval
    uses SciPy chi-square quantiles with n minus one degrees of freedom.
    Preserve zero-width intervals for a deterministic observed sample.
    """
    n, mean, mu, variance, v, se = request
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


class MomentEstimateRequest(NamedTuple):
    """Raw observation and model inputs, validated by the moment kernel."""

    n: int
    mean: object
    variance: object
    mse: object
    counts: Sequence[object]
    meta: Mapping[str, object]


type _PolicyValidator7 = Callable[[MomentEstimateRequest], bool | str]
type _PolicyValidator8 = Callable[
    [MomentEstimateRequest, MomentEstimates], bool | str,
]
type _PolicyValidator9 = Callable[[MomentEstimates], bool | str]


# Separate model-independent moment calculations from case metadata and
# project-specific IQ units. The flat publication record remains unchanged.
# Typed predicates for moment_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyMomentEstimates(NamedTuple):
    """Immutable named validators for moment estimates."""

    pre_01: _PolicyValidator7 = lambda request: (
        exact_python_int(request.n) and request.n >= 2
    )
    pre_02: _PolicyValidator7 = lambda request: (
        isinstance(
            request.counts,
            (tuple, list),
        )
        and len(request.counts) == 3
    )
    pre_03: _PolicyValidator7 = lambda request: (
        isinstance(request.meta, dict)
        and {'theory_mean', 'theory_variance'} <= request.meta.keys()
    )
    ensure_01: _PolicyValidator8 = (
        lambda request, result: (
            (
                result['count2'],
                result['count3'],
                result['count_rare'],
            )
            == tuple(request.counts)
        )
    )
    ensure_02: _PolicyValidator8 = (
        lambda request, result: (
            0
            <= result['count_rare']
            <= result['count3']
            <= result['count2']
            <= request.n
        )
    )
    ensure_03: _PolicyValidator8 = (
        lambda request, result: (
            result['rate2'] == result['count2'] / request.n
        )
    )
    ensure_04: _PolicyValidator8 = (
        lambda request, result: (
            result['rate3'] == result['count3'] / request.n
        )
    )
    ensure_05: _PolicyValidator8 = (
        lambda request, result: (
            result['rate_rare'] == result['count_rare'] / request.n
        )
    )
    post_01: _PolicyValidator9 = lambda result: math.isfinite(result['mean'])
    post_02: _PolicyValidator9 = lambda result: (
        math.isfinite(result['variance']) and result['variance'] >= 0
    )
    post_03: _PolicyValidator9 = lambda result: (
        math.isfinite(result['mse']) and result['mse'] >= 0
    )
    post_04: _PolicyValidator9 = lambda result: (
        result['observed_sd'] == math.sqrt(result['variance'])
    )
    post_05: _PolicyValidator9 = lambda result: result['mean_se'] >= 0
    post_06: _PolicyValidator9 = lambda result: result['mean_error_se'] >= 0
    post_07: _PolicyValidator9 = lambda result: (
        0
        <= result['rare_low']
        <= result['rate_rare']
        <= result['rare_high']
        <= 1
    )
    post_08: _PolicyValidator9 = lambda result: (
        result['theory_rate_rare'] == 1e-06
    )


_DEAL_POLICY_03: Final[DealPolicyMomentEstimates] = DealPolicyMomentEstimates()


# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 2).
@deal.pre(_DEAL_POLICY_03.pre_01)
# Contract: Before call: (counts is an instance of (tuple, list); and the
#   number of items in counts equals 3).
@deal.pre(_DEAL_POLICY_03.pre_02)
# Contract: Before call: (meta is an instance of dict; and {'theory_mean',
#   'theory_variance'} is at most the keys of meta).
@deal.pre(_DEAL_POLICY_03.pre_03)
# Contract: Input/output relation: (result['count2'], result['count3'],
#   result['count_rare']) equals tuple(counts).
@deal.ensure(_DEAL_POLICY_03.ensure_01)
# Contract: Input/output relation: 0 is at most result['count_rare']; and
#   result['count_rare'] is at most result['count3']; and result['count3'] is
#   at most result['count2']; and result['count2'] is at most n.
@deal.ensure(_DEAL_POLICY_03.ensure_02)
# Contract: Input/output relation: result['rate2'] equals result['count2'] / n.
@deal.ensure(_DEAL_POLICY_03.ensure_03)
# Contract: Input/output relation: result['rate3'] equals result['count3'] / n.
@deal.ensure(_DEAL_POLICY_03.ensure_04)
# Contract: Input/output relation: result['rate_rare'] equals
#   result['count_rare'] / n.
@deal.ensure(_DEAL_POLICY_03.ensure_05)
# Contract: On return: result['mean'] is finite.
@deal.post(_DEAL_POLICY_03.post_01)
# Contract: On return: (result['variance'] is finite; and result['variance'] is
#   at least 0).
@deal.post(_DEAL_POLICY_03.post_02)
# Contract: On return: (result['mse'] is finite; and result['mse'] is at least
#   0).
@deal.post(_DEAL_POLICY_03.post_03)
# Contract: On return: result['observed_sd'] equals
#   math.sqrt(result['variance']).
@deal.post(_DEAL_POLICY_03.post_04)
# Contract: On return: result['mean_se'] is at least 0.
@deal.post(_DEAL_POLICY_03.post_05)
# Contract: On return: result['mean_error_se'] is at least 0.
@deal.post(_DEAL_POLICY_03.post_06)
# Contract: On return: 0 is at most result['rare_low']; and result['rare_low']
#   is at most result['rate_rare']; and result['rate_rare'] is at most
#   result['rare_high']; and result['rare_high'] is at most 1.
@deal.post(_DEAL_POLICY_03.post_07)
# Contract: On return: result['theory_rate_rare'] equals 1e-06.
@deal.post(_DEAL_POLICY_03.post_08)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def moment_estimates(
    request: MomentEstimateRequest,
) -> MomentEstimates:
    """Calculate common moment estimates from checked real observations.

    Normalize real inputs once to the binary64 scale used by the estimators.
    Reject Boolean, nonreal, nonfinite and out-of-range values. Normalize
    tail counts separately to Python integers, so nesting and bounds never
    depend on floating-point conversion. Preserve the existing SciPy
    confidence intervals and deterministic-law tolerance.
    """
    n = request.n
    inputs = moment_inputs(
        n, (request.mean, request.variance, request.mse),
        request.counts, request.meta,
    )
    se = math.sqrt(inputs.theory_variance / n)
    if se == 0 and (
        abs(inputs.mean - inputs.theory_mean) > 1e-8 or inputs.variance > 1e-8
    ):
        raise ValueError(
            'A deterministic law produced nonconstant moment summaries',
        )
    rare = binomtest(inputs.count_rare, n).proportion_ci(
        confidence_level=0.95, method='exact',
    )
    interval2 = binomtest(inputs.count2, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    interval3 = binomtest(inputs.count3, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    return {
        'mean': inputs.mean,
        'variance': inputs.variance,
        'mse': inputs.mse,
        'mean_se': se,
        'mean_error_se': (
            abs(inputs.mean - inputs.theory_mean) / se if se else 0.0
        ),
        'observed_sd': math.sqrt(inputs.variance),
        'count2': inputs.count2,
        'count3': inputs.count3,
        'count_rare': inputs.count_rare,
        'rate2': inputs.count2 / n,
        'rate3': inputs.count3 / n,
        'rate_rare': inputs.count_rare / n,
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

    metadata_mapping: _MomentResultValidator1 = lambda _: isinstance(
        _['meta'], dict,
    )
    moment_project: _MomentResultValidator1 = lambda _: (
        _['meta'].keys() >= MOMENT_META
        and _['meta']['project'] in (HOEFLIN, SEQUENTIAL)
    )
    triple_counts: _MomentResultValidator1 = lambda _: (
        isinstance(_['counts'], (list, tuple)) and len(_['counts']) == 3
    )
    counts_preserved: _MomentResultValidator2 = lambda _: (
        (
            _['result']['count2'],
            _['result']['count3'],
            _['result']['count_rare'],
        )
        == tuple(_['counts'])
    )


_DEAL_POLICY_06: Final[DealPolicyMomentResult] = DealPolicyMomentResult()


@dataclass(frozen=True, slots=True)
class DealPolicyMomentResultCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    metadata_preserved: _MomentResultValidator2
    numeric_observations: _MomentResultValidator2


_DEAL_POLICY_06_COLLECTION: Final[DealPolicyMomentResultCollectionChecks] = (
    DealPolicyMomentResultCollectionChecks(
        metadata_preserved=(
            lambda _: all(
                (
                    _['result'][key] == value
                    for key, value in _['meta'].items()
                ),
            )
        ),
        numeric_observations=(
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
    )
)


# Contract: Before call: bound args['meta'] is an instance of dict.
@deal.pre(_DEAL_POLICY_06.metadata_mapping)
# Contract: Before call: (the keys of bound args['meta'] is at least
#   MOMENT_META; and bound args['meta']['project'] belongs to (HOEFLIN,
#   SEQUENTIAL)).
@deal.pre(_DEAL_POLICY_06.moment_project)
# Contract: Before call: (bound args['counts'] is an instance of (list, tuple);
#   and the number of items in bound args['counts'] equals 3).
@deal.pre(_DEAL_POLICY_06.triple_counts)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['_meta'] is an instance of dict).
@deal.post(_DEAL_POLICY_04.post_04)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of bound args['meta'], bound args['result'][key] equals value.
@deal.ensure(_DEAL_POLICY_06_COLLECTION.metadata_preserved)
# Contract: Input/output relation: for every (key, value) in (('mean', bound
#   args['mean']), ('variance', bound args['variance']), ('mse', bound
#   args['mse'])), (value is an instance of numbers.Real; and bound
#   args['result'][key] equals float(value)).
@deal.ensure(_DEAL_POLICY_06_COLLECTION.numeric_observations)
# Contract: Input/output relation: (bound args['result']['count2'], bound
#   args['result']['count3'], bound args['result']['count_rare']) equals
#   tuple(bound args['counts']).
@deal.ensure(_DEAL_POLICY_06.counts_preserved)
# Contract: On return: for every value in (result['variance'], result['mse'],
#   result['mean_error_se']), (value is an instance of float; and value is at
#   least 0).
@deal.post(_DEAL_POLICY_04.post_08)
# Contract: On return: (result['rare_low'] is an instance of float; and
#   result['rate_rare'] is an instance of float; and result['rare_high'] is an
#   instance of float; and 0 is at most result['rare_low']; and
#   result['rare_low'] is at most result['rate_rare']; and result['rate_rare']
#   is at most result['rare_high']; and result['rare_high'] is at most 1).
@deal.post(_DEAL_POLICY_04.post_09)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: On return: (result['rate2'] is an instance of float; and
#   result['rate2'] lies in [0, 1]).
@deal.post(_DEAL_POLICY_04.post_12)
# Contract: On return: (result['rate3'] is an instance of float; and
#   result['rate3'] lies in [0, 1]).
@deal.post(_DEAL_POLICY_04.post_13)
# Contract: On return: (result['count2'] has the exact built-in integer type;
#   and result['count3'] has the exact built-in integer type; and
#   result['count_rare'] has the exact built-in integer type; and
#   result['count2'] is at least result['count3']; and result['count3'] is at
#   least result['count_rare']).
@deal.post(_DEAL_POLICY_04.post_14)
# Contract: On return: (result['n_samples'] has the exact built-in integer
#   type; and result['n_samples'] is at least 2).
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
    estimates = moment_estimates(
        MomentEstimateRequest(n, mean, variance, mse, counts, meta),
    )
    row = metadata_projection(meta)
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
        theory = row['theory_mean'], row['theory_variance']
        if (
            not isinstance(theory[0], (int, float))
            or not isinstance(theory[1], (int, float))
        ):
            raise ValueError(
                'Sequential theory parameters must be real numbers',
            )
        row.update(
            sequential_iq_fields(
                SequentialIQRequest(
                    n,
                    estimates['mean'],
                    float(theory[0]),
                    estimates['variance'],
                    float(theory[1]),
                    estimates['mean_se'],
                ),
            ),
        )
    return row

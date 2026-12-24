"""Normalize moment observations and nested tail counts before estimation.

The canonical moment kernel validates real-domain bounds before binary64
conversion affects sign or magnitude. The returned record retains exact
integer tail counts. Researcher/requester: Anders Hellström.
AI-assisted refactoring.
"""

import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from typing import Final, NamedTuple

import deal

from library.python.numeric import exact_python_int


class MomentInputs(NamedTuple):
    """The checked observation, model moments and three nested tail counts."""

    mean: float
    variance: float
    mse: float
    theory_mean: float
    theory_variance: float
    count2: int
    count3: int
    count_rare: int


type _MomentPost = Callable[[MomentInputs], bool]
type _MomentEnsure = Callable[
    [int, tuple[object, object, object], Sequence[object],
     Mapping[str, object], MomentInputs], bool,
]


class DealPolicyMomentInputs(NamedTuple):
    """Return-domain and normalized-input preservation obligations."""

    finite_observed: _MomentPost
    finite_model: _MomentPost
    observed_variance: _MomentPost
    observed_mse: _MomentPost
    model_variance: _MomentPost
    bounded_mean: _MomentPost
    bounded_model: _MomentPost
    bounded_variances: _MomentPost
    exact_counts: _MomentPost
    bounded_counts: _MomentEnsure
    preserve_counts: _MomentEnsure
    preserve_mean: _MomentEnsure
    preserve_variance: _MomentEnsure
    preserve_mse: _MomentEnsure
    preserve_model: _MomentEnsure


_DEAL_ARGS_INPUTS: Final[
    tuple[
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentPost,
        _MomentEnsure,
        _MomentEnsure,
        _MomentEnsure,
        _MomentEnsure,
        _MomentEnsure,
        _MomentEnsure,
    ]
] = (
    # finite_observed
    lambda result: all(
        math.isfinite(value) for value in result[:3]
    ),
    # finite_model
    lambda result: all(
        math.isfinite(value) for value in result[3:5]
    ),
    # observed_variance
    lambda result: result.variance >= 0,
    # observed_mse
    lambda result: result.mse >= 0,
    # model_variance
    lambda result: result.theory_variance >= 0,
    # bounded_mean
    lambda result: abs(result.mean) <= 10**12,
    # bounded_model
    lambda result: abs(result.theory_mean) <= 10**12,
    # bounded_variances
    lambda result: max(
        result.variance, result.mse, result.theory_variance,
    ) <= 10**12,
    # exact_counts
    lambda result: all(
        exact_python_int(value) for value in result[5:]
    ),
    # bounded_counts
    lambda n, observations, counts, meta, result: (
        0 <= result.count_rare <= result.count3 <= result.count2 <= n
    ),
    # preserve_counts
    lambda n, observations, counts, meta, result: (
        tuple(counts) == result[5:]
    ),
    # preserve_mean
    lambda n, observations, counts, meta, result: (
        isinstance(observations[0], numbers.Real)
        and result.mean == float(observations[0])
    ),
    # preserve_variance
    (
        lambda n, observations, counts, meta, result: (
            isinstance(observations[1], numbers.Real)
            and result.variance == float(observations[1])
        )
    ),
    # preserve_mse
    lambda n, observations, counts, meta, result: (
        isinstance(observations[2], numbers.Real)
        and result.mse == float(observations[2])
    ),
    # preserve_model
    lambda n, observations, counts, meta, result: (
        isinstance(mu := meta['theory_mean'], numbers.Real)
        and isinstance(v := meta['theory_variance'], numbers.Real)
        and result.theory_mean == float(mu)
        and result.theory_variance == float(v)
    ),
)


_DEAL_POLICY_INPUTS: Final[DealPolicyMomentInputs] = (
    DealPolicyMomentInputs(*_DEAL_ARGS_INPUTS)
)


# Contract: Observed mean, variance and MSE are finite after normalization.
@deal.post(_DEAL_POLICY_INPUTS.finite_observed)
# Contract: Both normalized theoretical moments are finite.
@deal.post(_DEAL_POLICY_INPUTS.finite_model)
# Contract: Observed variance cannot be negative.
@deal.post(_DEAL_POLICY_INPUTS.observed_variance)
# Contract: Observed mean squared error cannot be negative.
@deal.post(_DEAL_POLICY_INPUTS.observed_mse)
# Contract: The theoretical variance cannot be negative.
@deal.post(_DEAL_POLICY_INPUTS.model_variance)
# Contract: Absolute mean is within the maintained binary64 working bound.
@deal.post(_DEAL_POLICY_INPUTS.bounded_mean)
# Contract: Absolute model mean is within the same working bound.
@deal.post(_DEAL_POLICY_INPUTS.bounded_model)
# Contract: All three variance/MSE quantities are within the working bound.
@deal.post(_DEAL_POLICY_INPUTS.bounded_variances)
# Contract: The three tail counts are exact built-in integers.
@deal.post(_DEAL_POLICY_INPUTS.exact_counts)
# Contract: Nested counts remain ordered and bounded by the sample size.
@deal.ensure(_DEAL_POLICY_INPUTS.bounded_counts)
# Contract: Normalization does not change the three input count values.
@deal.ensure(_DEAL_POLICY_INPUTS.preserve_counts)
# Contract: The normalized mean preserves its input's binary64 value.
@deal.ensure(_DEAL_POLICY_INPUTS.preserve_mean)
# Contract: The normalized variance preserves its input's binary64 value.
@deal.ensure(_DEAL_POLICY_INPUTS.preserve_variance)
# Contract: The normalized MSE preserves its input's binary64 value.
@deal.ensure(_DEAL_POLICY_INPUTS.preserve_mse)
# Contract: The normalized model fields retain the two input values.
@deal.ensure(_DEAL_POLICY_INPUTS.preserve_model)
# Contract: Invalid moment and count values retain the original exceptions.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Permit the Dask worker network effect, with no other I/O.
@deal.has('network')
def moment_inputs(
    n: int, observations: tuple[object, object, object],
    counts: Sequence[object], meta: Mapping[str, object],
) -> MomentInputs:
    """Check moment and tail-count domains without evaluating intervals.

    The original validation order and errors are preserved. In particular
    a tiny negative real variance is rejected before conversion can round
    it to zero, and unsigned NumPy count cells become Python integers.
    """
    raw = (
        *observations,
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
    if values[1] < 0 or values[2] < 0 or values[4] < 0:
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
    if not tails[0] >= tails[1] >= tails[2]:
        raise ValueError('Nested threshold counts are inconsistent')
    return MomentInputs(
        values[0], values[1], values[2], values[3], values[4],
        tails[0], tails[1], tails[2],
    )

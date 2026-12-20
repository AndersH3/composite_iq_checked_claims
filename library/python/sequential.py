"""Exact finite-battery formulas for any number of equal initial results.

Mathematical assumptions:
* n >= 1 initial distinct standardized Gaussian scores have observed value a.
* k >= 1 subsequent scores have the same zero population mean, unit variance,
  and pairwise correlation c as the initial scores.
* The full (n+k)-score equicorrelation covariance is positive semidefinite.
* Conditioning at a precise continuous history uses the canonical Gaussian
  regression version; at c=1 the history must lie on its diagonal support.

The returned predictions and conditional moments are algebraic consequences
of these assumptions, not statements about observed populations. Fractions
prevent silently approximating the exact IQ-150 examples. The population and
conditional variances describe different experiments, whereas the recursively
filled inclusive mean has variance zero once a, n, k and c are fixed.

Researcher/requester: Anders Hellström.
AI disclosure: OpenAI assisted the formal derivation, implementation and tests.
"""

from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from typing import Final, TypedDict

import deal

from library.python.numeric import exact_python_int


class SequentialMoments(TypedDict):
    """Exact rational predictions and variance fields for a finite battery.

    The count fields remain integers; the four moment fields are fractions
    even at degenerate covariance boundaries. The schema changes neither
    dictionary serialization nor the arithmetic used to compute results.
    """

    initial_count: int
    future_count: int
    total_count: int
    next_prediction: Fraction
    inclusive_mean: Fraction
    population_variance: Fraction
    conditional_variance: Fraction


# This named predicate owns the exact covariance-domain decision. Keep the
# admissible count and observation types explicit: no conversion to float
# is allowed at either singular endpoint.
# Typed predicates for admissible_equicorrelation: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyAdmissibleEquicorrelation:

    """Immutable named validators for admissible equicorrelation."""

    pre_01: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_02: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_03: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_04: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_05: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    post_01: Callable[[bool], bool | str]
    ensure_01: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_02: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_03: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_04: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_05: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_06: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
    ensure_07: Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]


_DEAL_POLICY_01: Final[DealPolicyAdmissibleEquicorrelation] = (
    DealPolicyAdmissibleEquicorrelation(
        pre_01=(lambda n, k, a, c: exact_python_int(n) and n >= 1),
        pre_02=(lambda n, k, a, c: exact_python_int(k) and k >= 1),
        pre_03=(
            lambda n, k, a, c: exact_python_int(n)
            and exact_python_int(k)
            and (n + k <= 1000000)
        ),
        pre_04=(lambda n, k, a, c: type(a) in (Fraction, int)),
        pre_05=(lambda n, k, a, c: type(c) in (Fraction, int)),
        post_01=(lambda result: type(result) is bool),
        ensure_01=(
            lambda n, k, a, c, result: c >= -Fraction(1, n + k - 1)
            or result is False
        ),
        ensure_02=(
            lambda n, k, a, c, result: c != -Fraction(1, n + k - 1)
            or result is True
        ),
        ensure_03=(
            lambda n, k, a, c, result: not -Fraction(1, n + k - 1) < c < 0
            or result is True
        ),
        ensure_04=(lambda n, k, a, c, result: c != 0 or result is True),
        ensure_05=(lambda n, k, a, c, result: not 0 < c < 1 or result is True),
        ensure_06=(lambda n, k, a, c, result: c != 1 or result is True),
        ensure_07=(lambda n, k, a, c, result: c <= 1 or result is False),
    )
)


@deal.pre(_DEAL_POLICY_01.pre_01)
@deal.pre(_DEAL_POLICY_01.pre_02)
@deal.pre(_DEAL_POLICY_01.pre_03)
@deal.pre(_DEAL_POLICY_01.pre_04)
@deal.pre(_DEAL_POLICY_01.pre_05)
@deal.post(_DEAL_POLICY_01.post_01)
@deal.raises()
@deal.has()
# Seven disjoint correlation regions partition the exact rational domain.
# The two endpoints deliberately remain admissible, including the full
# covariance's singular negative boundary and the diagonal support at one.
@deal.ensure(_DEAL_POLICY_01.ensure_01)
@deal.ensure(_DEAL_POLICY_01.ensure_02)
@deal.ensure(_DEAL_POLICY_01.ensure_03)
@deal.ensure(_DEAL_POLICY_01.ensure_04)
@deal.ensure(_DEAL_POLICY_01.ensure_05)
@deal.ensure(_DEAL_POLICY_01.ensure_06)
@deal.ensure(_DEAL_POLICY_01.ensure_07)
def admissible_equicorrelation(
    n: int,
    k: int,
    a: Fraction | int,
    c: Fraction | int,
) -> bool:
    """Check positive semidefiniteness for an exact equal-score history.

    The caller supplies positive exact integer counts and a rational or
    integer observation and correlation. The signature matches the public
    equal-score model so Deal can use this named predicate directly.
    For a battery of n+k scores the two covariance eigenvalues are
    1-c and 1+(n+k-1)c; both must be nonnegative. Evaluate their signs
    by rational arithmetic rather than rounding the correlation or
    computing a reciprocal in the implementation. Invalid structural
    inputs are rejected by the preconditions; the fallback checks also
    prevent accidental acceptance when this predicate is used unchecked.
    The observed value does not affect positive semidefiniteness.
    """
    if (
        not exact_python_int(n)
        or not exact_python_int(k)
        or n < 1
        or k < 1
        or n + k > 1_000_000
        or type(a) not in (Fraction, int)
        or type(c) not in (Fraction, int)
    ):
        return False
    return c <= 1 and (n + k - 1) * c >= -1


# Typed predicates for equal_initial_scores: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyEqualInitialScores:

    """Immutable named validators for equal initial scores."""

    pre_01: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_02: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_03: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_04: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    pre_05: Callable[[int, int, Fraction | int, Fraction | int], bool | str]
    ensure_01: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_02: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_03: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_04: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_05: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_06: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_07: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_08: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_09: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_10: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_11: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
    ensure_12: Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]


_DEAL_POLICY_02: Final[DealPolicyEqualInitialScores] = (
    DealPolicyEqualInitialScores(
        pre_01=(lambda n, k, a, c: exact_python_int(n) and n >= 1),
        pre_02=(lambda n, k, a, c: exact_python_int(k) and k >= 1),
        pre_03=(
            lambda n, k, a, c: exact_python_int(n)
            and exact_python_int(k)
            and (n + k <= 1000000)
        ),
        pre_04=(lambda n, k, a, c: type(a) in (Fraction, int)),
        pre_05=(lambda n, k, a, c: type(c) in (Fraction, int)),
        ensure_01=(
            lambda n, k, a, c, result: set(result)
            == {
                'initial_count',
                'future_count',
                'total_count',
                'next_prediction',
                'inclusive_mean',
                'population_variance',
                'conditional_variance',
            }
        ),
        ensure_02=(
            lambda n, k, a, c, result: result['initial_count'] == n
            and result['future_count'] == k
            and (result['total_count'] == n + k)
        ),
        ensure_03=(
            lambda n, k, a, c, result: all(
                (
                    type(result[key]) is Fraction
                    for key in (
                        'next_prediction',
                        'inclusive_mean',
                        'population_variance',
                        'conditional_variance',
                    )
                ),
            )
        ),
        ensure_04=(
            lambda n, k, a, c, result: result['next_prediction']
            * (1 + (n - 1) * c)
            == n * c * a
        ),
        ensure_05=(
            lambda n, k, a, c, result: result['inclusive_mean'] * (n + k)
            == n * a + k * result['next_prediction']
        ),
        ensure_06=(
            lambda n, k, a, c, result: result['inclusive_mean']
            * (n + k)
            * (1 + (n - 1) * c)
            == n * (1 + (n + k - 1) * c) * a
        ),
        ensure_07=(
            lambda n, k, a, c, result: result['population_variance'] * (n + k)
            == 1 + (n + k - 1) * c
        ),
        ensure_08=(
            lambda n, k, a, c, result: result['conditional_variance']
            * (n + k) ** 2
            * (1 + (n - 1) * c)
            == k * (1 - c) * (1 + (n + k - 1) * c)
        ),
        ensure_09=(
            lambda n, k, a, c, result: 0
            <= result['conditional_variance']
            <= result['population_variance']
        ),
        ensure_10=(
            lambda n, k, a, c, result: c != 1
            or result['conditional_variance'] == 0
        ),
        ensure_11=(
            lambda n, k, a, c, result: c != 0 or result['next_prediction'] == 0
        ),
        ensure_12=(
            lambda n, k, a, c, result: result['inclusive_mean'] - a
            == Fraction(k, n + k) * (result['next_prediction'] - a)
        ),
    )
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.pre(_DEAL_POLICY_02.pre_04)
@deal.pre(_DEAL_POLICY_02.pre_05)
@deal.pre(admissible_equicorrelation)
@deal.ensure(_DEAL_POLICY_02.ensure_01)
@deal.ensure(_DEAL_POLICY_02.ensure_02)
@deal.ensure(_DEAL_POLICY_02.ensure_03)
@deal.ensure(_DEAL_POLICY_02.ensure_04)
@deal.ensure(_DEAL_POLICY_02.ensure_05)
@deal.ensure(_DEAL_POLICY_02.ensure_06)
@deal.ensure(_DEAL_POLICY_02.ensure_07)
@deal.ensure(_DEAL_POLICY_02.ensure_08)
@deal.ensure(_DEAL_POLICY_02.ensure_09)
@deal.ensure(_DEAL_POLICY_02.ensure_10)
@deal.ensure(_DEAL_POLICY_02.ensure_11)
@deal.ensure(_DEAL_POLICY_02.ensure_12)
@deal.raises()
@deal.has()
def equal_initial_scores(
    n: int, k: int, a: Fraction | int, c: Fraction | int,
) -> SequentialMoments:
    """Return exact predictions and variances for arbitrary initial count n.

    The k future recursive conditional predictions are all equal to the
    returned next_prediction. The average includes all n observed results
    and all k predictions. The population variance refers to a fresh full
    battery; conditional variance refers to its actual mean with the first n
    values observed as a. The predicted average itself is nonrandom.
    All divisions have nonzero denominators in the contracted model domain.
    """
    initial_denominator = 1 + (n - 1) * c
    total = n + k
    total_denominator = 1 + (total - 1) * c
    next_prediction = Fraction(n * c * a, initial_denominator)
    inclusive_mean = Fraction(n * a + k * next_prediction, total)
    population_variance = Fraction(total_denominator, total)
    conditional_variance = Fraction(
        k * (1 - c) * total_denominator, total * total * initial_denominator,
    )
    return {
        'initial_count': n,
        'future_count': k,
        'total_count': total,
        'next_prediction': next_prediction,
        'inclusive_mean': inclusive_mean,
        'population_variance': population_variance,
        'conditional_variance': conditional_variance,
    }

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
from typing import Final, NamedTuple, TypedDict, cast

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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = (
    Callable[[int, int, Fraction | int, Fraction | int], bool | str]
)
type _PolicyValidator2 = (
    Callable[
        [int, int, Fraction | int, Fraction | int, bool], bool | str,
    ]
)


# This named predicate owns the exact covariance-domain decision. Keep the
# admissible count and observation types explicit: no conversion to float
# is allowed at either singular endpoint.
# Typed predicates for admissible_equicorrelation: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyAdmissibleEquicorrelation(NamedTuple):
    """Immutable named validators for admissible equicorrelation."""

    pre_01: _PolicyValidator1 = lambda n, k, a, c: (
        exact_python_int(n) and n >= 1
    )
    pre_02: _PolicyValidator1 = lambda n, k, a, c: (
        exact_python_int(k) and k >= 1
    )
    pre_03: _PolicyValidator1 = lambda n, k, a, c: (
        exact_python_int(n) and exact_python_int(k) and (n + k <= 1000000)
    )
    pre_04: _PolicyValidator1 = lambda n, k, a, c: type(a) in (Fraction, int)
    pre_05: _PolicyValidator1 = lambda n, k, a, c: type(c) in (Fraction, int)
    post_01: Callable[[bool], bool | str] = lambda result: isinstance(
        cast(object, result), bool,
    )
    ensure_01: _PolicyValidator2 = lambda n, k, a, c, result: (
        c >= -Fraction(1, n + k - 1) or result is False
    )
    ensure_02: _PolicyValidator2 = lambda n, k, a, c, result: (
        c != -Fraction(1, n + k - 1) or result is True
    )
    ensure_03: _PolicyValidator2 = lambda n, k, a, c, result: (
        not -Fraction(1, n + k - 1) < c < 0 or result is True
    )
    ensure_04: _PolicyValidator2 = lambda n, k, a, c, result: (
        c != 0 or result is True
    )
    ensure_05: _PolicyValidator2 = lambda n, k, a, c, result: (
        not 0 < c < 1 or result is True
    )
    ensure_06: _PolicyValidator2 = lambda n, k, a, c, result: (
        c != 1 or result is True
    )
    ensure_07: _PolicyValidator2 = lambda n, k, a, c, result: (
        c <= 1 or result is False
    )


_DEAL_POLICY_01: Final[DealPolicyAdmissibleEquicorrelation] = (
    DealPolicyAdmissibleEquicorrelation()
)


# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 1).
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: (k has the exact built-in integer type; and k is at
#   least 1).
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: (n has the exact built-in integer type; and k has the
#   exact built-in integer type; and n + k is at most 1000000).
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: the exact runtime type of a belongs to (Fraction,
#   int).
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: Before call: the exact runtime type of c belongs to (Fraction,
#   int).
@deal.pre(_DEAL_POLICY_01.pre_05)
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_01.post_01)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Seven disjoint correlation regions partition the exact rational domain.
# The two endpoints deliberately remain admissible, including the full
# covariance's singular negative boundary and the diagonal support at one.
# Contract: Input/output relation: (c is at least -Fraction(1, n + k - 1); or
#   result is identical to False).
@deal.ensure(_DEAL_POLICY_01.ensure_01)
# Contract: Input/output relation: if c equals -Fraction(1, n + k - 1), then
#   result is identical to True.
@deal.ensure(_DEAL_POLICY_01.ensure_02)
# Contract: Input/output relation: if c lies in (-Fraction(1, n + k - 1), 0),
#   then result is identical to True.
@deal.ensure(_DEAL_POLICY_01.ensure_03)
# Contract: Input/output relation: if c equals 0, then result is identical to
#   True.
@deal.ensure(_DEAL_POLICY_01.ensure_04)
# Contract: Input/output relation: if c lies in (0, 1), then result is
#   identical to True.
@deal.ensure(_DEAL_POLICY_01.ensure_05)
# Contract: Input/output relation: if c equals 1, then result is identical to
#   True.
@deal.ensure(_DEAL_POLICY_01.ensure_06)
# Contract: Input/output relation: (c is at most 1; or result is identical to
#   False).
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
    ):
        return False
    if type(a) not in (Fraction, int) or type(c) not in (Fraction, int):
        return False
    return c <= 1 and (n + k - 1) * c >= -1


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator3 = (
    Callable[
        [int, int, Fraction | int, Fraction | int, SequentialMoments],
        bool | str,
    ]
)


# Typed predicates for equal_initial_scores: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyEqualInitialScores(NamedTuple):
    """Immutable named validators for equal initial scores."""

    ensure_01: _PolicyValidator3 = lambda n, k, a, c, result: (
        set(result)
        == {
            'initial_count',
            'future_count',
            'total_count',
            'next_prediction',
            'inclusive_mean',
            'population_variance',
            'conditional_variance',
        }
    )
    ensure_02: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['initial_count'] == n
        and result['future_count'] == k
        and (result['total_count'] == n + k)
    )
    ensure_04: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['next_prediction'] * (1 + (n - 1) * c) == n * c * a
    )
    ensure_05: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['inclusive_mean'] * (n + k)
        == n * a + k * result['next_prediction']
    )
    ensure_06: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['inclusive_mean'] * (n + k) * (1 + (n - 1) * c)
        == n * (1 + (n + k - 1) * c) * a
    )
    ensure_07: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['population_variance'] * (n + k) == 1 + (n + k - 1) * c
    )
    ensure_08: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['conditional_variance'] * (n + k) ** 2 * (1 + (n - 1) * c)
        == k * (1 - c) * (1 + (n + k - 1) * c)
    )
    ensure_09: _PolicyValidator3 = lambda n, k, a, c, result: (
        0 <= result['conditional_variance'] <= result['population_variance']
    )
    ensure_10: _PolicyValidator3 = lambda n, k, a, c, result: (
        c != 1 or result['conditional_variance'] == 0
    )
    ensure_11: _PolicyValidator3 = lambda n, k, a, c, result: (
        c != 0 or result['next_prediction'] == 0
    )
    ensure_12: _PolicyValidator3 = lambda n, k, a, c, result: (
        result['inclusive_mean'] - a
        == Fraction(k, n + k) * (result['next_prediction'] - a)
    )


_DEAL_POLICY_02: Final[DealPolicyEqualInitialScores] = (
    DealPolicyEqualInitialScores()
)


@dataclass(frozen=True, slots=True)
class DealPolicyEqualInitialScoresCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    ensure_03: _PolicyValidator3


_DEAL_POLICY_02_COLLECTION: Final[
    DealPolicyEqualInitialScoresCollectionChecks
] = DealPolicyEqualInitialScoresCollectionChecks(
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
)


# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 1).
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: (k has the exact built-in integer type; and k is at
#   least 1).
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: (n has the exact built-in integer type; and k has the
#   exact built-in integer type; and n + k is at most 1000000).
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: the exact runtime type of a belongs to (Fraction,
#   int).
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: Before call: the exact runtime type of c belongs to (Fraction,
#   int).
@deal.pre(_DEAL_POLICY_01.pre_05)
# Contract: Before call: admissible_equicorrelation accepts the supplied
#   value(s).
@deal.pre(admissible_equicorrelation)
# Contract: Input/output relation: the set of result equals {'initial_count',
#   'future_count', 'total_count', 'next_prediction', 'inclusive_mean',
#   'population_variance', 'conditional_variance'}.
@deal.ensure(_DEAL_POLICY_02.ensure_01)
# Contract: Input/output relation: (result['initial_count'] equals n; and
#   result['future_count'] equals k; and result['total_count'] equals n + k).
@deal.ensure(_DEAL_POLICY_02.ensure_02)
# Contract: Input/output relation: for every key in ('next_prediction',
#   'inclusive_mean', 'population_variance', 'conditional_variance'), the exact
#   runtime type of result[key] is identical to Fraction.
@deal.ensure(_DEAL_POLICY_02_COLLECTION.ensure_03)
# Contract: Input/output relation: result['next_prediction'] * (1 + (n - 1) *
#   c) equals n * c * a.
@deal.ensure(_DEAL_POLICY_02.ensure_04)
# Contract: Input/output relation: result['inclusive_mean'] * (n + k) equals n
#   * a + k * result['next_prediction'].
@deal.ensure(_DEAL_POLICY_02.ensure_05)
# Contract: Input/output relation: result['inclusive_mean'] * (n + k) * (1 + (n
#   - 1) * c) equals n * (1 + (n + k - 1) * c) * a.
@deal.ensure(_DEAL_POLICY_02.ensure_06)
# Contract: Input/output relation: result['population_variance'] * (n + k)
#   equals 1 + (n + k - 1) * c.
@deal.ensure(_DEAL_POLICY_02.ensure_07)
# Contract: Input/output relation: result['conditional_variance'] * (n + k) **
#   2 * (1 + (n - 1) * c) equals k * (1 - c) * (1 + (n + k - 1) * c).
@deal.ensure(_DEAL_POLICY_02.ensure_08)
# Contract: Input/output relation: result['conditional_variance'] lies in [0,
#   result['population_variance']].
@deal.ensure(_DEAL_POLICY_02.ensure_09)
# Contract: Input/output relation: if c equals 1, then
#   result['conditional_variance'] equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_10)
# Contract: Input/output relation: if c equals 0, then
#   result['next_prediction'] equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_11)
# Contract: Input/output relation: result['inclusive_mean'] - a equals
#   Fraction(k, n + k) * (result['next_prediction'] - a).
@deal.ensure(_DEAL_POLICY_02.ensure_12)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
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

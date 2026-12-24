"""Hoeflin equicorrelation thresholds and numerical table validation.

The analytic variance, quantile conversion and canonical row checks retain
the original Deal predicates and floating-point operations. File-format
and CLI verification remain in the analysis script. Researcher/requester:
Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal
from scipy.stats import norm

from library.python.numeric import exact_python_int, finite_real

RHO = 0.60
Q = float(norm.isf(1e-6))
COUNTS = (1, 2, 3, 4, 5, 10, 100, 1000)

type _PolicyValidator2 = Callable[[float], bool | str]
type _PolicyValidator3 = Callable[[int, float, float], bool | str]


# The two numerical boundaries accept the same finite battery-size domain.
# Preserve the original order and the distinction between int and bool.
class BatterySizeDomain(NamedTuple):
    """Shared exact input-domain check for the two analytic functions."""

    valid: Callable[[object], bool] = lambda n: (
        isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 1_000_000
    )


_BATTERY_SIZE: Final[BatterySizeDomain] = BatterySizeDomain()


class DealPolicyVarianceFactor(NamedTuple):
    """Immutable numerical variance-factor obligations."""

    # Typed predicates for variance_factor: preserve the original checks and

    # call

    # signature. The annotations mirror the protected function's parameter

    # and return types; each binding is evaluated only when Deal calls it.
    check_variance_factor_pre_01: Callable[[object, float], bool | str] = (
        lambda n, rho: (
            _BATTERY_SIZE.valid(n)
            and finite_real(rho)
            and (0 <= rho <= 1)
        )
    )
    check_variance_factor_post_01: _PolicyValidator2 = lambda result: (
        finite_real(result) and 0 < result <= 1
    )
    check_variance_factor_ensure_01: _PolicyValidator3 = (
        lambda n, rho, result: math.isclose(
            n * result,
            1 + (n - 1) * rho,
            rel_tol=8e-15,
            abs_tol=1e-15,
        )
    )
    check_variance_factor_ensure_02: _PolicyValidator3 = (
        lambda n, rho, result: (
            rho != 0 or math.isclose(result, 1 / n, rel_tol=0, abs_tol=2e-15)
        )
    )
    check_variance_factor_ensure_03: _PolicyValidator3 = (
        lambda n, rho, result: (
            rho != 1 or math.isclose(result, 1, rel_tol=0, abs_tol=2e-15)
        )
    )
    check_variance_factor_ensure_04: _PolicyValidator3 = (
        lambda n, rho, result: (
            n != 1 or math.isclose(result, 1, rel_tol=0, abs_tol=2e-15)
        )
    )
    check_variance_factor_ensure_05: _PolicyValidator3 = (
        lambda n, rho, result: result + 2e-15 >= rho
    )
    check_variance_factor_ensure_06: _PolicyValidator3 = (
        lambda n, rho, result: result + 2e-15 >= 1 / n
    )
    check_variance_factor_ensure_07: _PolicyValidator3 = (
        lambda n, rho, result: result >= (1 - rho) / n
    )
    check_variance_factor_ensure_08: _PolicyValidator3 = (
        lambda n, rho, result: result <= rho + 1 / n
    )
    check_variance_factor_ensure_09: _PolicyValidator3 = (
        lambda n, rho, result: math.isclose(
            result,
            (rho * (n - 1) + 1) / n,
            rel_tol=2e-14,
            abs_tol=2e-15,
        )
    )
    check_variance_factor_ensure_10: _PolicyValidator3 = (
        lambda n, rho, result: math.isclose(
            result,
            (1 - rho) / n + rho,
            rel_tol=0,
            abs_tol=2e-15,
        )
    )
    check_variance_factor_ensure_11: _PolicyValidator3 = (
        lambda n, rho, result: math.isclose(
            result - rho,
            (1 - rho) / n,
            rel_tol=2e-12,
            abs_tol=2e-15,
        )
    )


_DEAL_POLICY_01: Final[DealPolicyVarianceFactor] = DealPolicyVarianceFactor()


# Contract: Before call: (n is an instance of int; and n is not an instance of
#   bool; and n lies in [1, 1000000]; and rho is finite and real-valued; and
#   rho lies in [0, 1]).
@deal.pre(_DEAL_POLICY_01.check_variance_factor_pre_01)
# Contract: On return: (result is finite and real-valued; and result lies in
#   (0, 1]).
@deal.post(_DEAL_POLICY_01.check_variance_factor_post_01)
# Contract: Input/output relation: n * result agrees numerically with 1 + (n -
#   1) * rho (rel_tol=8e-15, abs_tol=1e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_01)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# Independently specify no correlation, perfect correlation, singleton basis,
# and the two lower variance bounds implied by the equicorrelation model.
# Contract: Input/output relation: if rho equals 0, then result agrees
#   numerically with 1 / n (rel_tol=0, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_02)
# Contract: Input/output relation: if rho equals 1, then result agrees
#   numerically with 1 (rel_tol=0, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_03)
# Contract: Input/output relation: if n equals 1, then result agrees
#   numerically with 1 (rel_tol=0, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_04)
# Contract: Input/output relation: result + 2e-15 is at least rho.
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_05)
# Contract: Input/output relation: result + 2e-15 is at least 1 / n.
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_06)
# Independent algebraic, extremal-domain and table-integrity laws.
# Contract: Input/output relation: result is at least (1 - rho) / n.
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_07)
# Contract: Input/output relation: result is at most rho + 1 / n.
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_08)
# Contract: Input/output relation: result agrees numerically with (rho * (n -
#   1) + 1) / n (rel_tol=2e-14, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_09)
# Contract: Input/output relation: result agrees numerically with (1 - rho) / n
#   + rho (rel_tol=0, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_10)
# Contract: Input/output relation: result - rho agrees numerically with (1 -
#   rho) / n (rel_tol=2e-12, abs_tol=2e-15).
@deal.ensure(_DEAL_POLICY_01.check_variance_factor_ensure_11)
def variance_factor(n: int, rho: float) -> float:
    """Compute equally weighted mean variance for nonnegative correlation.

    Variance of an equally weighted mean for the
    nonnegative-correlation model.
    """
    return rho + (1 - rho) / n


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator4 = Callable[[int, float, float, float], bool | str]


# Typed predicates for mean_threshold: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyMeanThreshold(NamedTuple):
    """Immutable named validators for mean threshold."""

    pre_01: Callable[[object, float, float], bool | str] = (
        lambda n, rho, quantile: (
            _BATTERY_SIZE.valid(n)
            and finite_real(rho)
            and (0 <= rho <= 1)
            and finite_real(quantile)
            and (0 <= quantile <= 10)
        )
    )
    post_01: _PolicyValidator2 = lambda result: (
        finite_real(result) and result >= 0
    )
    ensure_01: _PolicyValidator4 = lambda n, rho, quantile, result: (
        result <= quantile
    )
    ensure_02: _PolicyValidator4 = lambda n, rho, quantile, result: (
        quantile != 0 or result == 0
    )
    ensure_03: _PolicyValidator4 = lambda n, rho, quantile, result: (
        n != 1 or math.isclose(result, quantile, rel_tol=0, abs_tol=2e-14)
    )
    ensure_04: _PolicyValidator4 = lambda n, rho, quantile, result: (
        rho != 1 or math.isclose(result, quantile, rel_tol=0, abs_tol=2e-14)
    )
    ensure_05: _PolicyValidator4 = lambda n, rho, quantile, result: (
        rho != 0
        or math.isclose(
            result,
            quantile / math.sqrt(n),
            rel_tol=5e-15,
            abs_tol=2e-14,
        )
    )
    ensure_06: _PolicyValidator4 = lambda n, rho, quantile, result: (
        result + 2e-14 >= quantile / math.sqrt(n)
    )
    ensure_07: _PolicyValidator4 = lambda n, rho, quantile, result: (
        result + 2e-14 >= quantile * math.sqrt(rho)
    )
    ensure_08: _PolicyValidator4 = lambda n, rho, quantile, result: (
        math.isclose(
            result**2,
            quantile**2 * variance_factor(n, rho),
            rel_tol=2e-13,
            abs_tol=1e-12,
        )
    )
    ensure_09: _PolicyValidator4 = lambda n, rho, quantile, result: (
        result <= quantile + 2e-14
    )
    ensure_10: _PolicyValidator4 = lambda n, rho, quantile, result: (
        quantile == 0 or 0 <= result / quantile <= 1 + 1e-13
    )
    ensure_11: _PolicyValidator4 = lambda n, rho, quantile, result: (
        math.isclose(
            result,
            quantile * math.sqrt((1 + (n - 1) * rho) / n),
            rel_tol=2e-13,
            abs_tol=2e-13,
        )
    )


_DEAL_POLICY_02: Final[DealPolicyMeanThreshold] = DealPolicyMeanThreshold()


# Contract: Before call: (n is an instance of int; and n is not an instance of
#   bool; and n lies in [1, 1000000]; and rho is finite and real-valued; and
#   rho lies in [0, 1]; and quantile is finite and real-valued; and quantile
#   lies in [0, 10]).
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: On return: (result is finite and real-valued; and result is at
#   least 0).
@deal.post(_DEAL_POLICY_02.post_01)
# Contract: Input/output relation: result is at most quantile.
@deal.ensure(_DEAL_POLICY_02.ensure_01)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# The component threshold must reduce correctly at zero, singleton, perfect
# and zero correlation, and never undershoot the independent-score bound.
# Contract: Input/output relation: if quantile equals 0, then result equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_02)
# Contract: Input/output relation: if n equals 1, then result agrees
#   numerically with quantile (rel_tol=0, abs_tol=2e-14).
@deal.ensure(_DEAL_POLICY_02.ensure_03)
# Contract: Input/output relation: if rho equals 1, then result agrees
#   numerically with quantile (rel_tol=0, abs_tol=2e-14).
@deal.ensure(_DEAL_POLICY_02.ensure_04)
# Contract: Input/output relation: if rho equals 0, then result agrees
#   numerically with quantile / math.sqrt(n) (rel_tol=5e-15, abs_tol=2e-14).
@deal.ensure(_DEAL_POLICY_02.ensure_05)
# Contract: Input/output relation: result + 2e-14 is at least quantile /
#   math.sqrt(n).
@deal.ensure(_DEAL_POLICY_02.ensure_06)
# Independent algebraic, extremal-domain and table-integrity laws.
# Contract: Input/output relation: result + 2e-14 is at least quantile *
#   math.sqrt(rho).
@deal.ensure(_DEAL_POLICY_02.ensure_07)
# Contract: Input/output relation: result ** 2 agrees numerically with quantile
#   ** 2 * variance_factor(n, rho) (rel_tol=2e-13, abs_tol=1e-12).
@deal.ensure(_DEAL_POLICY_02.ensure_08)
# Contract: Input/output relation: result is at most quantile + 2e-14.
@deal.ensure(_DEAL_POLICY_02.ensure_09)
# Contract: Input/output relation: if quantile differs from 0, then result /
#   quantile lies in [0, 1 + 1e-13].
@deal.ensure(_DEAL_POLICY_02.ensure_10)
# Contract: Input/output relation: result agrees numerically with quantile *
#   math.sqrt((1 + (n - 1) * rho) / n) (rel_tol=2e-13, abs_tol=2e-13).
@deal.ensure(_DEAL_POLICY_02.ensure_11)
def mean_threshold(n: int, rho: float, quantile: float) -> float:
    """Convert a positive composite quantile to a required component mean."""
    return quantile * math.sqrt(variance_factor(n, rho))


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator5 = Callable[[float, float], bool | str]
type _PolicyValidator6 = Callable[[float, float, float], bool | str]


# Typed predicates for _positive_ratio: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPositiveRatio(NamedTuple):
    """Immutable named validators for positive ratio."""

    pre_01: _PolicyValidator5 = lambda numerator, denominator: finite_real(
        numerator,
    )
    pre_02: _PolicyValidator5 = lambda numerator, denominator: (
        abs(numerator) <= 1e100
        and finite_real(denominator)
        and (1e-100 <= denominator <= 1e100)
    )
    ensure_01: _PolicyValidator6 = lambda numerator, denominator, result: (
        numerator != 0 or result == 0
    )
    ensure_02: _PolicyValidator6 = lambda numerator, denominator, result: (
        denominator != 1 or result == numerator
    )
    ensure_03: _PolicyValidator6 = lambda numerator, denominator, result: (
        numerator <= 0 or result >= 0
    )
    ensure_04: _PolicyValidator6 = lambda numerator, denominator, result: (
        numerator >= 0 or result <= 0
    )
    ensure_05: _PolicyValidator6 = lambda numerator, denominator, result: (
        math.isclose(
            result * denominator,
            numerator,
            rel_tol=8e-15,
            abs_tol=1e-15,
        )
    )
    ensure_06: _PolicyValidator6 = lambda numerator, denominator, result: (
        -1e201 <= result <= 1e201
    )
    ensure_07: _PolicyValidator6 = lambda numerator, denominator, result: (
        math.isclose(
            abs(result) * denominator,
            abs(numerator),
            rel_tol=1e-12,
            abs_tol=1e-15,
        )
    )
    ensure_08: _PolicyValidator6 = lambda numerator, denominator, result: (
        result == 0 or math.copysign(1, result) == math.copysign(1, numerator)
    )
    ensure_09: _PolicyValidator6 = lambda numerator, denominator, result: (
        math.isclose(
            result,
            numerator / denominator,
            rel_tol=0,
            abs_tol=0,
        )
    )
    ensure_10: _PolicyValidator6 = lambda numerator, denominator, result: (
        denominator <= 1 or abs(result) <= abs(numerator) + 1e-12
    )


_DEAL_POLICY_03: Final[DealPolicyPositiveRatio] = DealPolicyPositiveRatio()


# Contract: Before call: numerator is finite and real-valued.
@deal.pre(_DEAL_POLICY_03.pre_01)
# Contract: Before call: (the absolute value of numerator is at most 1e+100;
#   and denominator is finite and real-valued; and denominator lies in [1e-100,
#   1e+100]).
@deal.pre(_DEAL_POLICY_03.pre_02)
# Contract: On return: the result is finite and real-valued.
@deal.post(finite_real)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# Check exact zero and unit denominators, quotient sign preservation
# and numerical recovery of the numerator on the declared finite domain.
# Contract: Input/output relation: if numerator equals 0, then result equals 0.
@deal.ensure(_DEAL_POLICY_03.ensure_01)
# Contract: Input/output relation: if denominator equals 1, then result equals
#   numerator.
@deal.ensure(_DEAL_POLICY_03.ensure_02)
# Contract: Input/output relation: (numerator is at most 0; or result is at
#   least 0).
@deal.ensure(_DEAL_POLICY_03.ensure_03)
# Contract: Input/output relation: (numerator is at least 0; or result is at
#   most 0).
@deal.ensure(_DEAL_POLICY_03.ensure_04)
# Contract: Input/output relation: result * denominator agrees numerically with
#   numerator (rel_tol=8e-15, abs_tol=1e-15).
@deal.ensure(_DEAL_POLICY_03.ensure_05)
# Independent algebraic, extremal-domain and table-integrity laws.
# Contract: Input/output relation: result lies in [-1e+201, 1e+201].
@deal.ensure(_DEAL_POLICY_03.ensure_06)
# Contract: Input/output relation: abs(result) * denominator agrees numerically
#   with the absolute value of numerator (rel_tol=1e-12, abs_tol=1e-15).
@deal.ensure(_DEAL_POLICY_03.ensure_07)
# Contract: Input/output relation: if result differs from 0, then
#   math.copysign(1, result) equals math.copysign(1, numerator).
@deal.ensure(_DEAL_POLICY_03.ensure_08)
# Contract: Input/output relation: result agrees numerically with numerator /
#   denominator (rel_tol=0, abs_tol=0).
@deal.ensure(_DEAL_POLICY_03.ensure_09)
# Contract: Input/output relation: (denominator is at most 1; or the absolute
#   value of result is at most abs(numerator) + 1e-12).
@deal.ensure(_DEAL_POLICY_03.ensure_10)
def positive_ratio(numerator: float, denominator: float) -> float:
    """A finite scalar quotient on the documented numerical working range."""
    return numerator / denominator


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[object], bool | str]
type _PolicyValidator8 = Callable[[object, bool], bool | str]


# Typed predicates for valid_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyValidRows(NamedTuple):
    """Immutable named validators for valid rows."""

    post_01: _PolicyValidator7 = lambda result: isinstance(result, bool)
    # After a concrete list/tuple guard, the read-only sequence contains

    # arbitrary objects. Shape, label and finite-real obligations are

    # unchanged.
    ensure_01: _PolicyValidator8 = lambda rows, result: (
        not result
        or (
            isinstance(rows, (list, tuple))
            and len(cast(Sequence[object], rows)) == len(COUNTS) + 1
        )
    )
    ensure_03: _PolicyValidator8 = lambda rows, result: (
        not result or isinstance(rows, (list, tuple))
    )


_DEAL_POLICY_04: Final[DealPolicyValidRows] = DealPolicyValidRows()


@dataclass(frozen=True, slots=True)
class DealPolicyValidRowsInventory:
    """Typed inventory predicates."""

    ensure_02: _PolicyValidator8
    ensure_04: _PolicyValidator8
    ensure_08: _PolicyValidator8
    ensure_09: _PolicyValidator8
    ensure_10: _PolicyValidator8


_DEAL_POLICY_04_INVENTORY: Final[DealPolicyValidRowsInventory] = (
    DealPolicyValidRowsInventory(
        ensure_02=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (list, tuple))
                            and len(cast(Sequence[object], row)) == 3
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                    and (
                        [
                            cast(Sequence[object], row)[0]
                            for row in cast(Sequence[object], rows)
                        ]
                        == [str(n) for n in COUNTS] + ['infinity']
                    )
                )
            )
        ),
        ensure_04=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_08=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and bool(cast(Sequence[object], rows))
                    and isinstance(
                        (row := cast(Sequence[object], rows)[0]),
                        (tuple, list),
                    )
                    and (len(cast(Sequence[object], row)) == 3)
                    and (cast(Sequence[object], row)[0] == str(COUNTS[0]))
                )
            )
        ),
        ensure_09=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and bool(cast(Sequence[object], rows))
                    and isinstance(
                        (row := cast(Sequence[object], rows)[-1]),
                        (tuple, list),
                    )
                    and (len(cast(Sequence[object], row)) == 3)
                    and (cast(Sequence[object], row)[0] == 'infinity')
                )
            )
        ),
        ensure_10=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and isinstance(cast(Sequence[object], row)[0], str)
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                    and (
                        len(
                            {
                                cast(Sequence[object], row)[0]
                                for row in cast(Sequence[object], rows)
                            },
                        )
                        == len(cast(Sequence[object], rows))
                    )
                )
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidRowsScores:
    """Typed scores predicates."""

    ensure_05: _PolicyValidator8
    ensure_06: _PolicyValidator8
    ensure_07: _PolicyValidator8
    ensure_11: _PolicyValidator8
    ensure_12: _PolicyValidator8


_DEAL_POLICY_04_SCORES: Final[DealPolicyValidRowsScores] = (
    DealPolicyValidRowsScores(
        ensure_05=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and finite_real(cast(Sequence[object], row)[1])
                            and finite_real(cast(Sequence[object], row)[2])
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_06=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and finite_real(
                                (z := cast(Sequence[object], row)[1]),
                            )
                            and (z >= 0)
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_07=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and finite_real(
                                (z := cast(Sequence[object], row)[1]),
                            )
                            and finite_real(
                                (score := cast(Sequence[object], row)[2]),
                            )
                            and math.isclose(
                                score,
                                100 + 16 * z,
                                rel_tol=0,
                                abs_tol=1e-12,
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_11=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and finite_real(
                                (score := cast(Sequence[object], row)[2]),
                            )
                            and (score >= 100)
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_12=(
            lambda rows, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, (tuple, list))
                            and len(cast(Sequence[object], row)) == 3
                            and finite_real(
                                (z := cast(Sequence[object], row)[1]),
                            )
                            and finite_real(
                                (score := cast(Sequence[object], row)[2]),
                            )
                            and (score >= 16 * z)
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
    )
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_04.post_01)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# Every implication narrows its own arbitrary object before inspecting it.
# A false result still accepts malformed inputs; a true result must satisfy
# the same individual schema and arithmetic obligations as before.
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and the number of items in rows equals
#   len(COUNTS) + 1).
@deal.ensure(_DEAL_POLICY_04.ensure_01)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (list, tuple); and the number of items in row equals 3); and
#   [cast(Sequence[object], row)[0] for row in cast(Sequence[object], rows)]
#   equals [str(n) for n in COUNTS] + ['infinity']).
@deal.ensure(_DEAL_POLICY_04_INVENTORY.ensure_02)
# Contract: Input/output relation: if result is truthy, then rows is an
#   instance of (list, tuple).
@deal.ensure(_DEAL_POLICY_04.ensure_03)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3)).
@deal.ensure(_DEAL_POLICY_04_INVENTORY.ensure_04)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and
#   cast(Sequence[object], row)[1] is finite and real-valued; and
#   cast(Sequence[object], row)[2] is finite and real-valued)).
@deal.ensure(_DEAL_POLICY_04_SCORES.ensure_05)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and (z :=
#   cast(Sequence[object], row)[1]) is finite and real-valued; and z is at
#   least 0)).
@deal.ensure(_DEAL_POLICY_04_SCORES.ensure_06)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and (z :=
#   cast(Sequence[object], row)[1]) is finite and real-valued; and (score :=
#   cast(Sequence[object], row)[2]) is finite and real-valued; and score agrees
#   numerically with 100 + 16 * z (rel_tol=0, abs_tol=1e-12))).
@deal.ensure(_DEAL_POLICY_04_SCORES.ensure_07)
# Retain independent endpoint, uniqueness, and affine-scale assertions.
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and rows is truthy (nonempty or nonzero); and
#   (row := cast(Sequence[object], rows)[0]) is an instance of (tuple, list);
#   and the number of items in row equals 3; and cast(Sequence[object], row)[0]
#   equals the string form of COUNTS[0]).
@deal.ensure(_DEAL_POLICY_04_INVENTORY.ensure_08)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and rows is truthy (nonempty or nonzero); and
#   (row := cast(Sequence[object], rows)[-1]) is an instance of (tuple, list);
#   and the number of items in row equals 3; and cast(Sequence[object], row)[0]
#   equals 'infinity').
@deal.ensure(_DEAL_POLICY_04_INVENTORY.ensure_09)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and
#   cast(Sequence[object], row)[0] is an instance of str); and the number of
#   items in {cast(Sequence[object], row)[0] for row in cast(Sequence[object],
#   rows)} equals the number of items in rows).
@deal.ensure(_DEAL_POLICY_04_INVENTORY.ensure_10)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and (score :=
#   cast(Sequence[object], row)[2]) is finite and real-valued; and score is at
#   least 100)).
@deal.ensure(_DEAL_POLICY_04_SCORES.ensure_11)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of (tuple, list); and the number of items in row equals 3; and (z :=
#   cast(Sequence[object], row)[1]) is finite and real-valued; and (score :=
#   cast(Sequence[object], row)[2]) is finite and real-valued; and score is at
#   least 16 * z)).
@deal.ensure(_DEAL_POLICY_04_SCORES.ensure_12)
def valid_rows(rows: object) -> bool:
    """Validate Hoeflin reference-table structure and numerical domain.

    Validate the complete Hoeflin reference-table schema and
    numerical domain.

    Require exactly the maintained composite-size rows plus the limiting case.
    Reject malformed columns, nonfinite values, and inconsistent model
    labels before publication.
    """
    if not isinstance(rows, (list, tuple)):
        return False
    # A checked list/tuple is a read-only sequence of arbitrary objects.
    # Its elements still need independent row and numerical validation.
    values = cast(Sequence[object], rows)
    if len(values) != len(COUNTS) + 1:
        return False
    for row, label in zip(
        values, [str(n) for n in COUNTS] + ['infinity'], strict=True,
    ):
        if not isinstance(row, (list, tuple)):
            return False
        cells = cast(Sequence[object], row)
        if len(cells) != 3 or cells[0] != label:
            return False
        z, score = cells[1], cells[2]
        if (
            not finite_real(z) or not finite_real(score) or z < 0
            or not math.isclose(score, 100 + 16 * z, rel_tol=0, abs_tol=1e-12)
        ):
            return False
    return True


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator9 = Callable[[list[tuple[str, float, float]]], bool | str]


# Typed predicates for thresholds: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyThresholds(NamedTuple):
    """Immutable named validators for thresholds callable boundaries."""

    post_01: _PolicyValidator7 = lambda result: isinstance(result, list)
    post_02: _PolicyValidator9 = lambda result: (
        not result or len(result) == len(COUNTS) + 1
    )
    post_06: _PolicyValidator9 = lambda result: (
        not result
        or abs(result[-1][1] - Q * math.sqrt(RHO))
        <= max(1e-14, 2e-14 * max(abs(result[-1][1]), abs(Q * math.sqrt(RHO))))
    )
    post_10: _PolicyValidator9 = lambda result: (
        not result
        or abs(result[0][1] - Q)
        <= max(1e-12, 1e-12 * max(abs(result[0][1]), abs(Q)))
    )
    post_11: _PolicyValidator9 = lambda result: (
        not result or result[-1][2] == 100 + 16 * result[-1][1]
    )


_DEAL_POLICY_05: Final[DealPolicyThresholds] = DealPolicyThresholds()


@dataclass(frozen=True, slots=True)
class DealPolicyThresholdsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_03: _PolicyValidator9
    post_04: _PolicyValidator9
    post_05: _PolicyValidator9
    post_07: _PolicyValidator9
    post_08: _PolicyValidator9
    post_09: _PolicyValidator9


_DEAL_POLICY_05_COLLECTION: Final[DealPolicyThresholdsCollectionChecks] = (
    DealPolicyThresholdsCollectionChecks(
        # Runtime class checks widen the inspected value to object; no schema
        # or narrower type is asserted, and Deal still evaluates isinstance.
        post_03=(
            lambda result: all(
                (
                    isinstance(cast(object, row), tuple) and len(row) == 3
                    for row in result
                ),
            )
        ),
        post_04=(
            lambda result: all(0 <= row[1] <= Q + 2e-14 for row in result)
        ),
        post_05=(
            lambda result: all(
                (abs(row[2] - (100 + 16 * row[1])) <= 1e-12 for row in result),
            )
        ),
        post_07=(
            lambda result: (
                not result
                or [row[0] for row in result]
                == [str(n) for n in COUNTS] + ['infinity']
            )
        ),
        post_08=(
            lambda result: all(
                (
                    result[i][1] + 1e-14 >= result[i + 1][1]
                    for i in range(len(result) - 1)
                ),
            )
        ),
        post_09=(
            lambda result: all(
                (
                    result[i][2] + 1e-12 >= result[i + 1][2]
                    for i in range(len(result) - 1)
                ),
            )
        ),
    )
)


# Contract: On return: result is an instance of list.
@deal.post(_DEAL_POLICY_05.post_01)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Before call: (COUNTS is truthy (nonempty or nonzero); and the
#   number of items in COUNTS equals the number of items in the set of COUNTS;
#   and for every n in COUNTS, (n has the exact built-in integer type; and n
#   lies in [1, 1000000])).
@deal.pre(
    lambda: bool(COUNTS)
    and len(COUNTS) == len(set(COUNTS))
    and all(exact_python_int(n) and 1 <= n <= 1_000_000 for n in COUNTS),
)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]; and Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(
    lambda: finite_real(RHO)
    and 0 <= RHO <= 1
    and finite_real(Q)
    and 0 < Q <= 10,
)
# Every threshold-table entry preserves the expected label, independent
# positive-scale bounds and exact IQ = 100 + 16 z conversion.
# Contract: On return: if result is truthy, then the number of items in result
#   equals len(COUNTS) + 1.
@deal.post(_DEAL_POLICY_05.post_02)
# Contract: On return: for every row in result, (row is an instance of tuple;
#   and the number of items in row equals 3).
@deal.post(_DEAL_POLICY_05_COLLECTION.post_03)
# Contract: On return: for every row in result, row[1] lies in [0, Q + 2e-14].
@deal.post(_DEAL_POLICY_05_COLLECTION.post_04)
# Contract: On return: for every row in result, the absolute value of row[2] -
#   (100 + 16 * row[1]) is at most 1e-12.
@deal.post(_DEAL_POLICY_05_COLLECTION.post_05)
# The nonnegative power is equivalent to sqrt(RHO) at the guarded
# covariance-domain boundary; it avoids a Deal 4.24.6 AST compiler bug.
# Contract: On return: if result is truthy, then the absolute value of
#   result[-1][1] - Q * math.sqrt(RHO) is at most max(1e-14, 2e-14 *
#   max(abs(result[-1][1]), abs(Q * math.sqrt(RHO)))).
@deal.post(_DEAL_POLICY_05.post_06)
# Independent algebraic, extremal-domain and table-integrity laws.
# Contract: On return: if result is truthy, then [row[0] for row in result]
#   equals [str(n) for n in COUNTS] + ['infinity'].
@deal.post(_DEAL_POLICY_05_COLLECTION.post_07)
# Contract: On return: for every i in range(len(result) - 1), result[i][1] +
#   1e-14 is at least result[i + 1][1].
@deal.post(_DEAL_POLICY_05_COLLECTION.post_08)
# Contract: On return: for every i in range(len(result) - 1), result[i][2] +
#   1e-12 is at least result[i + 1][2].
@deal.post(_DEAL_POLICY_05_COLLECTION.post_09)
# Contract: On return: if result is truthy, then the absolute value of
#   result[0][1] - Q is at most max(1e-12, 1e-12 * max(abs(result[0][1]),
#   abs(Q))).
@deal.post(_DEAL_POLICY_05.post_10)
# Contract: On return: if result is truthy, then result[-1][2] equals 100 + 16
#   * result[-1][1].
@deal.post(_DEAL_POLICY_05.post_11)
def thresholds() -> list[tuple[str, float, float]]:
    """Calculate each finite-composite threshold and the infinite-size limit.

    Reuse the shared Gaussian variance factor for the chosen correlation
    and tail quantile.
    Return labeled standardized and IQ-scale cutoffs without Monte Carlo
    approximation.
    """
    rows: list[tuple[str, float, float]] = []
    for n in COUNTS:
        z = mean_threshold(n, RHO, Q)
        rows.append((str(n), z, 100 + 16 * z))
    z_limit = Q * math.sqrt(RHO)
    rows.append(('infinity', z_limit, 100 + 16 * z_limit))
    # Reuse the writer's contracted predicate at the computation boundary
    # as well, including when runtime Deal checking is disabled.
    if not valid_rows(rows):
        raise ValueError(
            'Computed threshold table violates its expected schema',
        )
    return rows

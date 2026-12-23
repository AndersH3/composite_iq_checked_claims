"""Positive control: contracted division retains the exact original \
operation."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import deal


# Typed predicates for positive_ratio; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyPositiveRatio:
    """Retain every typed positive-ratio domain and arithmetic check."""

    pre_01: Callable[[float, float], bool | str]
    post_02: Callable[[float], bool | str]
    ensure_03: Callable[[float, float, float], bool | str]
    ensure_06: Callable[[float, float, float], bool | str]
    ensure_07: Callable[[float, float, float], bool | str]
    ensure_08: Callable[[float, float, float], bool | str]
    ensure_09: Callable[[float, float, float], bool | str]
    post_10: Callable[[float], bool | str]
    ensure_11: Callable[[float, float, float], bool | str]
    ensure_12: Callable[[float, float, float], bool | str]
    ensure_13: Callable[[float, float, float], bool | str]
    ensure_14: Callable[[float, float, float], bool | str]
    ensure_15: Callable[[float, float, float], bool | str]


_DEAL_POLICY_RATIO: Final[DealPolicyPositiveRatio] = DealPolicyPositiveRatio(
    pre_01=lambda numerator, denominator: isinstance(numerator, float)
    and isinstance(denominator, float)
    and (0.0 <= numerator <= 1.0)
    and (1.0 <= denominator <= 2.0),
    post_02=lambda result: isinstance(result, float) and 0.0 <= result <= 1.0,
    ensure_03=lambda numerator, denominator, result: result <= numerator,
    ensure_06=lambda numerator, denominator, result: numerator != 0.0
    or result == 0.0,
    ensure_07=lambda numerator, denominator, result: numerator <= 0.0
    or result > 0.0,
    ensure_08=lambda numerator, denominator, result: denominator != 1.0
    or result == numerator,
    ensure_09=lambda numerator, denominator, result: denominator <= 1.0
    or numerator <= 0.0
    or result < numerator,
    post_10=lambda result: result == result,
    ensure_11=lambda numerator, denominator, result: math.isclose(
        result * denominator, numerator, rel_tol=1e-12, abs_tol=1e-15,
    ),
    ensure_12=lambda numerator, denominator, result: result >= 0,
    ensure_13=lambda numerator, denominator, result: result
    == numerator / denominator,
    ensure_14=lambda numerator, denominator, result: (numerator == denominator)
    == (result == 1),
    ensure_15=lambda numerator, denominator, result: numerator != 1
    or result >= 0.5,
)


# Contract: Before call: (numerator is an instance of float; and denominator is
#   an instance of float; and numerator lies in [0.0, 1.0]; and denominator
#   lies in [1.0, 2.0]).
@deal.pre(_DEAL_POLICY_RATIO.pre_01)
# Contract: On return: (result is an instance of float; and result lies in
#   [0.0, 1.0]).
@deal.post(_DEAL_POLICY_RATIO.post_02)
# Contract: Input/output relation: result is at most numerator.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_03)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Independently check zero propagation, positivity, the identity divisor,
# strictly shrinking a positive numerator for a larger divisor, and NaNs.
# Do not introduce any unchecked division inside the contracts themselves.
# Contract: Input/output relation: if numerator equals 0.0, then result equals
#   0.0.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_06)
# Contract: Input/output relation: (numerator is at most 0.0; or result is
#   greater than 0.0).
@deal.ensure(_DEAL_POLICY_RATIO.ensure_07)
# Contract: Input/output relation: if denominator equals 1.0, then result
#   equals numerator.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_08)
# Contract: Input/output relation: (denominator is at most 1.0; or numerator is
#   at most 0.0; or result is less than numerator).
@deal.ensure(_DEAL_POLICY_RATIO.ensure_09)
# Contract: On return: result equals result.
@deal.post(_DEAL_POLICY_RATIO.post_10)
# Deliberate control semantics and numerical boundary properties.
# Contract: Input/output relation: result * denominator agrees numerically with
#   numerator (rel_tol=1e-12, abs_tol=1e-15).
@deal.ensure(_DEAL_POLICY_RATIO.ensure_11)
# Contract: Input/output relation: result is at least 0.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_12)
# Contract: Input/output relation: result equals numerator / denominator.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_13)
# Contract: Input/output relation: numerator == denominator equals result == 1.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_14)
# Contract: Input/output relation: if numerator equals 1, then result is at
#   least 0.5.
@deal.ensure(_DEAL_POLICY_RATIO.ensure_15)
def positive_ratio(numerator: float, denominator: float) -> float:
    (
        'Divide finite real inputs only when the denominator is strictly posit'
        'ive.\n'
        '    \n'
        '    Preserve the exact quotient; the precondition, not a changed calc'
        'ulation, prevents zero division.\n'
        '    This is the positive static-lint control for the validated numeri'
        'c domain.\n'
        '    '
    )
    return numerator / denominator


# Typed predicates for safe_half; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicySafeHalf:
    """Retain every typed safe-half arithmetic and return check."""

    post_01: Callable[[float], bool | str]
    post_02: Callable[[float], bool | str]
    post_03: Callable[[float], bool | str]
    post_06: Callable[[float], bool | str]
    post_07: Callable[[float], bool | str]
    post_08: Callable[[float], bool | str]
    post_09: Callable[[float], bool | str]
    post_10: Callable[[float], bool | str]
    post_11: Callable[[float], bool | str]
    post_12: Callable[[float], bool | str]
    post_13: Callable[[float], bool | str]
    post_14: Callable[[float], bool | str]
    post_15: Callable[[float], bool | str]


_DEAL_POLICY_HALF: Final[DealPolicySafeHalf] = DealPolicySafeHalf(
    post_01=lambda result: result == 0.5,
    post_02=lambda result: isinstance(result, float),
    post_03=lambda result: 0.0 < result < 1.0,
    post_06=lambda result: result + 0.25 == 0.75,
    post_07=lambda result: result > 0,
    post_08=lambda result: result < 1,
    post_09=lambda result: result * 2 == 1,
    post_10=lambda result: 1 / result == 2,
    post_11=lambda result: result.as_integer_ratio() == (1, 2),
    post_12=lambda result: result.hex() == '0x1.0000000000000p-1',
    post_13=lambda result: 0 < result <= 0.5,
    post_14=lambda result: float.fromhex(result.hex()) == result,
    post_15=lambda result: result == positive_ratio(1.0, 2.0),
)


# Contract: On return: result equals 0.5.
@deal.post(_DEAL_POLICY_HALF.post_01)
# Contract: On return: result is an instance of float.
@deal.post(_DEAL_POLICY_HALF.post_02)
# Contract: On return: result lies in (0.0, 1.0).
@deal.post(_DEAL_POLICY_HALF.post_03)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Deliberate control semantics and numerical boundary properties.
# Contract: On return: result + 0.25 equals 0.75.
@deal.post(_DEAL_POLICY_HALF.post_06)
# Contract: On return: result is greater than 0.
@deal.post(_DEAL_POLICY_HALF.post_07)
# Contract: On return: result is less than 1.
@deal.post(_DEAL_POLICY_HALF.post_08)
# Contract: On return: result * 2 equals 1.
@deal.post(_DEAL_POLICY_HALF.post_09)
# Contract: On return: 1 / result equals 2.
@deal.post(_DEAL_POLICY_HALF.post_10)
# Contract: On return: result.as_integer_ratio() equals (1, 2).
@deal.post(_DEAL_POLICY_HALF.post_11)
# Contract: On return: result.hex() equals '0x1.0000000000000p-1'.
@deal.post(_DEAL_POLICY_HALF.post_12)
# Contract: On return: result lies in (0, 0.5].
@deal.post(_DEAL_POLICY_HALF.post_13)
# Contract: On return: float.fromhex(result.hex()) equals result.
@deal.post(_DEAL_POLICY_HALF.post_14)
# Contract: On return: result equals positive_ratio(1.0, 2.0).
@deal.post(_DEAL_POLICY_HALF.post_15)
def safe_half() -> float:
    (
        'Exercise the contracted positive quotient on an exact unit example.\n'
        '    \n'
        '    The result must remain one half and retain the same division expr'
        'ession.\n'
        '    Provide a known-safe counterpart to the deliberately broken lint '
        'fixture.\n'
        '    '
    )
    return positive_ratio(1.0, 2.0)

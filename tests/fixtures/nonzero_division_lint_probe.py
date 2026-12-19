"""Positive control: contracted division retains the exact original \
operation."""

from collections.abc import Callable
from typing import Final
import deal
import math


# Typed predicates for positive_ratio; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_positive_ratio_pre_01: Final[
    Callable[[float, float], bool | str]
] = (
    lambda numerator, denominator: isinstance(numerator, float)
    and isinstance(denominator, float)
    and 0.0 <= numerator <= 1.0
    and 1.0 <= denominator <= 2.0
)

_r72_check_positive_ratio_post_02: Final[Callable[[float], bool | str]] = (
    lambda result: isinstance(result, float) and 0.0 <= result <= 1.0
)

_r72_check_positive_ratio_ensure_03: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: result <= numerator)

_r72_check_positive_ratio_ensure_06: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator != 0.0 or result == 0.0)

_r72_check_positive_ratio_ensure_07: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator <= 0.0 or result > 0.0)

_r72_check_positive_ratio_ensure_08: Final[
    Callable[[float, float, float], bool | str]
] = (
    lambda numerator, denominator, result: denominator != 1.0
    or result == numerator
)

_r72_check_positive_ratio_ensure_09: Final[
    Callable[[float, float, float], bool | str]
] = (
    lambda numerator, denominator, result: denominator <= 1.0
    or numerator <= 0.0
    or result < numerator
)

_r72_check_positive_ratio_post_10: Final[Callable[[float], bool | str]] = (
    lambda result: result == result
)

_r72_check_positive_ratio_ensure_11: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: math.isclose(
    result * denominator, numerator, rel_tol=1e-12, abs_tol=1e-15,
)

_r72_check_positive_ratio_ensure_12: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: result >= 0)

_r72_check_positive_ratio_ensure_13: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: result == numerator / denominator)

_r72_check_positive_ratio_ensure_14: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: (numerator == denominator) == (
    result == 1
)

_r72_check_positive_ratio_ensure_15: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator != 1 or result >= 0.5)


@deal.pre(_r72_check_positive_ratio_pre_01)
@deal.post(_r72_check_positive_ratio_post_02)
@deal.ensure(_r72_check_positive_ratio_ensure_03)
@deal.raises()
@deal.has()
# Independently check zero propagation, positivity, the identity divisor,
# strictly shrinking a positive numerator for a larger divisor, and NaNs.
# Do not introduce any unchecked division inside the contracts themselves.
@deal.ensure(_r72_check_positive_ratio_ensure_06)
@deal.ensure(_r72_check_positive_ratio_ensure_07)
@deal.ensure(_r72_check_positive_ratio_ensure_08)
@deal.ensure(_r72_check_positive_ratio_ensure_09)
@deal.post(_r72_check_positive_ratio_post_10)
# Deliberate control semantics and numerical boundary properties.
@deal.ensure(_r72_check_positive_ratio_ensure_11)
@deal.ensure(_r72_check_positive_ratio_ensure_12)
@deal.ensure(_r72_check_positive_ratio_ensure_13)
@deal.ensure(_r72_check_positive_ratio_ensure_14)
@deal.ensure(_r72_check_positive_ratio_ensure_15)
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
_r72_check_safe_half_post_01: Final[Callable[[float], bool | str]] = (
    lambda result: result == 0.5
)

_r72_check_safe_half_post_02: Final[Callable[[float], bool | str]] = (
    lambda result: isinstance(result, float)
)

_r72_check_safe_half_post_03: Final[Callable[[float], bool | str]] = (
    lambda result: 0.0 < result < 1.0
)

_r72_check_safe_half_post_06: Final[Callable[[float], bool | str]] = (
    lambda result: result + 0.25 == 0.75
)

_r72_check_safe_half_post_07: Final[Callable[[float], bool | str]] = (
    lambda result: result > 0
)

_r72_check_safe_half_post_08: Final[Callable[[float], bool | str]] = (
    lambda result: result < 1
)

_r72_check_safe_half_post_09: Final[Callable[[float], bool | str]] = (
    lambda result: result * 2 == 1
)

_r72_check_safe_half_post_10: Final[Callable[[float], bool | str]] = (
    lambda result: 1 / result == 2
)

_r72_check_safe_half_post_11: Final[Callable[[float], bool | str]] = (
    lambda result: result.as_integer_ratio() == (1, 2)
)

_r72_check_safe_half_post_12: Final[Callable[[float], bool | str]] = (
    lambda result: result.hex() == '0x1.0000000000000p-1'
)

_r72_check_safe_half_post_13: Final[Callable[[float], bool | str]] = (
    lambda result: 0 < result <= 0.5
)

_r72_check_safe_half_post_14: Final[Callable[[float], bool | str]] = (
    lambda result: float.fromhex(result.hex()) == result
)

_r72_check_safe_half_post_15: Final[Callable[[float], bool | str]] = (
    lambda result: result == positive_ratio(1.0, 2.0)
)


@deal.post(_r72_check_safe_half_post_01)
@deal.post(_r72_check_safe_half_post_02)
@deal.post(_r72_check_safe_half_post_03)
@deal.raises()
@deal.has()
# Deliberate control semantics and numerical boundary properties.
@deal.post(_r72_check_safe_half_post_06)
@deal.post(_r72_check_safe_half_post_07)
@deal.post(_r72_check_safe_half_post_08)
@deal.post(_r72_check_safe_half_post_09)
@deal.post(_r72_check_safe_half_post_10)
@deal.post(_r72_check_safe_half_post_11)
@deal.post(_r72_check_safe_half_post_12)
@deal.post(_r72_check_safe_half_post_13)
@deal.post(_r72_check_safe_half_post_14)
@deal.post(_r72_check_safe_half_post_15)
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

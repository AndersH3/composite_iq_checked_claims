"""Deliberate negative Deal-lint control, still subject to \
>=15-contract coverage."""

from collections.abc import Callable
from typing import Final

import deal


# Typed positive control; the failing function below remains independent
# and keeps its deliberately failing inline validator and invalid return.
_IDENTITY_PRE_01: Final[Callable[[float], bool]] = (
    lambda value: 0.0 <= value <= 1.0
)
_IDENTITY_POST_02: Final[Callable[[float], bool]] = (
    lambda result: 0.0 <= result <= 1.0
)
_IDENTITY_ENSURE_03: Final[Callable[[float, float], bool]] = (
    lambda value, result: result == value
)
_IDENTITY_PRE_04: Final[Callable[[object], bool]] = lambda value: type(
    value,
) in (int, float)
_IDENTITY_POST_05: Final[Callable[[object], bool]] = lambda result: isinstance(
    result, (int, float),
)
_IDENTITY_ENSURE_06: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value == 0) == (result == 0)
)
_IDENTITY_ENSURE_07: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value == 1) == (result == 1)
)
_IDENTITY_ENSURE_08: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value < 0.5) == (result < 0.5)
)
_IDENTITY_ENSURE_09: Final[Callable[[float, float], bool]] = (
    lambda value, result: result >= 0
)
_IDENTITY_ENSURE_10: Final[Callable[[float, float], bool]] = (
    lambda value, result: result <= 1
)
_IDENTITY_ENSURE_11: Final[Callable[[float, float], bool]] = (
    lambda value, result: result == result
)
_IDENTITY_ENSURE_12: Final[Callable[[float, float], bool]] = (
    lambda value, result: result - value == 0
)
_IDENTITY_ENSURE_13: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value <= 0.5) == (result <= 0.5)
)


@deal.pre(_IDENTITY_PRE_01)
@deal.post(_IDENTITY_POST_02)
@deal.ensure(_IDENTITY_ENSURE_03)
@deal.has()
@deal.raises()
# These are genuine identity/probability properties of the positive
# fixture. Keep the deliberately failing negative_probability untouched:
# the static-lint gate requires exactly one DEL012 diagnostic from it.
@deal.pre(_IDENTITY_PRE_04)
@deal.post(_IDENTITY_POST_05)
@deal.ensure(_IDENTITY_ENSURE_06)
@deal.ensure(_IDENTITY_ENSURE_07)
@deal.ensure(_IDENTITY_ENSURE_08)
# Deliberate control semantics and numerical boundary properties.
@deal.ensure(_IDENTITY_ENSURE_09)
@deal.ensure(_IDENTITY_ENSURE_10)
@deal.ensure(_IDENTITY_ENSURE_11)
@deal.ensure(_IDENTITY_ENSURE_12)
@deal.ensure(_IDENTITY_ENSURE_13)
def probability_identity(value: float) -> float:
    (
        'Provide a positive identity baseline for real Deal static lint.\n'
        '    \n'
        '    The annotated input and output remain the same probability value.'
        '\n'
        '    This function ensures the negative fixture tests an actual violat'
        'ion elsewhere.\n'
        '    '
    )
    return value


# The valid obligations on the intentionally bad return use typed predicates.
# Keep the actual nonnegative violation inline and unchanged.
_NEGATIVE_POST_02: Final[Callable[[object], bool]] = lambda result: isinstance(
    result, int,
)
_NEGATIVE_POST_03: Final[Callable[[int], bool]] = lambda result: result <= 1
_NEGATIVE_POST_04: Final[Callable[[int], bool]] = lambda result: result == -1
_NEGATIVE_POST_05: Final[Callable[[int], bool]] = lambda result: result < 0
_NEGATIVE_POST_06: Final[Callable[[int], bool]] = lambda result: result != 0
_NEGATIVE_POST_07: Final[Callable[[int], bool]] = lambda result: result <= -1
_NEGATIVE_POST_08: Final[Callable[[int], bool]] = lambda result: result >= -1
_NEGATIVE_POST_09: Final[Callable[[int], bool]] = (
    lambda result: result + 1 == 0
)
_NEGATIVE_POST_10: Final[Callable[[int], bool]] = lambda result: -result == 1
_NEGATIVE_POST_11: Final[Callable[[int], bool]] = lambda result: result in (
    -1,
)
_NEGATIVE_POST_12: Final[Callable[[int], bool]] = (
    lambda result: abs(result) == 1
)
_NEGATIVE_POST_13: Final[Callable[[int], bool]] = (
    lambda result: result % 2 == 1
)


@deal.post(lambda result: result >= 0)
@deal.post(_NEGATIVE_POST_02)
@deal.post(_NEGATIVE_POST_03)
@deal.has()
@deal.raises()
# Deliberate control semantics and numerical boundary properties.
@deal.post(_NEGATIVE_POST_04)
@deal.post(_NEGATIVE_POST_05)
@deal.post(_NEGATIVE_POST_06)
@deal.post(_NEGATIVE_POST_07)
@deal.post(_NEGATIVE_POST_08)
@deal.post(_NEGATIVE_POST_09)
@deal.post(_NEGATIVE_POST_10)
@deal.post(_NEGATIVE_POST_11)
@deal.post(_NEGATIVE_POST_12)
@deal.post(_NEGATIVE_POST_13)
def negative_probability() -> int:
    (
        'Deliberately return a negative mass to test fail-closed Deal lint.\n'
        '    \n'
        '    Its declared nonnegative postcondition must be rejected by the re'
        'al linter.\n'
        '    Do not repair the violation: the workflow requires this negative '
        'control to fail.\n'
        '    '
    )
    return -1

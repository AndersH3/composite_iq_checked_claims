"""Deliberate negative Deal-lint control, still subject to \
>=15-contract coverage."""

from collections.abc import Callable
from typing import Final

import deal


# Typed positive control; the failing function below remains independent
# and keeps its deliberately failing inline validator and invalid return.
_identity_pre_01: Final[Callable[[float], bool]] = (
    lambda value: 0.0 <= value <= 1.0
)
_identity_post_02: Final[Callable[[float], bool]] = (
    lambda result: 0.0 <= result <= 1.0
)
_identity_ensure_03: Final[Callable[[float, float], bool]] = (
    lambda value, result: result == value
)
_identity_pre_04: Final[Callable[[object], bool]] = lambda value: type(
    value,
) in (int, float)
_identity_post_05: Final[Callable[[object], bool]] = lambda result: isinstance(
    result, (int, float),
)
_identity_ensure_06: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value == 0) == (result == 0)
)
_identity_ensure_07: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value == 1) == (result == 1)
)
_identity_ensure_08: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value < 0.5) == (result < 0.5)
)
_identity_ensure_09: Final[Callable[[float, float], bool]] = (
    lambda value, result: result >= 0
)
_identity_ensure_10: Final[Callable[[float, float], bool]] = (
    lambda value, result: result <= 1
)
_identity_ensure_11: Final[Callable[[float, float], bool]] = (
    lambda value, result: result == result
)
_identity_ensure_12: Final[Callable[[float, float], bool]] = (
    lambda value, result: result - value == 0
)
_identity_ensure_13: Final[Callable[[float, float], bool]] = (
    lambda value, result: (value <= 0.5) == (result <= 0.5)
)


@deal.pre(_identity_pre_01)
@deal.post(_identity_post_02)
@deal.ensure(_identity_ensure_03)
@deal.has()
@deal.raises()
# These are genuine identity/probability properties of the positive
# fixture. Keep the deliberately failing negative_probability untouched:
# the static-lint gate requires exactly one DEL012 diagnostic from it.
@deal.pre(_identity_pre_04)
@deal.post(_identity_post_05)
@deal.ensure(_identity_ensure_06)
@deal.ensure(_identity_ensure_07)
@deal.ensure(_identity_ensure_08)
# Deliberate control semantics and numerical boundary properties.
@deal.ensure(_identity_ensure_09)
@deal.ensure(_identity_ensure_10)
@deal.ensure(_identity_ensure_11)
@deal.ensure(_identity_ensure_12)
@deal.ensure(_identity_ensure_13)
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
_negative_post_02: Final[Callable[[object], bool]] = lambda result: isinstance(
    result, int,
)
_negative_post_03: Final[Callable[[int], bool]] = lambda result: result <= 1
_negative_post_04: Final[Callable[[int], bool]] = lambda result: result == -1
_negative_post_05: Final[Callable[[int], bool]] = lambda result: result < 0
_negative_post_06: Final[Callable[[int], bool]] = lambda result: result != 0
_negative_post_07: Final[Callable[[int], bool]] = lambda result: result <= -1
_negative_post_08: Final[Callable[[int], bool]] = lambda result: result >= -1
_negative_post_09: Final[Callable[[int], bool]] = (
    lambda result: result + 1 == 0
)
_negative_post_10: Final[Callable[[int], bool]] = lambda result: -result == 1
_negative_post_11: Final[Callable[[int], bool]] = lambda result: result in (
    -1,
)
_negative_post_12: Final[Callable[[int], bool]] = (
    lambda result: abs(result) == 1
)
_negative_post_13: Final[Callable[[int], bool]] = (
    lambda result: result % 2 == 1
)


@deal.post(lambda result: result >= 0)
@deal.post(_negative_post_02)
@deal.post(_negative_post_03)
@deal.has()
@deal.raises()
# Deliberate control semantics and numerical boundary properties.
@deal.post(_negative_post_04)
@deal.post(_negative_post_05)
@deal.post(_negative_post_06)
@deal.post(_negative_post_07)
@deal.post(_negative_post_08)
@deal.post(_negative_post_09)
@deal.post(_negative_post_10)
@deal.post(_negative_post_11)
@deal.post(_negative_post_12)
@deal.post(_negative_post_13)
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

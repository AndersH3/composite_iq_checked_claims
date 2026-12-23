"""Deliberate negative Deal-lint control, still subject to \
>=15-contract coverage."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import deal


# Typed positive control; the failing function below remains independent
# and keeps its deliberately failing inline validator and invalid return.
@dataclass(frozen=True, slots=True)
class DealPolicyProbabilityIdentity:
    """Preserve the valid probability-identity control obligations."""

    pre_01: Callable[[float], bool]
    post_02: Callable[[float], bool]
    ensure_03: Callable[[float, float], bool]
    pre_04: Callable[[object], bool]
    post_05: Callable[[object], bool]
    ensure_06: Callable[[float, float], bool]
    ensure_07: Callable[[float, float], bool]
    ensure_08: Callable[[float, float], bool]
    ensure_09: Callable[[float, float], bool]
    ensure_10: Callable[[float, float], bool]
    ensure_11: Callable[[float, float], bool]
    ensure_12: Callable[[float, float], bool]
    ensure_13: Callable[[float, float], bool]


_DEAL_POLICY_IDENTITY: Final[DealPolicyProbabilityIdentity] = (
    DealPolicyProbabilityIdentity(
        pre_01=lambda value: 0.0 <= value <= 1.0,
        post_02=lambda result: 0.0 <= result <= 1.0,
        ensure_03=lambda value, result: result == value,
        pre_04=lambda value: type(value) in (int, float),
        post_05=lambda result: isinstance(result, (int, float)),
        ensure_06=lambda value, result: (value == 0) == (result == 0),
        ensure_07=lambda value, result: (value == 1) == (result == 1),
        ensure_08=lambda value, result: (value < 0.5) == (result < 0.5),
        ensure_09=lambda value, result: result >= 0,
        ensure_10=lambda value, result: result <= 1,
        ensure_11=lambda value, result: result == result,
        ensure_12=lambda value, result: result - value == 0,
        ensure_13=lambda value, result: (value <= 0.5) == (result <= 0.5),
    )
)


# Contract: Before call: value lies in [0.0, 1.0].
@deal.pre(_DEAL_POLICY_IDENTITY.pre_01)
# Contract: On return: result lies in [0.0, 1.0].
@deal.post(_DEAL_POLICY_IDENTITY.post_02)
# Contract: Input/output relation: result equals value.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_03)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# These are genuine identity/probability properties of the positive
# fixture. Keep the deliberately failing negative_probability untouched:
# the static-lint gate requires exactly one DEL012 diagnostic from it.
# Contract: Before call: the exact runtime type of value belongs to (int,
#   float).
@deal.pre(_DEAL_POLICY_IDENTITY.pre_04)
# Contract: On return: result is an instance of (int, float).
@deal.post(_DEAL_POLICY_IDENTITY.post_05)
# Contract: Input/output relation: value == 0 equals result == 0.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_06)
# Contract: Input/output relation: value == 1 equals result == 1.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_07)
# Contract: Input/output relation: value < 0.5 equals result < 0.5.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_08)
# Deliberate control semantics and numerical boundary properties.
# Contract: Input/output relation: result is at least 0.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_09)
# Contract: Input/output relation: result is at most 1.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_10)
# Contract: Input/output relation: result equals result.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_11)
# Contract: Input/output relation: result - value equals 0.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_12)
# Contract: Input/output relation: value <= 0.5 equals result <= 0.5.
@deal.ensure(_DEAL_POLICY_IDENTITY.ensure_13)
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
@dataclass(frozen=True, slots=True)
class DealPolicyNegativeProbability:
    """Preserve valid obligations supporting the deliberately bad control."""

    post_02: Callable[[object], bool]
    post_03: Callable[[int], bool]
    post_04: Callable[[int], bool]
    post_05: Callable[[int], bool]
    post_06: Callable[[int], bool]
    post_07: Callable[[int], bool]
    post_08: Callable[[int], bool]
    post_09: Callable[[int], bool]
    post_10: Callable[[int], bool]
    post_11: Callable[[int], bool]
    post_12: Callable[[int], bool]
    post_13: Callable[[int], bool]


_DEAL_POLICY_NEGATIVE: Final[DealPolicyNegativeProbability] = (
    DealPolicyNegativeProbability(
        post_02=lambda result: isinstance(result, int),
        post_03=lambda result: result <= 1,
        post_04=lambda result: result == -1,
        post_05=lambda result: result < 0,
        post_06=lambda result: result != 0,
        post_07=lambda result: result <= -1,
        post_08=lambda result: result >= -1,
        post_09=lambda result: result + 1 == 0,
        post_10=lambda result: -result == 1,
        post_11=lambda result: result in (-1,),
        post_12=lambda result: abs(result) == 1,
        post_13=lambda result: result % 2 == 1,
    )
)


# Contract: On return: result is at least 0.
@deal.post(lambda result: result >= 0)
# Contract: On return: result is an instance of int.
@deal.post(_DEAL_POLICY_NEGATIVE.post_02)
# Contract: On return: result is at most 1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_03)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# Deliberate control semantics and numerical boundary properties.
# Contract: On return: result equals -1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_04)
# Contract: On return: result is less than 0.
@deal.post(_DEAL_POLICY_NEGATIVE.post_05)
# Contract: On return: result differs from 0.
@deal.post(_DEAL_POLICY_NEGATIVE.post_06)
# Contract: On return: result is at most -1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_07)
# Contract: On return: result is at least -1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_08)
# Contract: On return: result + 1 equals 0.
@deal.post(_DEAL_POLICY_NEGATIVE.post_09)
# Contract: On return: -result equals 1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_10)
# Contract: On return: result belongs to (-1,).
@deal.post(_DEAL_POLICY_NEGATIVE.post_11)
# Contract: On return: the absolute value of result equals 1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_12)
# Contract: On return: result % 2 equals 1.
@deal.post(_DEAL_POLICY_NEGATIVE.post_13)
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

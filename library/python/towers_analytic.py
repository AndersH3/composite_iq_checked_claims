"""Independent Gaussian probability and quadrature domains for Towers.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

import deal
from scipy.integrate import quad
from scipy.stats import norm

from library.python.numeric import finite_real

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'ADMISSION_FIELDS',
    'CASES',
    'DealPolicyConditionalProbability',
    'DealPolicyJointTail',
    'DealPolicyProbabilityUnion',
    'DealPolicyProbabilityUnionCollectionChecks',
    'DealPolicyShared',
    'GRID_FIELDS',
    'GRID_PROBABILITY_FIELDS',
    'REPOSITORY_ROOT',
    'RHO',
    'ROOT',
    '_DEAL_POLICY_01',
    '_DEAL_POLICY_01_COLLECTION',
    'close',
    'conditional_probability',
    'joint_tail',
    'probability_union',
]

ROOT: Final[Path] = Path(__file__).resolve().parents[2].joinpath(
    'analyses', 'towers-multiple-test-admissions',
)
REPOSITORY_ROOT = ROOT.parents[1]
RHO = 0.7
CASES = (
    ('equal_top_2_percent', 0.02, 0.02),
    ('equal_top_0_1_percent', 0.001, 0.001),
    ('equal_top_1_in_33000', 1 / 33000, 1 / 33000),
    ('mixed_top_2_and_0_1_percent', 0.02, 0.001),
)
ADMISSION_FIELDS = (
    'case',
    'rho',
    'cutoff_a_z',
    'cutoff_b_z',
    'p_a',
    'p_b',
    'joint',
    'union',
    'conditional_b_given_a',
    'conditional_a_given_b',
    'phi',
)
GRID_PROBABILITY_FIELDS: Final = (
    'marginal_continuous',
    'joint_continuous',
    'conditional_continuous',
    'grid_joint',
    'grid_marginal',
    'grid_conditional',
)
GRID_FIELDS = (
    'cutoff_iq',
    *GRID_PROBABILITY_FIELDS,
    'published_rounded_denominator',
    'grid_div_rounded',
    'published_joint',
    'grid_minus_published',
)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]
type _PolicyValidator2 = Callable[[float, float, float], bool | str]
type _PolicyValidator3 = Callable[[float], bool | str]
type _PolicyValidator4 = (
    Callable[
        [float, float, float, float], bool | str,
    ]
)


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyProbabilityUnion(NamedTuple):
    """Immutable named validators for probability union."""

    guard_post_returns_none: _PolicyValidator1 = lambda result: result is None
    guard_pre_root_absolute: _PolicyValidator1 = lambda _: ROOT.is_absolute()
    guard_pre_root_exists: _PolicyValidator1 = lambda _: ROOT.is_dir()
    guard_pre_four_cases: _PolicyValidator1 = lambda _: len(CASES) == 4
    guard_pre_rho_in_quadrature_domain: _PolicyValidator1 = lambda _: (
        finite_real(RHO) and -0.95 <= RHO <= 0.95
    )
    guard_pre_admission_fields_unique_eleven: _PolicyValidator1 = lambda _: (
        len(ADMISSION_FIELDS) == 11 and len(set(ADMISSION_FIELDS)) == 11
    )
    guard_pre_grid_fields_unique_eleven: _PolicyValidator1 = lambda _: (
        len(GRID_FIELDS) == 11 and len(set(GRID_FIELDS)) == 11
    )
    check_probability_union_post_01: _PolicyValidator3 = lambda result: (
        finite_real(result) and -5e-15 <= result <= 1 + 5e-15
    )
    check_probability_union_ensure_01: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: (
            max(p_a, p_b) - 5e-15 <= result <= min(1, p_a + p_b) + 5e-15
        )
    )
    check_probability_union_ensure_02: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: result == p_a + p_b - joint
    )
    check_probability_union_ensure_03: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: result + 5e-15 >= p_a
    )
    check_probability_union_ensure_04: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: result + 5e-15 >= p_b
    )
    check_probability_union_ensure_05: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: result <= p_a + p_b + 5e-15
    )
    check_probability_union_ensure_06: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: (
            joint != 0
            or math.isclose(result, p_a + p_b, rel_tol=0, abs_tol=5e-15)
        )
    )
    check_probability_union_ensure_07: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: math.isclose(
            result + joint,
            p_a + p_b,
            rel_tol=0,
            abs_tol=1e-14,
        )
    )
    check_probability_union_ensure_08: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: (
            joint != min(p_a, p_b)
            or math.isclose(result, max(p_a, p_b), rel_tol=0, abs_tol=1e-14)
        )
    )
    check_probability_union_ensure_09: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: (
            p_a != 0 or math.isclose(result, p_b, rel_tol=0, abs_tol=1e-14)
        )
    )
    check_probability_union_ensure_10: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: (
            p_b != 0 or math.isclose(result, p_a, rel_tol=0, abs_tol=1e-14)
        )
    )
    check_probability_union_ensure_11: _PolicyValidator4 = (
        lambda p_a, p_b, joint, result: result >= 0
    )
    closed_rho_grid_domain: Callable[[], bool] = lambda: (
        finite_real(RHO) and -0.95 <= RHO <= 0.95
    )


_DEAL_POLICY_01: Final[DealPolicyProbabilityUnion] = (
    DealPolicyProbabilityUnion()
)


@dataclass(frozen=True, slots=True)
class DealPolicyProbabilityUnionCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    guard_pre_unique_case_names: _PolicyValidator1
    guard_pre_valid_case_names: _PolicyValidator1
    guard_pre_case_a_probabilities: _PolicyValidator1
    guard_pre_case_b_probabilities: _PolicyValidator1
    check_probability_union_pre_01: _PolicyValidator2


_DEAL_POLICY_01_COLLECTION: Final[
    DealPolicyProbabilityUnionCollectionChecks
] = DealPolicyProbabilityUnionCollectionChecks(
    guard_pre_unique_case_names=(
        lambda _: len({row[0] for row in CASES}) == len(CASES)
    ),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    guard_pre_valid_case_names=(
        lambda _: all(
            (
                isinstance(cast(object, row[0]), str) and bool(row[0])
                for row in CASES
            ),
        )
    ),
    guard_pre_case_a_probabilities=(
        lambda _: all(0 < row[1] < 1 for row in CASES)
    ),
    guard_pre_case_b_probabilities=(
        lambda _: all(0 < row[2] < 1 for row in CASES)
    ),
    # Typed predicates for probability_union: preserve the original checks
    # and call
    # signature. The annotations mirror the protected function's parameter
    # and return types; each binding is evaluated only when Deal calls it.
    check_probability_union_pre_01=(
        lambda p_a, p_b, joint: (
            all(
                (finite_real(p) and 0 <= p <= 1 for p in (p_a, p_b, joint)),
            )
            and max(0, p_a + p_b - 1) <= joint <= min(p_a, p_b)
        )
    ),
)


# Contract: Before call: (for every p in (p_a, p_b, joint), (p is finite and
#   real-valued; and p lies in [0, 1]); and joint lies in [max(0, p_a + p_b -
#   1), min(p_a, p_b)]).
@deal.pre(_DEAL_POLICY_01_COLLECTION.check_probability_union_pre_01)
# Contract: On return: (result is finite and real-valued; and result lies in
#   [-5e-15, 1 + 5e-15]).
@deal.post(_DEAL_POLICY_01.check_probability_union_post_01)
# Contract: Input/output relation: result lies in [max(p_a, p_b) - 5e-15,
#   min(1, p_a + p_b) + 5e-15].
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# Inclusion-exclusion also constrains each marginal contribution,
# its upper sum bound, and the disjoint-events boundary exactly.
# Contract: Input/output relation: result equals p_a + p_b - joint.
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_02)
# Contract: Input/output relation: result + 5e-15 is at least p_a.
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_03)
# Contract: Input/output relation: result + 5e-15 is at least p_b.
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_04)
# Contract: Input/output relation: result is at most p_a + p_b + 5e-15.
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_05)
# Contract: Input/output relation: if joint equals 0, then result agrees
#   numerically with p_a + p_b (rel_tol=0, abs_tol=5e-15).
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_06)
# Independent probability-domain, schema, and reconstruction properties.
# Contract: Input/output relation: result + joint agrees numerically with p_a +
#   p_b (rel_tol=0, abs_tol=1e-14).
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_07)
# Contract: Input/output relation: if joint equals min(p_a, p_b), then result
#   agrees numerically with max(p_a, p_b) (rel_tol=0, abs_tol=1e-14).
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_08)
# Contract: Input/output relation: if p_a equals 0, then result agrees
#   numerically with p_b (rel_tol=0, abs_tol=1e-14).
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_09)
# Contract: Input/output relation: if p_b equals 0, then result agrees
#   numerically with p_a (rel_tol=0, abs_tol=1e-14).
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_10)
# Contract: Input/output relation: result is at least 0.
@deal.ensure(_DEAL_POLICY_01.check_probability_union_ensure_11)
def probability_union(p_a: float, p_b: float, joint: float) -> float:
    """Inclusion-exclusion for a feasible pair of event probabilities."""
    return p_a + p_b - joint


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator5 = Callable[[float, float], bool | str]


# Typed predicates for conditional_probability: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyConditionalProbability(NamedTuple):
    """Immutable named validators for conditional probability."""

    pre_01: _PolicyValidator5 = lambda joint, marginal: finite_real(joint)
    pre_02: _PolicyValidator5 = lambda joint, marginal: (
        finite_real(marginal)
        and 0 <= joint <= marginal <= 1
        and (marginal > 0)
    )
    post_01: _PolicyValidator3 = lambda result: (
        finite_real(result) and 0 <= result <= 1
    )
    ensure_01: _PolicyValidator2 = lambda joint, marginal, result: (
        result == joint / marginal
    )
    ensure_02: _PolicyValidator2 = lambda joint, marginal, result: (
        math.isclose(
            result * marginal,
            joint,
            rel_tol=8e-15,
            abs_tol=1e-15,
        )
    )
    ensure_03: _PolicyValidator2 = lambda joint, marginal, result: (
        joint != 0 or result == 0
    )
    ensure_04: _PolicyValidator2 = lambda joint, marginal, result: (
        joint != marginal or result == 1
    )
    ensure_05: _PolicyValidator2 = lambda joint, marginal, result: (
        marginal != 1 or result == joint
    )
    pre_03: Callable[[object, float], bool | str] = lambda joint, marginal: (
        isinstance(joint, (int, float))
    )
    pre_04: Callable[[float, object], bool | str] = lambda joint, marginal: (
        isinstance(marginal, (int, float))
    )
    pre_05: _PolicyValidator5 = lambda joint, marginal: (
        not isinstance(joint, bool)
    )
    pre_06: _PolicyValidator5 = lambda joint, marginal: (
        not isinstance(marginal, bool)
    )
    ensure_06: _PolicyValidator2 = lambda joint, marginal, result: (
        result + 2e-15 >= joint
    )


_DEAL_POLICY_02: Final[DealPolicyConditionalProbability] = (
    DealPolicyConditionalProbability()
)


# Contract: Before call: joint is finite and real-valued.
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: Before call: (marginal is finite and real-valued; and 0 is at most
#   joint; and joint is at most marginal; and marginal is at most 1; and
#   marginal is greater than 0).
@deal.pre(_DEAL_POLICY_02.pre_02)
# Contract: On return: (result is finite and real-valued; and result lies in
#   [0, 1]).
@deal.post(_DEAL_POLICY_02.post_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# Recover the joint mass from its conditional, and check the
# empty-intersection, equal-event and certain-conditioning boundaries.
# Contract: Input/output relation: result equals joint / marginal.
@deal.ensure(_DEAL_POLICY_02.ensure_01)
# Contract: Input/output relation: result * marginal agrees numerically with
#   joint (rel_tol=8e-15, abs_tol=1e-15).
@deal.ensure(_DEAL_POLICY_02.ensure_02)
# Contract: Input/output relation: if joint equals 0, then result equals 0.
@deal.ensure(_DEAL_POLICY_02.ensure_03)
# Contract: Input/output relation: if joint equals marginal, then result equals
#   1.
@deal.ensure(_DEAL_POLICY_02.ensure_04)
# Contract: Input/output relation: if marginal equals 1, then result equals
#   joint.
@deal.ensure(_DEAL_POLICY_02.ensure_05)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: joint is an instance of (int, float).
@deal.pre(_DEAL_POLICY_02.pre_03)
# Contract: Before call: marginal is an instance of (int, float).
@deal.pre(_DEAL_POLICY_02.pre_04)
# Contract: Before call: joint is not an instance of bool.
@deal.pre(_DEAL_POLICY_02.pre_05)
# Contract: Before call: marginal is not an instance of bool.
@deal.pre(_DEAL_POLICY_02.pre_06)
# Contract: Input/output relation: result + 2e-15 is at least joint.
@deal.ensure(_DEAL_POLICY_02.ensure_06)
def conditional_probability(joint: float, marginal: float) -> float:
    """Conditional rate with its explicitly positive marginal denominator."""
    return joint / marginal


# Typed predicates for close; input and result types mirror its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundClosePre(TypedDict):
    """Exact bound pre argument record for close."""

    actual: float
    expected: float
    label: str
    atol: float
    rtol: float


@dataclass(frozen=True, slots=True)
class DealPolicyShared:
    """Immutable named validators for shared callable boundaries."""

    r75_check_close_pre_01: Callable[[_R75BoundClosePre], bool | str]
    check_close_mismatch: Callable[[float, float, str, float, float], bool]


_DEAL_POLICY_03: Final[DealPolicyShared] = DealPolicyShared(
    r75_check_close_pre_01=(
        lambda _: finite_real(_['actual'])
        and finite_real(_['expected'])
        and isinstance(cast(object, _['label']), str)
        and finite_real(_['atol'])
        and (_['atol'] >= 0)
        and finite_real(_['rtol'])
        and (_['rtol'] >= 0)
    ),
    # Mypy cannot contextually infer the optional-argument lambda from a
    # required-argument Callable. Type the full explicit five-argument
    # comparison first, then use the standard-library keyword binding to
    # restore the exact keyword-only signature and defaults of the original
    # exception validator. Deal forwards the caller's actual arguments;
    # keyword overrides replace the bound defaults, including zero tolerances.
    check_close_mismatch=(
        lambda actual, expected, label, atol, rtol: not math.isclose(
            actual, expected, abs_tol=atol, rel_tol=rtol,
        )
    ),
)
# These are the checked lambda's two named float arguments; partial
# retains the actual callable, not a substitute or a short validator.
_CHECK_CLOSE_REASON: Final[Callable[..., bool]] = partial(
    cast(Callable[..., bool], _DEAL_POLICY_03.check_close_mismatch),
    atol=5e-14, rtol=2e-12,
)


# Contract: Before call: (bound args['actual'] is finite and real-valued; and
#   bound args['expected'] is finite and real-valued; and bound args['label']
#   is an instance of str; and bound args['atol'] is finite and real-valued;
#   and bound args['atol'] is at least 0; and bound args['rtol'] is finite and
#   real-valued; and bound args['rtol'] is at least 0).
@deal.pre(_DEAL_POLICY_03.r75_check_close_pre_01)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Permit ValueError only when _CHECK_CLOSE_REASON accepts the
#   supplied value(s).
@deal.reason(ValueError, _CHECK_CLOSE_REASON)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_a_probabilities)
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_b_probabilities)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_quadrature_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_admission_fields_unique_eleven)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_grid_fields_unique_eleven)
def close(
    actual: float,
    expected: float,
    label: str,
    *,
    atol: float = 5e-14,
    rtol: float = 2e-12,
) -> None:
    """Check recomputed Towers references within declared tolerances.

    Check that a recomputed Towers reference agrees within declared
    tolerances.

    Use both the absolute and relative bounds appropriate to small
    joint-tail masses.
    Raise a labeled error on mismatches rather than replacing the
    published evidence.
    """
    if not math.isclose(actual, expected, abs_tol=atol, rel_tol=rtol):
        raise ValueError(f'{label}: got {actual!r}, expected {expected!r}')


# Typed predicates for joint_tail; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# Typed predicates for joint_tail; input and result types mirror its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundJointTailPre(TypedDict):
    """Exact bound pre argument record for joint_tail."""

    a: float
    b: float
    rho: float


class _R75BoundJointTailEnsure(TypedDict):
    """Exact bound ensure argument record for joint_tail."""

    a: float
    b: float
    rho: float
    result: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator6 = Callable[[float], bool]


class DealPolicyJointTail(NamedTuple):
    """Immutable named validators for joint tail."""

    r75_check_joint_tail_ensure_03: Callable[
        [_R75BoundJointTailEnsure],
        bool | str,
    ] = lambda _: (
        max(0, float(norm.sf(_['a'])) + float(norm.sf(_['b'])) - 1) - 5e-14
        <= _['result']
        <= min(float(norm.sf(_['a'])), float(norm.sf(_['b']))) + 5e-14
    )
    # The nested Plackett integrand's validators depend only on its own input

    # or result, never on the enclosing cutoff coordinates. Retain their exact

    # expressions and argument names in typed module-level bindings.
    r77_density_pre_01: _PolicyValidator6 = lambda r: finite_real(value=r)
    r77_density_pre_02: _PolicyValidator6 = lambda r: -0.95 <= r <= 0.95
    r77_density_post_03: _PolicyValidator6 = lambda result: (
        finite_real(result) and result >= 0
    )
    r77_density_pre_04: _PolicyValidator1 = lambda r: isinstance(
        r, (int, float),
    )
    r77_density_pre_05: _PolicyValidator6 = lambda r: not isinstance(r, bool)
    r77_density_pre_06: _PolicyValidator6 = lambda r: r >= -0.95
    r77_density_pre_07: _PolicyValidator6 = lambda r: r <= 0.95
    r77_density_pre_08: _PolicyValidator6 = lambda r: -1 < r < 1
    r77_density_pre_09: _PolicyValidator6 = lambda r: 0 <= r * r < 1
    r77_density_pre_10: _PolicyValidator6 = lambda r: 1 - r * r > 0
    r77_density_pre_11: _PolicyValidator6 = lambda r: 1 - r * r >= 0.0975
    r77_density_pre_12: _PolicyValidator6 = lambda r: abs(r) <= 0.95
    r77_density_post_13: _PolicyValidator6 = lambda result: result < 1
    joint_tail_post_02: _PolicyValidator3 = lambda result: (
        finite_real(result) and 0 <= result <= 1 + 5e-14
    )
    joint_tail_pre_01: Callable[[_R75BoundJointTailPre], bool | str] = (
        lambda _: (
            finite_real(_['a'])
            and finite_real(_['b'])
            and finite_real(_['rho'])
            and (-8 <= _['a'] <= 8)
            and (-8 <= _['b'] <= 8)
            and (-0.95 <= _['rho'] <= 0.95)
        )
    )


_DEAL_POLICY_04: Final[DealPolicyJointTail] = DealPolicyJointTail()


# Contract: Before call: (bound args['a'] is finite and real-valued; and bound
#   args['b'] is finite and real-valued; and bound args['rho'] is finite and
#   real-valued; and bound args['a'] lies in [-8, 8]; and bound args['b'] lies
#   in [-8, 8]; and bound args['rho'] lies in [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_04.joint_tail_pre_01)
# Contract: On return: (result is finite and real-valued; and result lies in
#   [0, 1 + 5e-14]).
@deal.post(_DEAL_POLICY_04.joint_tail_post_02)
# Contract: Input/output relation: bound args['result'] lies in [max(0,
#   float(norm.sf(bound args['a'])) + float(norm.sf(bound args['b'])) - 1) -
#   5e-14, min(float(norm.sf(bound args['a'])), float(norm.sf(bound
#   args['b']))) + 5e-14].
@deal.ensure(_DEAL_POLICY_04.r75_check_joint_tail_ensure_03)
# Contract: Allow only these declared Deal effects: network, stderr.
@deal.has('network', 'stderr')
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_a_probabilities)
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_b_probabilities)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_quadrature_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_admission_fields_unique_eleven)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_grid_fields_unique_eleven)
def joint_tail(a: float, b: float, rho: float = RHO) -> float:
    """Integrate over X and cross-check with Plackett's rho integral."""
    scale = math.sqrt(1 - rho * rho)
    value, error = quad(
        lambda x: norm.pdf(x) * norm.sf((b - rho * x) / scale),
        a,
        math.inf,
        epsabs=1e-14,
        epsrel=2e-14,
        limit=200,
    )

    # Contract: Before call: r is finite and real-valued.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_01)
    # Contract: Before call: r lies in [-0.95, 0.95].
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_02)
    # Contract: On return: (result is finite and real-valued; and result is at
    #   least 0).
    @deal.post(_DEAL_POLICY_04.r77_density_post_03)
    # Contract: Allow only these declared Deal effects: network.
    @deal.has('network')
    # Contract: No exception may escape this callable.
    @deal.raises()
    # Independent domain, reference-model and data-integrity obligations.
    # Contract: Before call: r is an instance of (int, float).
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_04)
    # Contract: Before call: r is not an instance of bool.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_05)
    # Contract: Before call: r is at least -0.95.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_06)
    # Contract: Before call: r is at most 0.95.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_07)
    # Contract: Before call: r lies in (-1, 1).
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_08)
    # Contract: Before call: r * r lies in [0, 1).
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_09)
    # Contract: Before call: 1 - r * r is greater than 0.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_10)
    # Contract: Before call: 1 - r * r is at least 0.0975.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_11)
    # Contract: Before call: the absolute value of r is at most 0.95.
    @deal.pre(_DEAL_POLICY_04.r77_density_pre_12)
    # Contract: On return: result is less than 1.
    @deal.post(_DEAL_POLICY_04.r77_density_post_13)
    def density_at_cutoffs(r: float) -> float:
        """Evaluate the Gaussian upper-tail correlation derivative.

        Evaluate the correlation derivative of the bivariate Gaussian
        upper tail.

        The Plackett integrand is evaluated at fixed cutoff coordinates
        and variable rho.
        Guard its positive covariance determinant to avoid a singular density.
        """
        s = 1 - r * r
        return math.exp(-(a * a - 2 * r * a * b + b * b) / (2 * s)) / (
            2 * math.pi * math.sqrt(s)
        )

    # Integrate on a fixed unit interval before scaling both the integral
    # and its error estimate by the correlation. QUADPACK can report bad
    # integrand behavior on intervals close to floating-point underflow.
    # The substitution r = rho * t retains the sign of the integral and
    # the independent Plackett cross-check even at tiny nonzero rho.
    increment, rho_error = quad(
        lambda t: density_at_cutoffs(rho * t),
        0.0,
        1.0,
        epsabs=1e-14,
        epsrel=2e-14,
        limit=200,
    )
    increment *= rho
    rho_error *= abs(rho)
    alternate = norm.sf(a) * norm.sf(b) + increment
    # Both quadrature error estimates must also satisfy the requested budget.
    if error > 1e-14 or rho_error > 1e-14:
        raise ValueError(
            f'Quadrature error estimate too large: {error}, {rho_error}',
        )
    close(value, alternate, 'independent joint-tail integrations', atol=5e-15)
    return float(value)

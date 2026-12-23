#!/usr/bin/env python3
"""Recalculate the Towers letters under an expressly assumed normal model."""

# A Dask worker's async communication thread shares this process; explicit
# transport permission avoids Deal's process-wide socket monkeypatch.
import argparse
import csv
import io
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, TypeGuard, cast

import deal
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.stats import norm

# Resolve the shared library for direct script execution as well as imports.
# Perform only the conditional import bootstrap before the local imports;
# initialize the report's data paths after the complete import section.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[3])
_INSERTED_PATH = _REPOSITORY_PATH not in sys.path
try:
    if _INSERTED_PATH:
        sys.path.insert(0, _REPOSITORY_PATH)
    from library.python.numeric import finite_real as _canonical_finite_real
    from library.python.statistics import AdmissionRow, GridRow
except ImportError:
    if _INSERTED_PATH:
        sys.path.remove(_REPOSITORY_PATH)
    raise

# Public compatibility alias retains the exact imported predicate identity.
finite_real = _canonical_finite_real

ROOT: Final[Path] = Path(__file__).resolve().parents[1]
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
GRID_FIELDS = (
    'cutoff_iq',
    'marginal_continuous',
    'joint_continuous',
    'conditional_continuous',
    'grid_joint',
    'grid_marginal',
    'grid_conditional',
    'published_rounded_denominator',
    'grid_div_rounded',
    'published_joint',
    'grid_minus_published',
)


class _VerifierArguments(argparse.Namespace):
    """Keep the parsed optional CSV-regeneration flag explicitly Boolean."""

    write: bool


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
    r77_density_pre_01: _PolicyValidator6 = lambda r: finite_real(r)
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[object, object, bool], bool | str]


# Typed predicates for valid_fields_rows; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyValidFieldsRows(NamedTuple):
    """Immutable named validators for valid fields rows."""

    post_01: Callable[[object], bool | str] = lambda result: isinstance(
        result, bool,
    )
    ensure_06: _PolicyValidator7 = lambda rows, fields, result: (
        not result or isinstance(fields, (list, tuple))
    )
    ensure_07: _PolicyValidator7 = lambda rows, fields, result: (
        not result or bool(fields)
    )
    ensure_08: _PolicyValidator7 = lambda rows, fields, result: (
        not result or isinstance(rows, (list, tuple))
    )


_DEAL_POLICY_05: Final[DealPolicyValidFieldsRows] = DealPolicyValidFieldsRows()


@dataclass(frozen=True, slots=True)
class DealPolicyValidFieldsRowsSchema:
    """Typed schema predicates."""

    ensure_04: _PolicyValidator7
    ensure_05: _PolicyValidator7
    ensure_11: _PolicyValidator7
    ensure_12: _PolicyValidator7
    ensure_13: _PolicyValidator7
    ensure_14: _PolicyValidator7


_DEAL_POLICY_05_SCHEMA: Final[DealPolicyValidFieldsRowsSchema] = (
    DealPolicyValidFieldsRowsSchema(
        # After each concrete class guard, inspect only the read-only object
        # sequence/mapping interface. Individual cell types still require
        # checks.
        ensure_04=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and all(
                        (
                            isinstance(field, str) and field
                            for field in cast(Sequence[object], fields)
                        ),
                    )
                    and (
                        len(cast(Sequence[object], fields))
                        == len(set(cast(Sequence[object], fields)))
                    )
                )
            )
        ),
        ensure_05=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and set(cast(Mapping[object, object], row))
                            == set(cast(Sequence[object], fields))
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_11=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and len(cast(Mapping[object, object], row))
                            == len(cast(Sequence[object], fields))
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_12=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    field in cast(Mapping[object, object], row)
                                    for field in cast(Sequence[object], fields)
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_13=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    field in cast(Sequence[object], fields)
                                    for field in cast(
                                        Mapping[object, object], row,
                                    )
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_14=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    type(key) is str
                                    for key in cast(
                                        Mapping[object, object], row,
                                    )
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidFieldsRowsScalarValues:
    """Typed scalar values predicates."""

    ensure_09: _PolicyValidator7
    ensure_10: _PolicyValidator7
    ensure_15: _PolicyValidator7


_DEAL_POLICY_05_SCALAR_VALUES: Final[DealPolicyValidFieldsRowsScalarValues] = (
    DealPolicyValidFieldsRowsScalarValues(
        ensure_09=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    isinstance(value, str)
                                    or finite_real(value)
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_10=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    value is not None
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_15=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    not isinstance(value, bool)
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
    )
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_05.post_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# The reusable boundary narrows rows only after checking the header, row
# shape, exact string keys and finite scalar cell domain. Each postcondition
# independently guards the objects it inspects.
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and for every field in fields, (field is an
#   instance of str; and field is truthy); and the number of items in fields
#   equals the number of items in the set of fields).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_04)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and the set of row
#   equals the set of fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_05)
# Contract: Input/output relation: if result is truthy, then fields is an
#   instance of (list, tuple).
@deal.ensure(_DEAL_POLICY_05.ensure_06)
# Contract: Input/output relation: if result is truthy, then fields is truthy
#   (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_05.ensure_07)
# Contract: Input/output relation: if result is truthy, then rows is an
#   instance of (list, tuple).
@deal.ensure(_DEAL_POLICY_05.ensure_08)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, (value is an instance of
#   str; or value is finite and real-valued))).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_09)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, value is not identical
#   to None)).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_10)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and the number of items
#   in row equals the number of items in fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_11)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and for every field in
#   fields, field belongs to row)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_12)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and for every field in
#   row, field belongs to fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_13)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every key in row, the exact runtime type of key is
#   identical to str)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_14)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, value is not an instance
#   of bool)).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_15)
def valid_fields_rows(
    rows: object,
    fields: object,
) -> TypeGuard[Sequence[Mapping[str, str | int | float]]]:
    """Validate a complete CSV schema and narrow its read-only scalar rows.

    The rows argument is first so TypeGuard can narrow that argument for
    every caller. A successful result guarantees list/tuple storage,
    dictionaries with exactly the supplied keys, and finite scalar cells.
    An empty row sequence is valid for a nonempty schema. The predicate
    does not claim that every cell is numeric; model-specific checks still
    validate numerical fields before using them in probability identities.
    """
    if not isinstance(fields, (tuple, list)) or not fields:
        return False
    # These projections follow concrete class checks and claim no
    # particular element type until the corresponding loop validates it.
    column_names = cast(Sequence[object], fields)
    if (
        not all(isinstance(field, str) and field for field in column_names)
        or len(set(column_names)) != len(column_names)
        or not isinstance(rows, (list, tuple))
    ):
        return False
    for row in cast(Sequence[object], rows):
        if not isinstance(row, dict):
            return False
        cells = cast(Mapping[object, object], row)
        if (
            set(cells) != set(column_names)
            or not all(type(key) is str for key in cells)
            or not all(
                isinstance(value, str) or finite_real(value)
                for value in cells.values()
            )
        ):
            return False
    return True


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator8 = Callable[[object, bool], bool | str]


# Typed predicates for valid_admissions: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyValidAdmissions(NamedTuple):
    """Immutable named validators for valid admissions."""

    ensure_01: _PolicyValidator8 = lambda rows, result: (
        not result
        or (
            valid_fields_rows(rows, ADMISSION_FIELDS)
            and len(rows) == len(CASES)
        )
    )
    ensure_03: _PolicyValidator8 = lambda rows, result: (
        not result or valid_fields_rows(rows, ADMISSION_FIELDS)
    )


_DEAL_POLICY_06: Final[DealPolicyValidAdmissions] = DealPolicyValidAdmissions()


@dataclass(frozen=True, slots=True)
class DealPolicyValidAdmissionsCaseAndProbabilityDomain:
    """Typed case and probability domain predicates."""

    ensure_02: _PolicyValidator8
    ensure_04: _PolicyValidator8
    ensure_05: _PolicyValidator8
    ensure_06: _PolicyValidator8
    ensure_07: _PolicyValidator8
    ensure_08: _PolicyValidator8


_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN: Final[
    DealPolicyValidAdmissionsCaseAndProbabilityDomain
] = DealPolicyValidAdmissionsCaseAndProbabilityDomain(
    ensure_02=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and [(row['case'], row['p_a'], row['p_b']) for row in rows]
                == list(CASES)
            )
        )
    ),
    ensure_04=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(row['joint'])
                        and 0 <= row['joint'] <= 1 + 5e-14
                        and finite_real(row['union'])
                        and (0 <= row['union'] <= 1 + 5e-14)
                        for row in rows
                    ),
                )
            )
        )
    ),
    ensure_05=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(row['conditional_b_given_a'])
                        and 0 <= row['conditional_b_given_a'] <= 1 + 5e-14
                        and finite_real(row['conditional_a_given_b'])
                        and (0 <= row['conditional_a_given_b'] <= 1 + 5e-14)
                        for row in rows
                    ),
                )
            )
        )
    ),
    ensure_06=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(row['phi'])
                        and abs(row['phi']) <= 1 + 5e-14
                        for row in rows
                    ),
                )
            )
        )
    ),
    ensure_07=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and len({row['case'] for row in rows}) == len(CASES)
            )
        )
    ),
    ensure_08=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(row['rho'] == RHO for row in rows)
            )
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidAdmissionsProbabilityIdentities:
    """Typed probability identities predicates."""

    ensure_09: _PolicyValidator8
    ensure_10: _PolicyValidator8
    ensure_11: _PolicyValidator8
    ensure_12: _PolicyValidator8
    ensure_13: _PolicyValidator8


_DEAL_POLICY_06_PROBABILITY_IDENTITIES: Final[
    DealPolicyValidAdmissionsProbabilityIdentities
] = DealPolicyValidAdmissionsProbabilityIdentities(
    ensure_09=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(j)
                        and finite_real(pa)
                        and finite_real(pb)
                        and (j >= max(0, pa + pb - 1) - 5e-14)
                        for j, pa, pb in (
                            (row['joint'], row['p_a'], row['p_b'])
                            for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_10=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(j)
                        and finite_real(pa)
                        and finite_real(pb)
                        and (j <= min(pa, pb) + 5e-14)
                        for j, pa, pb in (
                            (row['joint'], row['p_a'], row['p_b'])
                            for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_11=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(u)
                        and finite_real(pa)
                        and finite_real(pb)
                        and finite_real(j)
                        and math.isclose(
                            u, pa + pb - j, rel_tol=0, abs_tol=5e-14,
                        )
                        for u, pa, pb, j in (
                            (
                                row['union'],
                                row['p_a'],
                                row['p_b'],
                                row['joint'],
                            )
                            for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_12=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(q)
                        and finite_real(p)
                        and finite_real(j)
                        and math.isclose(
                            q * p, j, rel_tol=1e-12, abs_tol=1e-14,
                        )
                        for q, p, j in (
                            (
                                row['conditional_b_given_a'],
                                row['p_a'],
                                row['joint'],
                            )
                            for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_13=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, ADMISSION_FIELDS)
                and all(
                    (
                        finite_real(q)
                        and finite_real(p)
                        and finite_real(j)
                        and math.isclose(
                            q * p, j, rel_tol=1e-12, abs_tol=1e-14,
                        )
                        for q, p, j in (
                            (
                                row['conditional_a_given_b'],
                                row['p_b'],
                                row['joint'],
                            )
                            for row in rows
                        )
                    ),
                )
            )
        )
    ),
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_05.post_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# Successful rows must satisfy the shared schema before each independent
# model-specific cardinality, probability, or algebraic assertion.
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and the number of items in rows equals the number of items in
#   CASES).
@deal.ensure(_DEAL_POLICY_06.ensure_01)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and [(row['case'], row['p_a'], row['p_b']) for row in rows] equals
#   list(CASES)).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_02)
# Contract: Input/output relation: if result is truthy, then
#   valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value).
@deal.ensure(_DEAL_POLICY_06.ensure_03)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every row in rows, (row['joint'] is finite and real-valued;
#   and row['joint'] lies in [0, 1 + 5e-14]; and row['union'] is finite and
#   real-valued; and row['union'] lies in [0, 1 + 5e-14])).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_04)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every row in rows, (row['conditional_b_given_a'] is finite
#   and real-valued; and row['conditional_b_given_a'] lies in [0, 1 + 5e-14];
#   and row['conditional_a_given_b'] is finite and real-valued; and
#   row['conditional_a_given_b'] lies in [0, 1 + 5e-14])).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_05)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every row in rows, (row['phi'] is finite and real-valued;
#   and the absolute value of row['phi'] is at most 1 + 5e-14)).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_06)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and the number of items in {row['case'] for row in rows} equals the
#   number of items in CASES).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_07)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every row in rows, row['rho'] equals RHO).
@deal.ensure(_DEAL_POLICY_06_CASE_AND_PROBABILITY_DOMAIN.ensure_08)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every (j, pa, pb) in ((row['joint'], row['p_a'],
#   row['p_b']) for row in rows), (j is finite and real-valued; and pa is
#   finite and real-valued; and pb is finite and real-valued; and j is at least
#   max(0, pa + pb - 1) - 5e-14)).
@deal.ensure(_DEAL_POLICY_06_PROBABILITY_IDENTITIES.ensure_09)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every (j, pa, pb) in ((row['joint'], row['p_a'],
#   row['p_b']) for row in rows), (j is finite and real-valued; and pa is
#   finite and real-valued; and pb is finite and real-valued; and j is at most
#   min(pa, pb) + 5e-14)).
@deal.ensure(_DEAL_POLICY_06_PROBABILITY_IDENTITIES.ensure_10)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every (u, pa, pb, j) in ((row['union'], row['p_a'],
#   row['p_b'], row['joint']) for row in rows), (u is finite and real-valued;
#   and pa is finite and real-valued; and pb is finite and real-valued; and j
#   is finite and real-valued; and u agrees numerically with pa + pb - j
#   (rel_tol=0, abs_tol=5e-14))).
@deal.ensure(_DEAL_POLICY_06_PROBABILITY_IDENTITIES.ensure_11)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every (q, p, j) in ((row['conditional_b_given_a'],
#   row['p_a'], row['joint']) for row in rows), (q is finite and real-valued;
#   and p is finite and real-valued; and j is finite and real-valued; and q * p
#   agrees numerically with j (rel_tol=1e-12, abs_tol=1e-14))).
@deal.ensure(_DEAL_POLICY_06_PROBABILITY_IDENTITIES.ensure_12)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, ADMISSION_FIELDS) succeeds (returns a truthy
#   value); and for every (q, p, j) in ((row['conditional_a_given_b'],
#   row['p_b'], row['joint']) for row in rows), (q is finite and real-valued;
#   and p is finite and real-valued; and j is finite and real-valued; and q * p
#   agrees numerically with j (rel_tol=1e-12, abs_tol=1e-14))).
@deal.ensure(_DEAL_POLICY_06_PROBABILITY_IDENTITIES.ensure_13)
def valid_admissions(rows: object) -> bool:
    """Validate admission-case record structure and probability domain.

    Validate every expected admission-case record and its probability
    domain.

    Enforce the maintained case order, marginal probabilities, and
    joint/union relations.
    Reject inconsistent conditional admissions or nonfinite numerical evidence.
    """
    # The shared schema validator checks the concrete row container,
    # dictionary keys and finite scalar cells before narrowing the sequence.
    if not valid_fields_rows(rows, ADMISSION_FIELDS) or len(rows) != len(
        CASES,
    ):
        return False
    for row, (label, p_a, p_b) in zip(rows, CASES, strict=True):
        if row['case'] != label or row['p_a'] != p_a or row['p_b'] != p_b:
            return False
        # Keep external cells typed as objects until finite_real narrows
        # each local value. This avoids unchecked casts of CSV-like data.
        joint, union = row['joint'], row['union']
        given_a, given_b = (
            row['conditional_b_given_a'],
            row['conditional_a_given_b'],
        )
        phi = row['phi']
        # Domain stage: preserve left-to-right short-circuiting, so range
        # comparisons only run after their operands have passed finite_real.
        if not (
            finite_real(joint)
            and finite_real(union)
            and finite_real(given_a)
            and finite_real(given_b)
            and all(
                0 <= value <= 1 + 5e-14
                for value in (joint, union, given_a, given_b)
            )
            and finite_real(phi)
            and -1 - 5e-14 <= phi <= 1 + 5e-14
        ):
            return False
        if row['rho'] != RHO:
            return False
        # Consistency stage: check the Frechet bounds and all three event
        # identities only after establishing the finite probability domain.
        if not (
            max(0, p_a + p_b - 1) - 5e-14 <= joint <= min(p_a, p_b) + 5e-14
            and math.isclose(
                union, p_a + p_b - joint, rel_tol=0, abs_tol=5e-14,
            )
            and math.isclose(
                given_a * p_a, joint, rel_tol=1e-12, abs_tol=1e-14,
            )
            and math.isclose(
                given_b * p_b, joint, rel_tol=1e-12, abs_tol=1e-14,
            )
        ):
            return False
    return True


# Typed predicates for valid_grid: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyValidGrid(NamedTuple):
    """Immutable named validators for valid grid."""

    ensure_03: _PolicyValidator8 = lambda rows, result: (
        not result or (valid_fields_rows(rows, GRID_FIELDS) and len(rows) == 3)
    )
    ensure_04: _PolicyValidator8 = lambda rows, result: (
        not result or valid_fields_rows(rows, GRID_FIELDS)
    )


_DEAL_POLICY_07: Final[DealPolicyValidGrid] = DealPolicyValidGrid()


@dataclass(frozen=True, slots=True)
class DealPolicyValidGridPublishedAndMarginalInputs:
    """Typed published and marginal inputs predicates."""

    ensure_01: _PolicyValidator8
    ensure_08: _PolicyValidator8
    ensure_09: _PolicyValidator8
    ensure_11: _PolicyValidator8
    ensure_12: _PolicyValidator8


_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS: Final[
    DealPolicyValidGridPublishedAndMarginalInputs
] = DealPolicyValidGridPublishedAndMarginalInputs(
    ensure_01=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and tuple(row['cutoff_iq'] for row in rows) == (133, 150, 164)
            )
        )
    ),
    ensure_08=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and value >= 0
                        for value in (row['grid_marginal'] for row in rows)
                    ),
                )
            )
        )
    ),
    ensure_09=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and value >= 0
                        for value in (
                            row['marginal_continuous'] for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_11=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(finite_real(row['published_joint']) for row in rows)
            )
        )
    ),
    ensure_12=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(row['published_rounded_denominator'])
                        for row in rows
                    ),
                )
            )
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidGridProbabilityRanges:
    """Typed probability ranges predicates."""

    ensure_02: _PolicyValidator8
    ensure_05: _PolicyValidator8
    ensure_06: _PolicyValidator8
    ensure_07: _PolicyValidator8
    ensure_10: _PolicyValidator8


_DEAL_POLICY_07_PROBABILITY_RANGES: Final[
    DealPolicyValidGridProbabilityRanges
] = DealPolicyValidGridProbabilityRanges(
    ensure_02=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and 0 <= value <= 1
                        for row in rows
                        for value in (
                            row[field]
                            for field in (
                                'marginal_continuous',
                                'joint_continuous',
                                'conditional_continuous',
                                'grid_joint',
                                'grid_marginal',
                                'grid_conditional',
                            )
                        )
                    ),
                )
            )
        )
    ),
    ensure_05=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and 0 <= value <= 1
                        for value in (row['joint_continuous'] for row in rows)
                    ),
                )
            )
        )
    ),
    ensure_06=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and 0 <= value <= 1
                        for value in (row['grid_joint'] for row in rows)
                    ),
                )
            )
        )
    ),
    ensure_07=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and 0 <= value <= 1
                        for value in (
                            row['conditional_continuous'] for row in rows
                        )
                    ),
                )
            )
        )
    ),
    ensure_10=(
        lambda rows, result: (
            not result
            or (
                valid_fields_rows(rows, GRID_FIELDS)
                and all(
                    (
                        finite_real(value) and value <= 1
                        for value in (row['grid_joint'] for row in rows)
                    ),
                )
            )
        )
    ),
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_05.post_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# Reuse the same typed schema boundary for the historical grid.
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and tuple((row['cutoff_iq'] for row in rows)) equals (133, 150, 164)).
@deal.ensure(_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS.ensure_01)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every row in rows, then value in (row[field] for field in
#   ('marginal_continuous', 'joint_continuous', 'conditional_continuous',
#   'grid_joint', 'grid_marginal', 'grid_conditional')), (value is finite and
#   real-valued; and value lies in [0, 1])).
@deal.ensure(_DEAL_POLICY_07_PROBABILITY_RANGES.ensure_02)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and the number of items in rows equals 3).
@deal.ensure(_DEAL_POLICY_07.ensure_03)
# Contract: Input/output relation: if result is truthy, then
#   valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value).
@deal.ensure(_DEAL_POLICY_07.ensure_04)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['joint_continuous'] for row in rows), (value is
#   finite and real-valued; and value lies in [0, 1])).
@deal.ensure(_DEAL_POLICY_07_PROBABILITY_RANGES.ensure_05)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['grid_joint'] for row in rows), (value is
#   finite and real-valued; and value lies in [0, 1])).
@deal.ensure(_DEAL_POLICY_07_PROBABILITY_RANGES.ensure_06)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['conditional_continuous'] for row in rows),
#   (value is finite and real-valued; and value lies in [0, 1])).
@deal.ensure(_DEAL_POLICY_07_PROBABILITY_RANGES.ensure_07)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['grid_marginal'] for row in rows), (value is
#   finite and real-valued; and value is at least 0)).
@deal.ensure(_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS.ensure_08)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['marginal_continuous'] for row in rows), (value
#   is finite and real-valued; and value is at least 0)).
@deal.ensure(_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS.ensure_09)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every value in (row['grid_joint'] for row in rows), (value is
#   finite and real-valued; and value is at most 1)).
@deal.ensure(_DEAL_POLICY_07_PROBABILITY_RANGES.ensure_10)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every row in rows, row['published_joint'] is finite and
#   real-valued).
@deal.ensure(_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS.ensure_11)
# Contract: Input/output relation: if result is truthy, then
#   (valid_fields_rows(rows, GRID_FIELDS) succeeds (returns a truthy value);
#   and for every row in rows, row['published_rounded_denominator'] is finite
#   and real-valued).
@deal.ensure(_DEAL_POLICY_07_PUBLISHED_AND_MARGINAL_INPUTS.ensure_12)
def valid_grid(rows: object) -> bool:
    """Check the independently reproduced historical BASIC integration grid.

    Require the three IQ cutoffs and all reported proportions to lie in
    valid ranges.
    Keep this approximate quadrature distinct from the analytic Gaussian
    result.
    """
    if not isinstance(rows, (list, tuple)):
        return False
    # A checked list/tuple is a sequence of opaque objects. Field validation
    # below establishes the exact string keys before any cell is accessed.
    checked_rows = cast(Sequence[object], rows)
    if (
        not valid_fields_rows(checked_rows, GRID_FIELDS)
        or len(checked_rows) != 3
    ):
        return False
    # Narrow each external cell before comparing its probability range.
    for candidate, cutoff in zip(checked_rows, (133, 150, 164), strict=True):
        if not isinstance(candidate, dict):
            return False
        row = cast(Mapping[str, object], candidate)
        if (
            row['cutoff_iq'] != cutoff
            or not finite_real(row['published_joint'])
            or not finite_real(row['published_rounded_denominator'])
        ):
            return False
        for field in (
            'marginal_continuous',
            'joint_continuous',
            'conditional_continuous',
            'grid_joint',
            'grid_marginal',
            'grid_conditional',
        ):
            value = row[field]
            if not finite_real(value) or not 0 <= value <= 1:
                return False
    return True


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator9 = Callable[[list[AdmissionRow]], bool | str]


# Typed predicates for admission_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyAdmissionRows(NamedTuple):
    """Immutable named validators for admission rows."""

    post_01: _PolicyValidator9 = lambda result: (
        not result or len(result) == len(CASES)
    )


_DEAL_POLICY_08: Final[DealPolicyAdmissionRows] = DealPolicyAdmissionRows()


@dataclass(frozen=True, slots=True)
class DealPolicyAdmissionRowsCaseIdentity:
    """Typed case identity predicates."""

    post_02: _PolicyValidator9
    post_03: _PolicyValidator9
    post_04: _PolicyValidator9


_DEAL_POLICY_08_CASE_IDENTITY: Final[DealPolicyAdmissionRowsCaseIdentity] = (
    DealPolicyAdmissionRowsCaseIdentity(
        post_02=(
            lambda result: (
                not result
                or [row['case'] for row in result]
                == [label for label, _, _ in CASES]
            )
        ),
        post_03=(lambda result: all(row['rho'] == RHO for row in result)),
        post_04=(
            lambda result: (
                not result
                or (
                    len(result) == len(CASES)
                    and all(
                        (
                            row['p_a'] == p_a and row['p_b'] == p_b
                            for row, (_, p_a, p_b) in zip(
                                result, CASES, strict=True,
                            )
                        ),
                    )
                )
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyAdmissionRowsProbabilityBounds:
    """Typed probability bounds predicates."""

    post_05: _PolicyValidator9
    post_06: _PolicyValidator9
    post_07: _PolicyValidator9
    post_08: _PolicyValidator9
    post_09: _PolicyValidator9
    post_10: _PolicyValidator9


_DEAL_POLICY_08_PROBABILITY_BOUNDS: Final[
    DealPolicyAdmissionRowsProbabilityBounds
] = DealPolicyAdmissionRowsProbabilityBounds(
    post_05=(
        lambda result: all(
            (
                row['union'] == row['p_a'] + row['p_b'] - row['joint']
                for row in result
            ),
        )
    ),
    post_06=(
        lambda result: all(
            (
                row['joint'] <= min(row['p_a'], row['p_b']) + 5e-14
                for row in result
            ),
        )
    ),
    post_07=(
        lambda result: all(
            (
                row['joint'] >= max(0, row['p_a'] + row['p_b'] - 1) - 5e-14
                for row in result
            ),
        )
    ),
    post_08=(
        lambda result: all(
            (
                row['union'] + 5e-14 >= max(row['p_a'], row['p_b'])
                for row in result
            ),
        )
    ),
    post_09=(
        lambda result: all(
            (row['conditional_b_given_a'] <= 1 + 5e-14 for row in result),
        )
    ),
    post_10=(
        lambda result: all(
            (row['conditional_a_given_b'] <= 1 + 5e-14 for row in result),
        )
    ),
)


# Contract: On return: valid_admissions accepts the supplied value(s).
@deal.post(valid_admissions)
# Contract: Allow only these declared Deal effects: network, stderr.
@deal.has('network', 'stderr')
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.closed_rho_grid_domain)
# Contract: Before call: (CASES is truthy (nonempty or nonzero); and the number
#   of items in {row[0] for row in CASES} equals the number of items in CASES;
#   and for every (label, p_a, p_b) in CASES, (label is an instance of str; and
#   label is truthy; and p_a is finite and real-valued; and p_b is finite and
#   real-valued; and p_a lies in (0, 1); and p_b lies in (0, 1))).
@deal.pre(
    lambda: bool(CASES)
    and len({row[0] for row in CASES}) == len(CASES)
    and all(
        isinstance(cast(object, label), str)
        and label
        and finite_real(p_a)
        and finite_real(p_b)
        and 0 < p_a < 1
        and 0 < p_b < 1
        for label, p_a, p_b in CASES
    ),
)
# Each modeled row must retain its source-case identity and raw
# probabilities; the derived union must obey inclusion-exclusion
# exactly as calculated rather than trusting a rounded CSV fixture.
# The preexisting valid_admissions postcondition rejects empty tables;
# the guarded length assertion also supports Deal's empty-return abstraction.
# Contract: On return: if result is truthy, then the number of items in result
#   equals the number of items in CASES.
@deal.post(_DEAL_POLICY_08.post_01)
# Contract: On return: if result is truthy, then [row['case'] for row in
#   result] equals [label for label, _, _ in CASES].
@deal.post(_DEAL_POLICY_08_CASE_IDENTITY.post_02)
# Contract: On return: for every row in result, row['rho'] equals RHO.
@deal.post(_DEAL_POLICY_08_CASE_IDENTITY.post_03)
# Deal's static evaluator approximates the appended list by its initial
# empty value. The complete valid_admissions predicate above still rejects
# empty results at runtime. Check cardinality before strict iteration so
# this independent marginal check returns a Boolean rather than raising.
# Contract: On return: if result is truthy, then (the number of items in result
#   equals the number of items in CASES; and for every (row, (_, p_a, p_b)) in
#   zip(result, CASES, strict=True), (row['p_a'] equals p_a; and row['p_b']
#   equals p_b)).
@deal.post(_DEAL_POLICY_08_CASE_IDENTITY.post_04)
# Contract: On return: for every row in result, row['union'] equals row['p_a']
#   + row['p_b'] - row['joint'].
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_05)
# Independent probability-domain, schema, and reconstruction properties.
# Contract: On return: for every row in result, row['joint'] is at most
#   min(row['p_a'], row['p_b']) + 5e-14.
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_06)
# Contract: On return: for every row in result, row['joint'] is at least max(0,
#   row['p_a'] + row['p_b'] - 1) - 5e-14.
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_07)
# Contract: On return: for every row in result, row['union'] + 5e-14 is at
#   least max(row['p_a'], row['p_b']).
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_08)
# Contract: On return: for every row in result, row['conditional_b_given_a'] is
#   at most 1 + 5e-14.
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_09)
# Contract: On return: for every row in result, row['conditional_a_given_b'] is
#   at most 1 + 5e-14.
@deal.post(_DEAL_POLICY_08_PROBABILITY_BOUNDS.post_10)
def admission_rows() -> list[AdmissionRow]:
    """Recompute the Towers admission table from the Gaussian joint upper tail.

    Translate marginal selection fractions into SciPy inverse-survival cutoffs.
    Retain joint, union, and conditional masses for independent source
    verification.
    """
    rows: list[AdmissionRow] = []
    for label, p_a, p_b in CASES:
        a, b = float(norm.isf(p_a)), float(norm.isf(p_b))
        j = joint_tail(a, b)
        close(j, joint_tail(b, a), 'joint-tail symmetry', atol=5e-15)
        union = probability_union(p_a, p_b, j)
        if not 0 <= j <= min(p_a, p_b):
            raise ValueError('Joint probability violates an event bound')
        if not max(p_a, p_b) <= union <= min(1, p_a + p_b):
            raise ValueError('Union probability violates an event bound')
        phi = (j - p_a * p_b) / math.sqrt(p_a * (1 - p_a) * p_b * (1 - p_b))
        # Explicit named fields preserve the original CSV column order.
        rows.append(
            {
                'case': label,
                'rho': RHO,
                'cutoff_a_z': a,
                'cutoff_b_z': b,
                'p_a': p_a,
                'p_b': p_b,
                'joint': j,
                'union': union,
                'conditional_b_given_a': conditional_probability(j, p_a),
                'conditional_a_given_b': conditional_probability(j, p_b),
                'phi': phi,
            },
        )
    return rows


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator10 = Callable[[list[GridRow]], bool | str]


# Typed predicates for basic_grid: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyBasicGrid(NamedTuple):
    """Immutable named validators for basic grid."""

    post_01: _PolicyValidator10 = lambda result: not result or len(result) == 3


_DEAL_POLICY_09: Final[DealPolicyBasicGrid] = DealPolicyBasicGrid()


@dataclass(frozen=True, slots=True)
class DealPolicyBasicGridDerivedQuantities:
    """Typed derived quantities predicates."""

    post_02: _PolicyValidator10
    post_03: _PolicyValidator10
    post_04: _PolicyValidator10
    post_05: _PolicyValidator10
    post_10: _PolicyValidator10


_DEAL_POLICY_09_DERIVED_QUANTITIES: Final[
    DealPolicyBasicGridDerivedQuantities
] = DealPolicyBasicGridDerivedQuantities(
    post_02=(
        lambda result: (
            not result
            or tuple(row['cutoff_iq'] for row in result) == (133, 150, 164)
        )
    ),
    post_03=(
        lambda result: all(
            (
                row['grid_minus_published']
                == row['grid_joint'] - row['published_joint']
                for row in result
            ),
        )
    ),
    post_04=(
        lambda result: all(
            (
                row['grid_conditional']
                == row['grid_joint'] / row['grid_marginal']
                for row in result
            ),
        )
    ),
    post_05=(
        lambda result: all(
            (
                row['grid_div_rounded']
                == row['grid_joint'] / row['published_rounded_denominator']
                for row in result
            ),
        )
    ),
    post_10=(
        lambda result: all(
            (
                abs(
                    row['grid_joint']
                    - row['grid_conditional'] * row['grid_marginal'],
                )
                <= 1e-12
                for row in result
            ),
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyBasicGridBoundsAndDenominators:
    """Typed bounds and denominators predicates."""

    post_06: _PolicyValidator10
    post_07: _PolicyValidator10
    post_08: _PolicyValidator10
    post_09: _PolicyValidator10


_DEAL_POLICY_09_BOUNDS_AND_DENOMINATORS: Final[
    DealPolicyBasicGridBoundsAndDenominators
] = DealPolicyBasicGridBoundsAndDenominators(
    post_06=(
        lambda result: all(
            (
                row['grid_joint'] <= row['grid_marginal'] + 1e-13
                for row in result
            ),
        )
    ),
    post_07=(
        lambda result: all(
            (
                row['joint_continuous'] <= row['marginal_continuous'] + 1e-13
                for row in result
            ),
        )
    ),
    post_08=(lambda result: all(row['grid_marginal'] > 0 for row in result)),
    post_09=(
        lambda result: all(
            (row['published_rounded_denominator'] > 0 for row in result),
        )
    ),
)


# Contract: On return: the returned grid satisfies the maintained Towers
#   admission grid schema.
@deal.post(valid_grid)
# Contract: Allow only these declared Deal effects: network, stderr.
@deal.has('network', 'stderr')
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.closed_rho_grid_domain)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals the number of items in
#   GRID_FIELDS; and for every field in GRID_FIELDS, (field is an instance of
#   str; and field is truthy)).
@deal.pre(
    lambda: len(GRID_FIELDS) == 11
    and len(set(GRID_FIELDS)) == len(GRID_FIELDS)
    and all(
        isinstance(cast(object, field), str) and field for field in GRID_FIELDS
    ),
)
# Preserve the exact three BASIC cutoffs and the algebraic dependence
# of each published comparison and conditional ratio on its recorded
# unrounded joint/marginal values. The existing valid_grid
# postcondition rejects emptiness; a guarded length law avoids the
# static linter's intermediate empty-list abstraction.
# Contract: On return: if result is truthy, then the number of items in result
#   equals 3.
@deal.post(_DEAL_POLICY_09.post_01)
# Contract: On return: if result is truthy, then tuple((row['cutoff_iq'] for
#   row in result)) equals (133, 150, 164).
@deal.post(_DEAL_POLICY_09_DERIVED_QUANTITIES.post_02)
# Contract: On return: for every row in result, row['grid_minus_published']
#   equals row['grid_joint'] - row['published_joint'].
@deal.post(_DEAL_POLICY_09_DERIVED_QUANTITIES.post_03)
# Contract: On return: for every row in result, row['grid_conditional'] equals
#   row['grid_joint'] / row['grid_marginal'].
@deal.post(_DEAL_POLICY_09_DERIVED_QUANTITIES.post_04)
# Contract: On return: for every row in result, row['grid_div_rounded'] equals
#   row['grid_joint'] / row['published_rounded_denominator'].
@deal.post(_DEAL_POLICY_09_DERIVED_QUANTITIES.post_05)
# Independent probability-domain, schema, and reconstruction properties.
# Contract: On return: for every row in result, row['grid_joint'] is at most
#   row['grid_marginal'] + 1e-13.
@deal.post(_DEAL_POLICY_09_BOUNDS_AND_DENOMINATORS.post_06)
# Contract: On return: for every row in result, row['joint_continuous'] is at
#   most row['marginal_continuous'] + 1e-13.
@deal.post(_DEAL_POLICY_09_BOUNDS_AND_DENOMINATORS.post_07)
# Contract: On return: for every row in result, row['grid_marginal'] is greater
#   than 0.
@deal.post(_DEAL_POLICY_09_BOUNDS_AND_DENOMINATORS.post_08)
# Contract: On return: for every row in result,
#   row['published_rounded_denominator'] is greater than 0.
@deal.post(_DEAL_POLICY_09_BOUNDS_AND_DENOMINATORS.post_09)
# Contract: On return: for every row in result, the absolute value of
#   row['grid_joint'] - row['grid_conditional'] * row['grid_marginal'] is at
#   most 1e-12.
@deal.post(_DEAL_POLICY_09_DERIVED_QUANTITIES.post_10)
def basic_grid() -> list[GridRow]:
    """Reproduce Q..199 STEP .5 point sums in the published BASIC program.

    The omitted IQ-scale Jacobian and cell area are common to numerator and
    denominator, so they cancel in these ratios. This does not make the grid
    an exact continuous-tail integration.
    """
    iq = np.arange(1, 199.25, 0.5)
    x = ((iq - 100) * 0.0625)[:, None]
    y = x.T
    density = np.exp(
        np.divide(-(x * x - 2 * RHO * x * y + y * y), 2 * (1 - RHO * RHO)),
    )
    density /= 2 * math.pi * math.sqrt(1 - RHO * RHO)
    # The array is the binary64 grid of Gaussian density weights. Check
    # NumPy's opaque reduction result before normalizing any cell mass.
    total: object = cast(object, density.sum())
    if not finite_real(total) or total <= 0:
        raise ValueError('BASIC grid must have positive finite density mass')
    total = float(total)
    if len(iq) != 397 or density.size != 157609:
        raise ValueError(
            'BASIC grid dimensions do not match the specified loops',
        )
    rows: list[GridRow] = []
    for cutoff, rounded_p, published in (
        (133, 0.02, 0.0064061692),
        (150, 0.001, 0.00014748463),
        (164, 0.000030303, 2.6393845e-6),
    ):
        passes = iq >= cutoff
        grid_joint: object = cast(
            object, density[np.ix_(passes, passes)].sum(),
        )
        grid_marginal: object = cast(object, density[passes, :].sum())
        if not finite_real(grid_joint) or not finite_real(grid_marginal):
            raise ValueError('BASIC grid sums must be finite real numbers')
        grid_joint = float(grid_joint / total)
        grid_marginal = float(grid_marginal / total)
        a = (cutoff - 100) * 0.0625
        p = float(norm.sf(a))
        j = joint_tail(a, a)
        rows.append(
            {
                'cutoff_iq': cutoff,
                'marginal_continuous': p,
                'joint_continuous': j,
                'conditional_continuous': conditional_probability(j, p),
                'grid_joint': grid_joint,
                'grid_marginal': grid_marginal,
                'grid_conditional': conditional_probability(
                    grid_joint, grid_marginal,
                ),
                'published_rounded_denominator': rounded_p,
                'grid_div_rounded': conditional_probability(
                    grid_joint, rounded_p,
                ),
                'published_joint': published,
                'grid_minus_published': grid_joint - published,
            },
        )
    return rows


# Typed predicates for write_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
@dataclass(frozen=True, slots=True)
class DealPolicyWriteCsv:
    """Immutable named validators for write csv."""

    pre_01: Callable[
        [object, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    pre_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    ensure_01: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_03: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_04: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]


_DEAL_POLICY_10: Final[DealPolicyWriteCsv] = DealPolicyWriteCsv(
    pre_01=(lambda path, fields, rows: isinstance(path, Path)),
    pre_02=(lambda path, fields, rows: valid_fields_rows(rows, fields)),
    ensure_01=(lambda path, fields, rows, result: path.is_file()),
    ensure_02=(
        lambda path, fields, rows, result: next(
            csv.reader(io.StringIO(path.read_text(encoding='utf-8'))),
        )
        == list(fields)
    ),
    ensure_03=(
        lambda path, fields, rows, result: len(
            list(
                csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))),
            ),
        )
        == len(rows)
    ),
    ensure_04=(
        lambda path, fields, rows, result: list(
            csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))),
        )
        == [{field: str(row[field]) for field in fields} for row in rows]
    ),
    ensure_05=(
        lambda path, fields, rows, result: all(
            (
                len(record) == len(fields)
                for record in csv.reader(
                    io.StringIO(path.read_text(encoding='utf-8')),
                )
            ),
        )
    ),
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: valid_fields_rows(rows, fields) succeeds (returns a
#   truthy value).
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, write.
@deal.has('network', 'write')
# Contract: Permit only these exception types to escape: OSError, csv.Error.
@deal.raises(OSError, csv.Error)
# Retain the exact source schema and cell serialization in the
# independently inspectable on-disk CSV. Parsing the written bytes
# through the standard csv module also correctly handles embedded
# delimiters, quoted headers and multiline string fields.
# Contract: Input/output relation: path is an existing file.
@deal.ensure(_DEAL_POLICY_10.ensure_01)
# Contract: Input/output relation:
#   next(csv.reader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   list(fields).
@deal.ensure(_DEAL_POLICY_10.ensure_02)
# Contract: Input/output relation: the number of items in
#   list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   the number of items in rows.
@deal.ensure(_DEAL_POLICY_10.ensure_03)
# Contract: Input/output relation:
#   list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   [{field: str(row[field]) for field in fields} for row in rows].
@deal.ensure(_DEAL_POLICY_10.ensure_04)
# Contract: Input/output relation: for every record in
#   csv.reader(io.StringIO(path.read_text(encoding='utf-8'))), the number of
#   items in record equals the number of items in fields.
@deal.ensure(_DEAL_POLICY_10.ensure_05)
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
def write_csv(
    path: Path, fields: tuple[str, ...], rows: Sequence[Mapping[str, object]],
) -> None:
    """Serialize Towers reference rows using an explicit field-order contract.

    Create the data directory and write UTF-8 CSV with a reproducible
    canonical header.
    Never infer the schema from a potentially malformed first record.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# A CSV cell is checked independently from the file schema and row count.
# Keep malformed stored values within the body so their existing labeled
# errors, conversion order, and numeric tolerances remain unchanged.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyStoredCell:
    """Validate one exact label or finite numerical reference cell."""

    path: Callable[[object, str, Mapping[str, str], object], bool | str]
    field: Callable[[Path, object, Mapping[str, str], object], bool | str]
    row: Callable[[Path, str, object, object], bool | str]
    present: Callable[[Path, str, Mapping[str, str], object], bool | str]
    label: Callable[[Path, str, Mapping[str, str], object, None], bool | str]
    numeric: Callable[[Path, str, Mapping[str, str], object, None], bool | str]


_DEAL_POLICY_CSV_CELL: Final[DealPolicyVerifyStoredCell] = (
    DealPolicyVerifyStoredCell(
        path=lambda path, field, stored, value: isinstance(path, Path),
        field=lambda path, field, stored, value: (
            isinstance(field, str) and bool(field)
        ),
        row=lambda path, field, stored, value: isinstance(stored, Mapping),
        present=lambda path, field, stored, value: field in stored,
        label=lambda path, field, stored, value, result: (
            not isinstance(value, str) or stored.get(field) == value
        ),
        numeric=lambda path, field, stored, value, result: (
            isinstance(value, str)
            or finite_real(value) and field in stored
            and finite_real(float(stored[field]))
            and math.isclose(
                float(stored[field]), float(value),
                abs_tol=5e-14, rel_tol=2e-12,
            )
        ),
    )
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_CSV_CELL.path)
# Contract: Before call: (field is an instance of str; and field is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_CSV_CELL.field)
# Contract: Before call: stored is an instance of Mapping.
@deal.pre(_DEAL_POLICY_CSV_CELL.row)
# DictReader supplies every header key, even for a short input row.
# Contract: Before call: field belongs to stored.
@deal.pre(_DEAL_POLICY_CSV_CELL.present)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Input/output relation: if value is an instance of str, then
#   stored.get(field) equals value.
@deal.ensure(_DEAL_POLICY_CSV_CELL.label)
# Contract: Input/output relation: (value is an instance of str; or (value is
#   finite and real-valued; and field belongs to stored; and
#   float(stored[field]) is finite and real-valued; and float(stored[field])
#   agrees numerically with float(value) (abs_tol=5e-14, rel_tol=2e-12))).
@deal.ensure(_DEAL_POLICY_CSV_CELL.numeric)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Apply the same independent reference-model obligations as verify_csv.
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
def _verify_stored_cell(
    path: Path, field: str, stored: Mapping[str, str], value: object,
) -> None:
    """Check one CSV label or calibrated numerical observation.

    Missing cells and nonfinite values retain their original labeled errors.
    Numeric comparisons call the existing shared tolerance boundary rather
    than using a new approximate-equality implementation.
    """
    if isinstance(value, str):
        if stored[field] != value:
            raise ValueError(f'Mismatched row label in {path.name}')
    else:
        try:
            number = float(stored[field])
        except (TypeError, KeyError) as error:
            raise ValueError(f'Missing numeric CSV value: {field}') from error
        if not finite_real(number):
            raise ValueError(f'Non-finite CSV value: {field}')
        if not finite_real(value):
            raise ValueError(f'Invalid calculated numeric value: {field}')
        close(number, float(value), f'{path.name}: {field}')


# Typed predicates for verify_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyCsv:
    """Immutable named validators for verify csv."""

    pre_01: Callable[
        [object, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    pre_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]


_DEAL_POLICY_11: Final[DealPolicyVerifyCsv] = DealPolicyVerifyCsv(
    pre_01=(lambda path, fields, expected: isinstance(path, Path)),
    pre_02=(
        lambda path, fields, expected: valid_fields_rows(expected, fields)
    ),
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_11.pre_01)
# Contract: Before call: valid_fields_rows(expected, fields) succeeds (returns
#   a truthy value).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   csv.Error.
@deal.raises(OSError, ValueError, csv.Error)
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
def verify_csv(
    path: Path,
    fields: tuple[str, ...],
    expected: Sequence[Mapping[str, object]],
) -> None:
    """Compare a published Towers CSV with computed reference rows.

    Compare a published Towers CSV with independently computed
    reference rows.

    Check field order and numerical values for every admissions or grid record.
    Reject stale publication artifacts while preserving the original
    model assumptions.
    """
    with path.open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f'Unexpected CSV schema in {path.name}')
        actual = list(reader)
    if len(actual) != len(expected):
        raise ValueError(f'Unexpected row count in {path.name}')
    for stored, calculated in zip(actual, expected, strict=True):
        for field in fields:
            _verify_stored_cell(path, field, stored, calculated[field])


# Typed predicates for verify_known_results: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyKnownResults:
    """Immutable named validators for verify known results."""

    pre_01: Callable[[Sequence[AdmissionRow], Sequence[GridRow]], bool | str]
    pre_02: Callable[[Sequence[AdmissionRow], Sequence[GridRow]], bool | str]


_DEAL_POLICY_12: Final[DealPolicyVerifyKnownResults] = (
    DealPolicyVerifyKnownResults(
        pre_01=(lambda admissions, grid: valid_admissions(admissions)),
        pre_02=(lambda admissions, grid: valid_grid(grid)),
    )
)


# Contract: Before call: valid_admissions(admissions) succeeds (returns a
#   truthy value).
@deal.pre(_DEAL_POLICY_12.pre_01)
# Contract: Before call: grid satisfies the admission grid schema.
@deal.pre(_DEAL_POLICY_12.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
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
def verify_known_results(
    admissions: Sequence[AdmissionRow], grid: Sequence[GridRow],
) -> None:
    """Check published joint-tail benchmarks and historical BASIC-grid outputs.

    Verify the reference admission numbers rather than trusting a
    self-consistent CSV.
    Keep analytic Gaussian quadrature separate from the documented
    discrete approximation.
    """
    expected_joint = (
        0.006276274020528095,
        0.00015958919471554256,
        0.000002312497921350349,
        0.0006585888039150674,
    )
    for row, expected in zip(admissions, expected_joint, strict=True):
        close(row['joint'], expected, row['case'])
    close(
        admissions[0]['conditional_b_given_a'],
        0.31381370102640477,
        'equal 2% conditional',
    )
    close(
        admissions[3]['conditional_a_given_b'],
        0.6585888039150675,
        'mixed high-group conditional',
    )
    close(
        admissions[0]['phi'],
        0.29980989900653543,
        'dichotomized phi correlation',
    )
    close(
        admissions[0]['joint'] / admissions[0]['union'],
        0.1861085582402296,
        'both-pass share of union-eligible population',
    )
    if 0.0211 <= 0.02 + 0.001:
        raise ValueError(
            'The original mixed union should violate the union bound',
        )
    # Float64 reproduction is close to the printed legacy results, but does
    # not match all printed digits. Record the residual instead of hiding it.
    # Keep the discretized record separate from the earlier admission
    # record: these have different typed schemas and statistical meanings.
    for grid_row in grid:
        close(
            grid_row['grid_joint'],
            grid_row['published_joint'],
            'near-reproduction of published BASIC result',
            atol=0,
            rtol=3e-7,
        )
    a = float(norm.isf(0.05))
    close(joint_tail(a, a), 0.01959930097779461, 'equal top-5% cross-check')

    # Calibrate the complete two-test selection rule, rather than using a
    # 2% threshold on each component and assuming the union is also 2%.
    or_cutoff = brentq(
        lambda t: 2 * norm.sf(t) - joint_tail(t, t) - 0.02, 1, 4, xtol=1e-12,
    )
    and_cutoff = brentq(lambda t: joint_tail(t, t) - 0.02, 1, 4, xtol=1e-12)
    close(or_cutoff, 2.2700549290597922, '2%-overall OR cutoff', atol=2e-11)
    close(
        float(norm.sf(or_cutoff)),
        0.0116021252451422,
        'OR-calibrated marginal pass probability',
    )
    close(
        100 + 16 * or_cutoff,
        136.32087886495668,
        'OR-calibrated SD16 cutoff',
        atol=5e-10,
    )
    close(and_cutoff, 1.63698581434, '2%-overall AND cutoff', atol=1e-10)


# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, syscall.
@deal.has('network', 'read', 'write', 'stdout', 'stderr', 'syscall')
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   csv.Error, SystemExit.
@deal.raises(OSError, ValueError, csv.Error, SystemExit)
# Contract: Before call: sys.argv is an instance of list.
@deal.pre(lambda: isinstance(cast(object, sys.argv), list))
# Contract: Before call: for every argument in sys.argv, argument is an
#   instance of str.
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) for argument in sys.argv
    ),
)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(lambda: len(CASES) == 4)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(lambda: len({row[0] for row in CASES}) == len(CASES))
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(
    lambda: all(
        isinstance(cast(object, row[0]), str) and bool(row[0]) for row in CASES
    ),
)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(lambda: all(0 < row[1] < 1 for row in CASES))
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(lambda: all(0 < row[2] < 1 for row in CASES))
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.closed_rho_grid_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(
    lambda: len(ADMISSION_FIELDS) == 11 and len(set(ADMISSION_FIELDS)) == 11,
)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(lambda: len(GRID_FIELDS) == 11 and len(set(GRID_FIELDS)) == 11)
def main() -> None:
    """Run the reference verifier and optional deterministic CSV updates.

    Execute deterministic Towers recomputation, checks, and optional
    CSV updates.

    The command-line write mode is explicit so verification does not
    silently rewrite data.
    Exit unsuccessfully when a numerical benchmark or publication
    artifact is inconsistent.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--write', action='store_true', help='regenerate CSVs before checking',
    )
    args = _VerifierArguments()
    parser.parse_args(namespace=args)
    admissions = admission_rows()
    grid = basic_grid()
    files = (
        (
            ROOT.joinpath('data', 'admission_probabilities.csv'),
            ADMISSION_FIELDS,
            admissions,
        ),
        (ROOT.joinpath('data', 'followup_grid.csv'), GRID_FIELDS, grid),
    )
    for path, fields, rows in files:
        if args.write:
            write_csv(path, fields, rows)
        verify_csv(path, fields, rows)
    verify_known_results(admissions, grid)
    print(
        'Verified 4 nominal-cutoff cases with independent integrations, 3 '
        'BASIC-grid cases, and OR/AND calibration.',
    )
    print(
        'Legacy printed grid results agree within 3e-7 relative tolerance; '
        'residuals are recorded in the CSV.',
    )
    first = admissions[0]
    print(
        f"Equal top-2% tests: joint={first['joint']:.10f}, "
        f"union={first['union']:.10f}, "
        f"conditional={first['conditional_b_given_a']:.8f}",
    )
    print(
        'Mixed cutoffs: P(low pass | high pass)='
        f"{admissions[3]['conditional_a_given_b']:.8f}",
    )


# Compatibility aliases for earlier external callers of the now-public guards.
_finite = finite_real
_valid_fields_rows = valid_fields_rows
_valid_admissions = valid_admissions
_valid_grid = valid_grid


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

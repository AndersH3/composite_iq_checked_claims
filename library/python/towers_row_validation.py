"""Validate Towers admissions and BASIC-grid probability identities.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import finite_real
from library.python.towers_analytic import (
    ADMISSION_FIELDS,
    CASES,
    GRID_FIELDS,
    GRID_PROBABILITY_FIELDS,
    RHO,
)
from library.python.towers_row_schema import (
    _DEAL_POLICY_05,
    valid_fields_rows,
)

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
                            for field in GRID_PROBABILITY_FIELDS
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
        for field in GRID_PROBABILITY_FIELDS:
            value = row[field]
            if not finite_real(value) or not 0 <= value <= 1:
                return False
    return True

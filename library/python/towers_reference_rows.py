"""Generate analytic admission and BASIC-grid reference rows.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal
import numpy as np
from scipy.stats import norm

from library.python.numeric import finite_real
from library.python.statistics import AdmissionRow, GridRow
from library.python.towers_analytic import (
    _DEAL_POLICY_01,
    CASES,
    GRID_FIELDS,
    RHO,
    close,
    conditional_probability,
    joint_tail,
    probability_union,
)
from library.python.towers_row_validation import (
    valid_admissions,
    valid_grid,
)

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

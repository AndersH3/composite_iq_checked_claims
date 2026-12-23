"""Regression tests for the general n initial observations equal to a.

These exact rational certificates supplement, rather than replace, the
Gaussian conditional-regression proofs and the existing Dask grid.
Researcher/requester: Anders Hellström.
AI disclosure: OpenAI assisted the design and implementation of these tests.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final, NamedTuple, cast
from unittest import TestCase

import deal
import numpy as np
import pytest
from conftest import (
    SCALAR_APPROX,
    protected_history_intact,
    reference_inputs_intact,
)
from numpy.linalg import LinAlgError

from library.python.numeric import exact_python_int
from library.python.sequential import (
    admissible_equicorrelation,
    equal_initial_scores,
)

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]
type _PolicyValidator2 = Callable[
    [
        int,
        int,
        Fraction,
        Fraction,
        tuple[Fraction, Fraction, Fraction, Fraction],
    ],
    bool | str,
]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement(NamedTuple):
    """Immutable named validators for the following callable boundary."""

    guard_pre_protected_history: _PolicyValidator1 = lambda _: (
        protected_history_intact()
    )
    guard_pre_reference_inputs: _PolicyValidator1 = lambda _: (
        reference_inputs_intact()
    )
    guard_post_protected_history: _PolicyValidator1 = lambda result: (
        protected_history_intact()
    )
    guard_post_reference_inputs: _PolicyValidator1 = lambda result: (
        reference_inputs_intact()
    )
    # Typed predicates for

    # test_general_n_exact_values_and_gaussian_schur_complement; input and

    # result types mirror its signature.

    # Preserve the complete original lambda and its runtime argument names.
    r72_check_test_general_n_schur_complement_pre_02: _PolicyValidator2 = (
        lambda n, k, a, c, expected: exact_python_int(n) and n >= 1
    )
    r72_check_test_general_n_schur_complement_pre_03: _PolicyValidator2 = (
        lambda n, k, a, c, expected: exact_python_int(k) and k >= 1
    )
    r72_check_test_general_n_schur_complement_pre_04: _PolicyValidator2 = (
        lambda n, k, a, c, expected: type(a) is Fraction
    )
    r72_check_test_general_n_schur_complement_pre_05: _PolicyValidator2 = (
        lambda n, k, a, c, expected: type(c) is Fraction
    )
    r72_check_test_general_n_schur_complement_pre_06: _PolicyValidator2 = (
        lambda n, k, a, c, expected: -Fraction(1, n + k - 1) <= c <= 1
    )
    r72_check_test_general_n_schur_complement_pre_07: Callable[
        [int, int, Fraction, Fraction, object],
        bool | str,
    ] = lambda n, k, a, c, expected: (
        isinstance(expected, tuple)
        and len(cast(Sequence[object], expected)) == 4
    )
    r72_check_test_general_n_schur_complement_pre_09: _PolicyValidator2 = (
        lambda n, k, a, c, expected: expected[2] >= 0 and expected[3] >= 0
    )
    r72_check_test_general_n_schur_complement_pre_10: _PolicyValidator2 = (
        lambda n, k, a, c, expected: expected[3] <= expected[2]
    )
    r72_check_test_general_n_schur_complement_ensure_13: Callable[
        [
            int,
            int,
            Fraction,
            Fraction,
            tuple[Fraction, Fraction, Fraction, Fraction],
            None,
        ],
        bool | str,
    ] = lambda n, k, a, c, expected, result: result is None


_DEAL_POLICY_01: Final[
    DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement
] = DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement()


@dataclass(frozen=True, slots=True)
class DealPolicyGeneralNSchurChecks:
    """Typed collection and nested-scope predicate checks."""

    schur_complement_pre_08: _PolicyValidator2


_DEAL_POLICY_01_COLLECTION: Final[
    DealPolicyGeneralNSchurChecks
] = DealPolicyGeneralNSchurChecks(
    schur_complement_pre_08=(
        lambda n, k, a, c, expected: all(
            (type(value) is Fraction for value in expected),
        )
    ),
)


@pytest.mark.parametrize(
    'n,k,a,c,expected',
    [
        (
            1,
            10,
            Fraction(10, 3),
            Fraction(3, 5),
            (
                Fraction(2),
                Fraction(70, 33),
                Fraction(7, 11),
                Fraction(28, 121),
            ),
        ),
        (
            2,
            10,
            Fraction(10, 3),
            Fraction(3, 5),
            (
                Fraction(5, 2),
                Fraction(95, 36),
                Fraction(19, 30),
                Fraction(19, 144),
            ),
        ),
        (
            3,
            10,
            Fraction(10, 3),
            Fraction(3, 5),
            (
                Fraction(30, 11),
                Fraction(410, 143),
                Fraction(41, 65),
                Fraction(164, 1859),
            ),
        ),
        (
            5,
            10,
            Fraction(10, 3),
            Fraction(3, 5),
            (
                Fraction(50, 17),
                Fraction(470, 153),
                Fraction(47, 75),
                Fraction(188, 3825),
            ),
        ),
        (
            5,
            10,
            Fraction(10, 3),
            Fraction(0),
            (Fraction(0), Fraction(10, 9), Fraction(1, 15), Fraction(2, 45)),
        ),
        (
            5,
            10,
            Fraction(10, 3),
            Fraction(1),
            (Fraction(10, 3), Fraction(10, 3), Fraction(1), Fraction(0)),
        ),
        (
            5,
            10,
            Fraction(10, 3),
            Fraction(-1, 14),
            (Fraction(-5, 3), Fraction(0), Fraction(0), Fraction(0)),
        ),
        (
            1,
            1,
            Fraction(7, 3),
            Fraction(-1),
            (Fraction(-7, 3), Fraction(0), Fraction(0), Fraction(0)),
        ),
    ],
)
# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 1).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_02,
)
# Contract: Before call: (k has the exact built-in integer type; and k is at
#   least 1).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_03,
)
# Contract: Before call: the exact runtime type of a is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_04,
)
# Contract: Before call: the exact runtime type of c is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_05,
)
# Contract: Before call: c lies in [-Fraction(1, n + k - 1), 1].
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_06,
)
# Contract: Before call: (expected is an instance of tuple; and the number of
#   items in expected equals 4).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_07,
)
# Contract: Before call: for every value in expected, the exact runtime type of
#   value is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01_COLLECTION.schur_complement_pre_08,
)
# Contract: Before call: (expected[2] is at least 0; and expected[3] is at
#   least 0).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_09,
)
# Contract: Before call: expected[3] is at most expected[2].
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_10,
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Input/output relation: result is identical to None.
@deal.ensure(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_ensure_13,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Permit only these exception types to escape: AssertionError,
#   LinAlgError.
@deal.raises(AssertionError, LinAlgError)
# Contract: Allow only these declared Deal effects: read, import.
@deal.has('read', 'import')
def test_general_n_exact_values_and_gaussian_schur_complement(
    n: int,
    k: int,
    a: Fraction,
    c: Fraction,
    expected: tuple[Fraction, Fraction, Fraction, Fraction],
) -> None:
    """Check eight exact cases and an independent finite-matrix calculation."""
    _CHECK.assertTrue(admissible_equicorrelation(n, k, a, c))
    observed = equal_initial_scores(n, k, a, c)
    _CHECK.assertEqual(observed['initial_count'], n)
    _CHECK.assertEqual(observed['future_count'], k)
    _CHECK.assertEqual(observed['total_count'], n + k)
    # Explicit literal keys retain the distinct fields of SequentialMoments.
    _CHECK.assertEqual(
        (
            observed['next_prediction'],
            observed['inclusive_mean'],
            observed['population_variance'],
            observed['conditional_variance'],
        ),
        expected,
    )

    # For c<1 the observed block is positive definite, including when
    # the *full* covariance is singular at its negative lower endpoint.
    # At c=1 the observed block is rank one and must be treated on its
    # diagonal support, not inverted as if it were nonsingular.
    if c < 1:
        count = n + k
        # Keep this binary floating-point approximation distinct from
        # the exact rational correlations in the boundary oracle below.
        approximate_correlation = float(c)
        covariance = (1 - approximate_correlation) * np.eye(
            count,
        ) + approximate_correlation * np.ones((count, count))
        weights = np.full(count, 1.0 / count)
        cross_covariance = covariance[:n, :] @ weights
        regression = np.linalg.solve(covariance[:n, :n], cross_covariance)
        raw_mean: object = cast(
            object, np.dot(np.full(n, float(a)), regression),
        )
        if not isinstance(raw_mean, (float, np.float64)):
            raise AssertionError
        numerical_conditional_variance = float(
            weights @ covariance @ weights - cross_covariance @ regression,
        )
        _CHECK.assertEqual(
            float(raw_mean),
            SCALAR_APPROX(float(observed['inclusive_mean']), abs=2e-12),
        )
        _CHECK.assertEqual(
            numerical_conditional_variance,
            SCALAR_APPROX(float(observed['conditional_variance']), abs=2e-12),
        )
    else:
        _CHECK.assertEqual(observed['next_prediction'], a)
        _CHECK.assertEqual(observed['inclusive_mean'], a)
        _CHECK.assertEqual(observed['conditional_variance'], 0)


@pytest.mark.parametrize(
    'n,k,a,c,expected',
    [(
        5, 10, Fraction(10, 3), Fraction(3, 5),
        (
            Fraction(50, 17), Fraction(470, 153), Fraction(47, 75),
            Fraction(188, 3825),
        ),
    )],
)
# Contract: Before call: (n has the exact built-in integer type; and n is at
#   least 1).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_02,
)
# Contract: Before call: (k has the exact built-in integer type; and k is at
#   least 1).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_03,
)
# Contract: Before call: the exact runtime type of a is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_04,
)
# Contract: Before call: the exact runtime type of c is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_05,
)
# Contract: Before call: c lies in [-Fraction(1, n + k - 1), 1].
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_06,
)
# Contract: Before call: (expected is an instance of tuple; and the number of
#   items in expected equals 4).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_07,
)
# Contract: Before call: for every value in expected, the exact runtime type of
#   value is identical to Fraction.
@deal.pre(
    _DEAL_POLICY_01_COLLECTION.schur_complement_pre_08,
)
# Contract: Before call: (expected[2] is at least 0; and expected[3] is at
#   least 0).
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_09,
)
# Contract: Before call: expected[3] is at most expected[2].
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_10,
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
# Contract: Before call: the reference input files retain their recorded
#   integrity.
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
# Contract: Input/output relation: result is identical to None.
@deal.ensure(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_ensure_13,
)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
# Contract: Permit only these exception types to escape: AssertionError,
#   LinAlgError.
@deal.raises(AssertionError, LinAlgError)
# Contract: Allow only these declared Deal effects: read, import.
@deal.has('read', 'import')
def test_general_n_exact_singular_boundaries_and_invalid_domains(
    n: int,
    k: int,
    a: Fraction,
    c: Fraction,
    expected: tuple[Fraction, Fraction, Fraction, Fraction],
) -> None:
    """Check exact singular covariance bounds and reject malformed inputs."""
    _CHECK.assertEqual(
        equal_initial_scores(n, k, a, c)['inclusive_mean'], expected[1],
    )
    # Independent exact oracle for the seven correlation regions.
    # Exercise both singular endpoints and arbitrarily small rational
    # perturbations; a float-based predicate could round these away.
    epsilon = Fraction(1, 10**40)
    lower = -Fraction(1, n + k - 1)
    for exact_correlation, accepted in (
        (lower - epsilon, False),
        (lower, True),
        (lower + epsilon, True),
        (Fraction(0), True),
        (Fraction(1) - epsilon, True),
        (Fraction(1), True),
        (Fraction(1) + epsilon, False),
    ):
        _CHECK.assertIs(
            admissible_equicorrelation(n, k, a, exact_correlation),
            accepted,
        )
    _CHECK.assertTrue(admissible_equicorrelation(1, 1, a, Fraction(-1)))
    _CHECK.assertFalse(
        admissible_equicorrelation(1, 1, a, Fraction(-1) - epsilon),
    )
    # The count cap is legal exactly at one million observations.
    # This predicate performs scalar arithmetic, not matrix allocation.
    _CHECK.assertTrue(
        admissible_equicorrelation(999999, 1, a, -Fraction(1, 999999)),
    )
    bad_inputs = (
        (0, k, a, c),
        (n, 0, a, c),
        (True, k, a, c),
        (n, False, a, c),
        (n, k, float(a), c),
        (n, k, a, float(c)),
        (n, k, a, Fraction(11, 10)),
        (n, k, a, -Fraction(1, n + k - 1) - Fraction(1, 100)),
        (1_000_000, k, a, c),
    )
    # Deliberately exercise the untyped external caller boundary. The
    # exact same invalid argument tuples reach the real contracted
    # function; they are not converted into the declared domain.
    invoke_invalid = cast(Callable[..., object], equal_initial_scores)
    for args in bad_inputs:
        with pytest.raises(deal.PreContractError):
            invoke_invalid(*args)

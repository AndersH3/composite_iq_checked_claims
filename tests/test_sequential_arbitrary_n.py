"""Regression tests for the general n initial observations equal to a.

These exact rational certificates supplement, rather than replace, the
Gaussian conditional-regression proofs and the existing Dask grid.
Researcher/requester: Anders Hellström.
AI disclosure: OpenAI assisted the design and implementation of these tests.
"""

from collections.abc import Callable, Sequence
from fractions import Fraction as F
from typing import Final, NamedTuple, cast
from unittest import TestCase

import deal
import numpy as np
import pytest
from conftest import (
    protected_history_intact,
    reference_inputs_intact,
    scalar_approx,
)
from numpy.linalg import LinAlgError

from library.python.sequential import (
    admissible_equicorrelation,
    equal_initial_scores,
)

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]
type _PolicyValidator2 = (
    Callable[
        [int, int, F, F, tuple[F, F, F, F]], bool | str,
    ]
)


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement(NamedTuple):
    """Immutable named validators for the following callable boundary."""

    guard_pre_protected_history: _PolicyValidator1
    guard_pre_reference_inputs: _PolicyValidator1
    guard_post_protected_history: _PolicyValidator1
    guard_post_reference_inputs: _PolicyValidator1
    r72_check_test_general_n_schur_complement_pre_02: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_03: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_04: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_05: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_06: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_07: Callable[
        [int, int, F, F, object], bool | str,
    ]
    r72_check_test_general_n_schur_complement_pre_08: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_09: _PolicyValidator2
    r72_check_test_general_n_schur_complement_pre_10: _PolicyValidator2
    r72_check_test_general_n_schur_complement_ensure_13: Callable[
        [int, int, F, F, tuple[F, F, F, F], None], bool | str,
    ]


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator2,
        Callable[[int, int, F, F, object], bool | str], _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2,
        Callable[[int, int, F, F, tuple[F, F, F, F], None], bool | str],
    ]
] = (
    # guard_pre_protected_history
    (lambda _: protected_history_intact()),
    # guard_pre_reference_inputs
    (lambda _: reference_inputs_intact()),
    # guard_post_protected_history
    (lambda result: protected_history_intact()),
    # guard_post_reference_inputs
    (lambda result: reference_inputs_intact()),
    # Typed predicates for
    # test_general_n_exact_values_and_gaussian_schur_complement; input and
    # result types mirror its signature.
    # Preserve the complete original lambda and its runtime argument names.
    # r72_check_test_general_n_schur_complement_pre_02
    (
        lambda n, k, a, c, expected: type(n) is int and n >= 1
    ),
    # r72_check_test_general_n_schur_complement_pre_03
    (
        lambda n, k, a, c, expected: type(k) is int and k >= 1
    ),
    # r72_check_test_general_n_schur_complement_pre_04
    (
        lambda n, k, a, c, expected: type(a) is F
    ),
    # r72_check_test_general_n_schur_complement_pre_05
    (
        lambda n, k, a, c, expected: type(c) is F
    ),
    # r72_check_test_general_n_schur_complement_pre_06
    (
        lambda n, k, a, c, expected: -F(1, n + k - 1) <= c <= 1
    ),
    # r72_check_test_general_n_schur_complement_pre_07
    (
        lambda n, k, a, c, expected: isinstance(expected, tuple)
        and len(cast(Sequence[object], expected)) == 4
    ),
    # r72_check_test_general_n_schur_complement_pre_08
    (
        lambda n, k, a, c, expected: all(
            (type(value) is F for value in expected),
        )
    ),
    # r72_check_test_general_n_schur_complement_pre_09
    (
        lambda n, k, a, c, expected: expected[2] >= 0 and expected[3] >= 0
    ),
    # r72_check_test_general_n_schur_complement_pre_10
    (
        lambda n, k, a, c, expected: expected[3] <= expected[2]
    ),
    # r72_check_test_general_n_schur_complement_ensure_13
    (
        lambda n, k, a, c, expected, result: result is None
    ),
)


_DEAL_POLICY_01: Final[
    DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement
] = (
    DealPolicyTestGeneralNExactValuesAndGaussianSchurComplement(*_DEAL_ARGS_01)
)


@pytest.mark.parametrize(
    'n,k,a,c,expected',
    [
        (1, 10, F(10, 3), F(3, 5), (F(2), F(70, 33), F(7, 11), F(28, 121))),
        (
            2,
            10,
            F(10, 3),
            F(3, 5),
            (F(5, 2), F(95, 36), F(19, 30), F(19, 144)),
        ),
        (
            3,
            10,
            F(10, 3),
            F(3, 5),
            (F(30, 11), F(410, 143), F(41, 65), F(164, 1859)),
        ),
        (
            5,
            10,
            F(10, 3),
            F(3, 5),
            (F(50, 17), F(470, 153), F(47, 75), F(188, 3825)),
        ),
        (5, 10, F(10, 3), F(0), (F(0), F(10, 9), F(1, 15), F(2, 45))),
        (5, 10, F(10, 3), F(1), (F(10, 3), F(10, 3), F(1), F(0))),
        (5, 10, F(10, 3), F(-1, 14), (F(-5, 3), F(0), F(0), F(0))),
        (1, 1, F(7, 3), F(-1), (F(-7, 3), F(0), F(0), F(0))),
    ],
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_02,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_03,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_04,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_05,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_06,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_07,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_08,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_09,
)
@deal.pre(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_pre_10,
)
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_history)
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inputs)
@deal.ensure(
    _DEAL_POLICY_01.r72_check_test_general_n_schur_complement_ensure_13,
)
@deal.post(_DEAL_POLICY_01.guard_post_protected_history)
@deal.post(_DEAL_POLICY_01.guard_post_reference_inputs)
@deal.raises(AssertionError, LinAlgError)
@deal.has('read', 'import')
def test_general_n_exact_values_and_gaussian_schur_complement(
    n: int,
    k: int,
    a: F,
    c: F,
    expected: tuple[F, F, F, F],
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
        observed_covariance = covariance[:n, :n]
        cross_covariance = covariance[:n, :] @ weights
        start_scores = np.full(n, float(a))
        regression = np.linalg.solve(observed_covariance, cross_covariance)
        raw_mean: object = cast(object, np.dot(start_scores, regression))
        if not isinstance(raw_mean, (float, np.float64)):
            raise AssertionError
        numerical_mean = float(raw_mean)
        numerical_conditional_variance = float(
            weights @ covariance @ weights - cross_covariance @ regression,
        )
        _CHECK.assertEqual(
            numerical_mean,
            scalar_approx(float(observed['inclusive_mean']), abs=2e-12),
        )
        _CHECK.assertEqual(
            numerical_conditional_variance,
            scalar_approx(float(observed['conditional_variance']), abs=2e-12),
        )
    else:
        _CHECK.assertEqual(observed['next_prediction'], a)
        _CHECK.assertEqual(observed['inclusive_mean'], a)
        _CHECK.assertEqual(observed['conditional_variance'], 0)

    # Test rejection of count, value, type and covariance-domain violations.
    # n=5 is deliberately beyond the recorded n=1,2,3 Dask grid.
    if n == 5 and c == F(3, 5):
        # Independent exact oracle for the seven correlation regions.
        # Exercise both singular endpoints and arbitrarily small rational
        # perturbations; a float-based predicate could round these away.
        epsilon = F(1, 10**40)
        lower = -F(1, n + k - 1)
        for exact_correlation, accepted in (
            (lower - epsilon, False),
            (lower, True),
            (lower + epsilon, True),
            (F(0), True),
            (F(1) - epsilon, True),
            (F(1), True),
            (F(1) + epsilon, False),
        ):
            _CHECK.assertIs(
                admissible_equicorrelation(n, k, a, exact_correlation),
                accepted,
            )
        _CHECK.assertTrue(admissible_equicorrelation(1, 1, a, F(-1)))
        _CHECK.assertFalse(
            admissible_equicorrelation(1, 1, a, F(-1) - epsilon),
        )
        # The count cap is legal exactly at one million observations.
        # This predicate performs scalar arithmetic, not matrix allocation.
        _CHECK.assertTrue(
            admissible_equicorrelation(999999, 1, a, -F(1, 999999)),
        )
        bad_inputs = (
            (0, k, a, c),
            (n, 0, a, c),
            (True, k, a, c),
            (n, False, a, c),
            (n, k, float(a), c),
            (n, k, a, float(c)),
            (n, k, a, F(11, 10)),
            (n, k, a, -F(1, n + k - 1) - F(1, 100)),
            (1_000_000, k, a, c),
        )
        # Deliberately exercise the untyped external caller boundary. The
        # exact same invalid argument tuples reach the real contracted
        # function; they are not converted into the declared domain.
        invoke_invalid = cast(Callable[..., object], equal_initial_scores)
        for args in bad_inputs:
            with pytest.raises(deal.PreContractError):
                invoke_invalid(*args)

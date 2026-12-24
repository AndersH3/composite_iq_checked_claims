"""Check domain rejection and independent mathematical properties."""

import math
from collections.abc import Callable
from types import ModuleType
from typing import Final, NamedTuple, cast
from unittest import TestCase

import deal
import pytest
from conftest import (
    CONFTEST_PATH,
    DEV_REQUIREMENTS_PATH,
    HOEFLIN_THRESHOLDS_PATH,
    NUMERIC_LIBRARY_PATH,
    ROOT,
    SCALAR_APPROX,
    TOWERS_ADMISSIONS_PATH,
    HoeflinNumbers,
    TowersNumbers,
)
from hypothesis import example, given, settings
from hypothesis import strategies as st
from scipy.stats import norm
from test_contract_coverage import _DEAL_POLICY_TEST_GUARDS

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyTestVarianceRejectsInvalidDomain',
    'PROPERTY',
    'UNIT',
    '_CHECK',
    '_DEAL_POLICY_01',
    'test_conditional_rejects_invalid_domain',
    'test_corrected_hundred_test_threshold_and_stored_table',
    'test_independent_gaussian_tail_factorizes',
    'test_joint_tail_is_symmetric_and_bounded',
    'test_joint_tail_rejects_invalid_domain',
    'test_more_tests_reduce_required_mean_at_fixed_correlation',
    'test_one_test_is_unaffected_by_intertest_correlation',
    'test_threshold_rejects_invalid_quantile',
    'test_union_matches_independent_finite_set_counting',
    'test_union_rejects_impossible_probabilities',
    'test_variance_between_independent_and_identical_limits',
    'test_variance_rejects_invalid_domain',
]

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()

PROPERTY = settings(max_examples=40, derandomize=True, deadline=None)
UNIT = st.floats(
    min_value=0, max_value=1, allow_nan=False, allow_infinity=False,
)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyTestVarianceRejectsInvalidDomain(NamedTuple):
    """Immutable named validators for test variance rejects invalid domain."""

    pre_analyses_hoeflin_ferg_rify_calculations_py_file: _PolicyValidator1 = (
        lambda _: ROOT.joinpath(
            'analyses',
            'hoeflin-ferguson',
            'scripts',
            'verify_calculations.py',
        ).is_file()
    )
    pre_towers_verifier_py_file: _PolicyValidator1 = lambda _: ROOT.joinpath(
        'analyses',
        'towers-multiple-test-admissions',
        'scripts',
        'verify_calculations.py',
    ).is_file()
    pre_analyses_hoeflin_ferg__data_thresholds_csv_file: _PolicyValidator1 = (
        lambda _: HOEFLIN_THRESHOLDS_PATH.is_file()
    )
    pre_towers_admission_csv_file: _PolicyValidator1 = lambda _: (
        TOWERS_ADMISSIONS_PATH.is_file()
    )
    pre_towers_followup_grid_csv_file: _PolicyValidator1 = lambda _: (
        ROOT.joinpath(
            'analyses',
            'towers-multiple-test-admissions',
            'data',
            'followup_grid.csv',
        ).is_file()
    )
    pre_library_python_numeric_py_file: _PolicyValidator1 = lambda _: (
        NUMERIC_LIBRARY_PATH.is_file()
    )
    pre_tests_conftest_py_file: _PolicyValidator1 = lambda _: (
        CONFTEST_PATH.is_file()
    )
    pre_requirements_dev_txt_file: _PolicyValidator1 = lambda _: (
        DEV_REQUIREMENTS_PATH.is_file()
    )
    pre_property_example_budget: _PolicyValidator1 = lambda _: (
        PROPERTY.max_examples == 40
    )
    pre_property_deterministic: _PolicyValidator1 = lambda _: (
        PROPERTY.derandomize is True
    )
    pre_analyses_hoeflin_ferguson_readme_md_file: _PolicyValidator1 = (
        lambda _: ROOT.joinpath(
            'analyses',
            'hoeflin-ferguson',
            'README.md',
        ).is_file()
    )
    pre_analyses_hoeflin_ferg_site_iq_analysis_tex_file: _PolicyValidator1 = (
        lambda _: ROOT.joinpath(
            'analyses',
            'hoeflin-ferguson',
            'composite_iq_analysis.tex',
        ).is_file()
    )
    pre_analyses_hoeflin_ferguson_data_directory: _PolicyValidator1 = (
        lambda _: ROOT.joinpath(
            'analyses',
            'hoeflin-ferguson',
            'data',
        ).is_dir()
    )


_DEAL_POLICY_01: Final[DealPolicyTestVarianceRejectsInvalidDomain] = (
    DealPolicyTestVarianceRejectsInvalidDomain()
)


@pytest.mark.parametrize(
    'n,rho',
    [
        (0, 0.6),
        (-1, 0.6),
        (1_000_001, 0.6),
        (True, 0.6),
        (1.5, 0.6),
        (3, -0.1),
        (3, 1.1),
        (3, math.nan),
        (3, math.inf),
        (3, True),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_variance_rejects_invalid_domain(
    hoeflin: ModuleType,
    n: int | float,
    rho: float,
) -> None:
    """Reject sample sizes and correlations outside the Gaussian domain.

    Reject sample-size and correlation values outside the Gaussian
    variance domain.

    Parametrized invalid cases must raise Deal's runtime precondition error.
    No numerical threshold may be produced from an inadmissible covariance.
    """
    # Deliberately cross the static int domain with a fractional count.
    # This one dynamic call tests runtime rejection, not a valid typed call.
    candidate: object = cast(object, hoeflin.variance_factor)
    if not callable(candidate):
        raise AssertionError
    with pytest.raises(deal.PreContractError):
        candidate(n, rho)


@pytest.mark.parametrize('quantile', [-1.0, 10.1, math.nan, math.inf, True])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_threshold_rejects_invalid_quantile(
    hoeflin: HoeflinNumbers,
    quantile: float,
) -> None:
    """Reject invalid quantiles before computing Hoeflin thresholds.

    Reject invalid quantiles before computing the Hoeflin component
    threshold.

    The required positive finite upper-tail cutoff is part of the model domain.
    Assert a genuine Deal precondition failure rather than a late math
    exception.
    """
    with pytest.raises(deal.PreContractError):
        hoeflin.mean_threshold(3, 0.6, quantile)


@PROPERTY
@given(n=st.integers(1, 1_000_000), rho=UNIT)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_variance_between_independent_and_identical_limits(
    hoeflin: HoeflinNumbers,
    n: int,
    rho: float,
) -> None:
    """Bound composite variance by independent and fully shared limits.

    Bound composite variance between independent and completely
    shared limits.

    For the maintained nonnegative-correlation model, the factor must be
    finite and ordered.
    Check the exact interpolation law over the parametrized sample counts.
    """
    factor = hoeflin.variance_factor(n, rho)
    _CHECK.assertTrue(1 / n - 2e-15 <= factor <= 1 + 2e-15)
    _CHECK.assertLessEqual(rho - 2e-15, factor)
    _CHECK.assertEqual(
        hoeflin.variance_factor(n, 0.0),
        SCALAR_APPROX(1 / n, abs=2e-15),
    )
    _CHECK.assertEqual(
        hoeflin.variance_factor(n, 1.0),
        SCALAR_APPROX(1.0, abs=2e-15),
    )


@PROPERTY
@given(n=st.integers(1, 500_000), extra=st.integers(1, 500_000), rho=UNIT)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_more_tests_reduce_required_mean_at_fixed_correlation(
    hoeflin: HoeflinNumbers,
    n: int,
    extra: int,
    rho: float,
) -> None:
    """Check monotonic improvement as an equal-weight battery gains more tests.

    At fixed admissible correlation and tail quantile, the threshold
    cannot increase.
    This regression guards the composite variance denominator and
    square-root direction.
    """
    _CHECK.assertLessEqual(
        hoeflin.mean_threshold(n + extra, rho, 4.753424308822899),
        hoeflin.mean_threshold(n, rho, 4.753424308822899) + 2e-14,
    )


@PROPERTY
@given(
    rho=UNIT, quantile=st.floats(0, 10, allow_nan=False, allow_infinity=False),
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_one_test_is_unaffected_by_intertest_correlation(
    hoeflin: HoeflinNumbers,
    rho: float,
    quantile: float,
) -> None:
    """Verify that a single standardized result has unit variance.

    Intertest correlation is irrelevant when the battery contains one score.
    Its mean threshold must therefore equal the requested
    standard-normal quantile.
    """
    _CHECK.assertEqual(
        hoeflin.variance_factor(1, rho),
        SCALAR_APPROX(1.0, abs=2e-15),
    )
    _CHECK.assertEqual(
        hoeflin.mean_threshold(1, rho, quantile),
        SCALAR_APPROX(quantile, abs=2e-14),
    )


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_corrected_hundred_test_threshold_and_stored_table(
    hoeflin: HoeflinNumbers,
) -> None:
    """Reproduce the corrected hundred-test Hoeflin threshold and report table.

    Independently calculate the extreme Gaussian tail and IQ-scale
    transformation.
    Reject stale data rows, mistaken independent-sample scaling, or
    roundoff drift.
    """
    z = hoeflin.mean_threshold(100, 0.6, float(norm.isf(1e-6)))
    _CHECK.assertEqual(z, SCALAR_APPROX(3.69423953831691, abs=2e-13))
    _CHECK.assertFalse(math.isclose(z, 3.71, abs_tol=0.001))
    rows = hoeflin.thresholds()
    hoeflin.verify_csv(rows)
    hoeflin.verify_source_values(rows)
    hoeflin.verify_examples()


@pytest.mark.parametrize(
    'p_a,p_b,joint',
    [
        (0.2, 0.3, -0.1),
        (0.2, 0.3, 0.4),
        (0.8, 0.8, 0.5),
        (math.nan, 0.2, 0),
        (0.2, math.inf, 0),
        (True, 0.2, 0),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_union_rejects_impossible_probabilities(
    towers: TowersNumbers,
    p_a: float,
    p_b: float,
    joint: float,
) -> None:
    """Reject impossible marginals and intersections for two selection events.

    Require a feasible joint mass relative to both component probabilities.
    Deal preconditions must fail before inclusion-exclusion returns
    invalid evidence.
    """
    with pytest.raises(deal.PreContractError):
        towers.probability_union(p_a, p_b, joint)


@pytest.mark.parametrize(
    'joint,marginal',
    [
        (0, 0),
        (0.3, 0.2),
        (-0.1, 0.2),
        (math.nan, 0.2),
        (0.1, math.inf),
        (False, 0.2),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_conditional_rejects_invalid_domain(
    towers: TowersNumbers,
    joint: float,
    marginal: float,
) -> None:
    """Reject undefined or impossible conditional admission probabilities.

    The conditioning marginal must be positive and its joint event feasible.
    Verify that invalid denominators trigger the established runtime contract.
    """
    with pytest.raises(deal.PreContractError):
        towers.conditional_probability(joint, marginal)


@PROPERTY
@given(a=st.sets(st.integers(0, 15)), b=st.sets(st.integers(0, 15)))
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_union_matches_independent_finite_set_counting(
    towers: TowersNumbers,
    a: set[int],
    b: set[int],
) -> None:
    """Verify inclusion-exclusion using explicit finite-set cardinalities.

    Exact intersections and unions on a finite universe provide an
    independent oracle.
    Compare the numerical probability formula against combinatorial counting.
    """
    # Dyadic probabilities avoid ambiguity at floating Frechet boundaries.
    value = towers.probability_union(len(a) / 16, len(b) / 16, len(a & b) / 16)
    _CHECK.assertEqual(value, len(a | b) / 16)
    if a:
        _CHECK.assertEqual(
            towers.conditional_probability(len(a & b) / 16, len(a) / 16),
            len(a & b) / len(a),
        )


@pytest.mark.parametrize(
    'a,b,rho',
    [
        (math.nan, 1, 0.7),
        (1, math.inf, 0.7),
        (9, 1, 0.7),
        (1, 1, 1.0),
        (1, 1, -0.951),
        (True, 1, 0.7),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_joint_tail_rejects_invalid_domain(
    towers: TowersNumbers,
    a: float,
    b: float,
    rho: float,
) -> None:
    """Reject nonfinite cutoffs and inadmissible Gaussian correlations.

    Strict covariance positivity is required for the quadrature's denominator.
    Ensure invalid inputs fail Deal checks instead of generating
    spurious tails.
    """
    with pytest.raises(deal.PreContractError):
        towers.joint_tail(a, b, rho)


@PROPERTY
@given(
    a=st.floats(0, 4, allow_nan=False, allow_infinity=False),
    b=st.floats(0, 4, allow_nan=False, allow_infinity=False),
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_independent_gaussian_tail_factorizes(
    towers: TowersNumbers,
    a: float,
    b: float,
) -> None:
    """Verify that independent Gaussian upper tails factorize.

    Verify that zero correlation yields a product of two Gaussian
    upper tails.

    The SciPy survival functions serve as an independent closed-form
    comparison.
    This catches a sign or quadrant error in bivariate integration.
    """
    _CHECK.assertEqual(
        towers.joint_tail(a, b, 0.0),
        SCALAR_APPROX(norm.sf(a) * norm.sf(b), abs=1e-14),
    )


@PROPERTY
@given(
    a=st.floats(0, 4, allow_nan=False, allow_infinity=False),
    b=st.floats(0, 4, allow_nan=False, allow_infinity=False),
    rho=st.floats(-0.5, 0.8, allow_nan=False, allow_infinity=False),
)
# Native R86 exposed QUADPACK warnings at the nearly zero rho boundary.
# Test the reported positive case and its negative counterpart explicitly.
@example(a=0.0, b=0.328125, rho=2.998520040214315e-307)
@example(a=0.0, b=0.328125, rho=-2.998520040214315e-307)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read.
@deal.has('stdout', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'scripts', 'verify_calculations.py') is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_analyses_hoeflin_ferg_rify_calculations_py_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'scripts', 'verify_calculations.py') is
#   an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_verifier_py_file,
)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_admission_csv_file,
)
# Contract: Before call: ROOT.joinpath('analyses',
#   'towers-multiple-test-admissions', 'data', 'followup_grid.csv') is an
#   existing file.
@deal.pre(
    _DEAL_POLICY_01.pre_towers_followup_grid_csv_file,
)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_library_python_numeric_py_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_tests_conftest_py_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_requirements_dev_txt_file)
# Contract: Before call: PROPERTY.max_examples equals 40.
@deal.pre(_DEAL_POLICY_01.pre_property_example_budget)
# Contract: Before call: PROPERTY.derandomize is identical to True.
@deal.pre(_DEAL_POLICY_01.pre_property_deterministic)
def test_joint_tail_is_symmetric_and_bounded(
    towers: TowersNumbers,
    a: float,
    b: float,
    rho: float,
) -> None:
    """Check exchangeability and Fréchet bounds for Gaussian joint exceedance.

    Swapping the cutoffs must preserve probability at fixed correlation.
    The joint mass remains between zero and the smaller marginal survival mass.
    """
    result = towers.joint_tail(a, b, rho)
    _CHECK.assertEqual(
        result,
        SCALAR_APPROX(towers.joint_tail(b, a, rho), abs=1e-14),
    )
    _CHECK.assertTrue(0 <= result <= min(norm.sf(a), norm.sf(b)) + 1e-14)

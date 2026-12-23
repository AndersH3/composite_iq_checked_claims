"""Check domain rejection and independent mathematical properties."""

import csv
import math
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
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
    protected_history_intact,
    reference_inputs_intact,
)
from hypothesis import example, given, settings
from hypothesis import strategies as st
from scipy.stats import norm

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

    pre_protected_history: _PolicyValidator1 = lambda _: (
        protected_history_intact()
    )
    post_protected_history: _PolicyValidator1 = lambda result: (
        protected_history_intact()
    )
    post_reference_inputs: _PolicyValidator1 = lambda result: (
        reference_inputs_intact()
    )
    post_returns_none: _PolicyValidator1 = lambda result: result is None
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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


@pytest.mark.parametrize(
    'p_a,p_b,expected',
    [
        (0.02, 0.02, 0.006276274020528095),
        (0.02, 0.001, 0.0006585888039150674),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
def test_admission_reference_overlaps(
    towers: TowersNumbers,
    p_a: float,
    p_b: float,
    expected: float,
) -> None:
    """Compare Towers admission overlaps with independent numeric anchors.

    Compare selected Towers admission overlaps to independent numeric
    anchors.

    Translate each marginal probability into its normal survival cutoff.
    Evaluate the maintained positive-correlation bivariate probability
    accurately.
    """
    result = towers.joint_tail(float(norm.isf(p_a)), float(norm.isf(p_b)), 0.7)
    _CHECK.assertEqual(result, SCALAR_APPROX(expected, abs=1e-14))


# Typed predicates for test_higher_correlation_increases_mixed_overlap;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
def test_higher_correlation_increases_mixed_overlap(
    towers: TowersNumbers,
) -> None:
    """Test the expected positive dependence of Gaussian exceedance events.

    Hold both selection thresholds fixed while increasing the correlation.
    Guard against a reversed Plackett derivative or integration orientation.
    """
    a, b = float(norm.isf(0.02)), float(norm.isf(0.001))
    results = [towers.joint_tail(a, b, r) for r in (0.3, 0.5, 0.7, 0.9)]
    _CHECK.assertTrue(all((left < right for left, right in pairwise(results))))


# Typed predicates for test_towers_reference_csvs; input and result
# types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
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
def test_towers_reference_csvs(
    towers: TowersNumbers,
) -> None:
    """Verify published Towers admission and grid CSVs by recalculation.

    Verify that published Towers admission and grid CSVs match
    recalculation.

    The analytic tail and historical BASIC grid are independent
    reference forms.
    Reject altered field order, stale rows, and unexplained numeric
    differences.
    """
    admissions, grid = towers.admission_rows(), towers.basic_grid()
    # Independent table-level provenance and arithmetic laws: these
    # guards fail even if a stale CSV happens to contain plausible totals.
    _CHECK.assertEqual(
        [row['case'] for row in admissions],
        [label for label, _, _ in towers.CASES],
    )
    _CHECK.assertTrue(all(row['rho'] == towers.RHO for row in admissions))
    _CHECK.assertTrue(
        all(
            (
                row['union'] == row['p_a'] + row['p_b'] - row['joint']
                for row in admissions
            ),
        ),
    )
    _CHECK.assertEqual([row['cutoff_iq'] for row in grid], [133, 150, 164])
    _CHECK.assertTrue(
        all(
            (
                row['grid_minus_published']
                == row['grid_joint'] - row['published_joint']
                for row in grid
            ),
        ),
    )
    _CHECK.assertTrue(
        all(
            (
                row['grid_conditional']
                == row['grid_joint'] / row['grid_marginal']
                for row in grid
            ),
        ),
    )
    # Negative controls: the admissions validator must reject individually
    # corrupted correlations, feasible-mass bounds and derived probabilities.
    _CHECK.assertTrue(towers.valid_admissions(admissions))
    # Cardinality errors must reject the table without a zip exception.
    _CHECK.assertFalse(towers.valid_admissions([]))
    _CHECK.assertFalse(towers.valid_admissions(admissions[:-1]))
    _CHECK.assertFalse(
        towers.valid_admissions([*admissions, dict(admissions[-1])]),
    )
    bad_value: object
    for field, bad_value in (
        ('rho', 0.6),
        ('joint', admissions[0]['p_a'] + 0.001),
        ('union', admissions[0]['union'] + 0.001),
        (
            'conditional_b_given_a',
            admissions[0]['conditional_b_given_a'] + 0.1,
        ),
        (
            'conditional_a_given_b',
            admissions[0]['conditional_a_given_b'] + 0.1,
        ),
        ('joint', 'not-a-number'),
        ('joint', float('nan')),
        ('union', float('inf')),
        ('conditional_b_given_a', -0.01),
        ('conditional_a_given_b', 1.01),
        ('phi', -1.01),
        ('phi', 1.01),
        ('phi', float('nan')),
    ):
        invalid: list[dict[str, object]] = [dict(row) for row in admissions]
        invalid[0][field] = bad_value
        _CHECK.assertFalse(towers.valid_admissions(invalid), field)
    towers.verify_csv(
        towers.ROOT / 'data/admission_probabilities.csv',
        towers.ADMISSION_FIELDS,
        admissions,
    )
    towers.verify_csv(
        towers.ROOT / 'data/followup_grid.csv', towers.GRID_FIELDS, grid,
    )
    towers.verify_known_results(admissions, grid)

    # The explicit reason validator must allow the documented ValueError
    # with omitted tolerances, rather than producing an argument-binding
    # or ReasonContractError from the validator itself.
    with pytest.raises(ValueError, match='default-tolerance mismatch'):
        towers.close(1.0, 1.1, 'default-tolerance mismatch')
    # Reach the same exception reason with both keyword-only tolerances
    # overridden by verify_known_results, without invalidating the grid
    # schema or writing new reference data.
    bad_grid = [row.copy() for row in grid]
    bad_grid[0]['published_joint'] += 0.001
    bad_grid[0]['grid_minus_published'] = (
        bad_grid[0]['grid_joint'] - bad_grid[0]['published_joint']
    )
    _CHECK.assertTrue(towers.valid_grid(bad_grid))
    with pytest.raises(
        ValueError, match='near-reproduction of published BASIC result',
    ):
        towers.verify_known_results(admissions, bad_grid)


@pytest.mark.parametrize('kernel', ['variance', 'conditional'])
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: Allow only these declared Deal effects: stdout, stderr, read,
#   write, import, global, random, time.
@deal.has(
    'stdout', 'stderr', 'read', 'write', 'import', 'global', 'random', 'time',
)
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
def test_deal_generated_contract_cases(
    hoeflin: HoeflinNumbers,
    towers: TowersNumbers,
    kernel: str,
) -> None:
    """Exercise Deal-generated inputs on both maintained report validators.

    Check contracted Hoeflin variance and Towers event probability functions.
    Prevent successful random cases from masking invalid-domain
    precondition handling.
    """
    # Exercise deal's own generator/introspection as well as direct Hypothesis.
    function: Callable[..., float]
    kwargs: dict[str, st.SearchStrategy[int] | st.SearchStrategy[float]]
    if kernel == 'variance':
        function = hoeflin.variance_factor
        kwargs = {'n': st.integers(1, 1_000_000), 'rho': UNIT}
    else:
        function = towers.conditional_probability
        kwargs = {
            'joint': UNIT,
            'marginal': st.floats(
                1e-5, 1, allow_nan=False, allow_infinity=False,
            ),
        }
    cases = list(
        deal.cases(
            function,
            count=25,
            kwargs=kwargs,
            seed=20261031,
            settings=settings(max_examples=25, database=None, deadline=None),
        ),
    )
    _CHECK.assertTrue(cases)
    for case in cases:
        result: object = cast(object, case())
        if not (
            isinstance(result, (int, float)) and not isinstance(
                result, bool,
            )
        ):
            raise AssertionError
        _CHECK.assertTrue(math.isfinite(result) and 0 <= result <= 1)


@pytest.mark.parametrize(
    'value,expected',
    [
        (None, False),
        ('0.5', False),
        (False, False),
        (True, False),
        (complex(1, 2), False),
        (math.nan, False),
        (math.inf, False),
        (-math.inf, False),
        (0, True),
        (-11, True),
        (0.25, True),
        (10**500, False),
    ],
)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: Allow only these declared Deal effects: read.
@deal.has('read')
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
def test_legacy_finite_number_guards_reject_invalid_types(
    hoeflin: HoeflinNumbers,
    towers: TowersNumbers,
    value: object,
    expected: bool,
) -> None:
    """Both original model scripts must reject non-finite input categories."""
    _CHECK.assertIs(hoeflin.finite_real(value), expected)
    _CHECK.assertIs(towers.finite_real(value), expected)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, global,
#   import.
@deal.has('read', 'write', 'global', 'import')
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
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'README.md') is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferguson_readme_md_file)
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson',
#   'composite_iq_analysis.tex') is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferg_site_iq_analysis_tex_file)
# Contract: Before call: ROOT.joinpath('analyses', 'hoeflin-ferguson', 'data')
#   is an existing directory.
@deal.pre(_DEAL_POLICY_01.pre_analyses_hoeflin_ferguson_data_directory)
def test_legacy_hoeflin_csv_writer_retains_exact_twelve_digit_rows(
    hoeflin: HoeflinNumbers,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Write only into a temporary path and independently parse every field."""
    destination = tmp_path / 'thresholds.csv'
    monkeypatch.setattr(hoeflin, 'CSV_PATH', destination)
    rows = hoeflin.thresholds()
    # The predicate accepts both supported outer containers and rejects
    # malformed external objects without evaluating unsafe postconditions.
    _CHECK.assertTrue(hoeflin.valid_rows(rows))
    _CHECK.assertTrue(hoeflin.valid_rows(tuple(rows)))
    # Deliberately heterogeneous invalid inputs cross an object boundary.
    invalid_rows: tuple[object, ...] = (
        None,
        1,
        'invalid',
        {},
        [],
        [None, *rows[1:]],
        [(rows[0][0], 'not numeric', rows[0][2]), *rows[1:]],
        [(rows[0][0], rows[0][1], float('nan')), *rows[1:]],
        [(rows[0][0], rows[0][1], rows[0][2] + 1), *rows[1:]],
    )
    for bad_rows in invalid_rows:
        _CHECK.assertIs(hoeflin.valid_rows(bad_rows), False)
    hoeflin.write_csv(rows)
    with destination.open(newline='', encoding='utf-8') as stream:
        stored = list(csv.reader(stream))
    _CHECK.assertEqual(stored[0], list(hoeflin.FIELDS))
    _CHECK.assertEqual(
        stored[1:],
        [[name, f'{z:.12f}', f'{score:.12f}'] for name, z, score in rows],
    )
    _CHECK.assertEqual(len(stored), len(rows) + 1)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_01.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_01.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_01.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, import.
@deal.has('read', 'write', 'import')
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
def test_legacy_towers_csv_writer_preserves_quoted_rows_and_field_order(
    towers: TowersNumbers,
    tmp_path: Path,
) -> None:
    """Exercise csv.DictWriter with a real embedded delimiter/newline."""
    path = tmp_path / 'quoted-original-model.csv'
    fields = ('case', 'rho', 'source notes')
    records: list[dict[str, str | float]] = [
        {'case': 'first,case', 'rho': 0.25, 'source notes': 'two\nlines'},
        {'case': 'second', 'rho': 0.5, 'source notes': 'has,comma'},
    ]
    # Both supported outer containers use the shared schema guard.
    _CHECK.assertTrue(towers.valid_fields_rows(records, fields))
    _CHECK.assertTrue(towers.valid_fields_rows(tuple(records), fields))
    _CHECK.assertTrue(towers.valid_fields_rows([], fields))
    # Deliberately heterogeneous invalid inputs cross an object boundary.
    invalid_rows: tuple[object, ...] = (
        None,
        'invalid',
        [None],
        [dict[str, object]()],
        [{'case': 'first', 'rho': True, 'source notes': ''}],
        [{'case': 'first', 'rho': float('inf'), 'source notes': ''}],
    )
    for bad_rows in invalid_rows:
        _CHECK.assertIs(towers.valid_fields_rows(bad_rows, fields), False)
    bad_fields: object
    for bad_fields in (None, (), ('case', 'case'), ('',), (1,)):
        _CHECK.assertIs(towers.valid_fields_rows(records, bad_fields), False)

    # Model-specific numerical checks remain separate from generic CSV shape.
    admissions = towers.admission_rows()
    grid = towers.basic_grid()
    _CHECK.assertTrue(towers.valid_admissions(tuple(admissions)))
    _CHECK.assertTrue(towers.valid_grid(tuple(grid)))
    for bad_rows in (
        None,
        [],
        [None, *admissions[1:]],
        [dict(admissions[0], joint='not numeric'), *admissions[1:]],
    ):
        _CHECK.assertIs(towers.valid_admissions(bad_rows), False)
    bad_grid: object
    for bad_grid in (
        None,
        [],
        [None, *grid[1:]],
        [dict(grid[0], grid_joint='not numeric'), *grid[1:]],
        [dict(grid[0], published_joint='not numeric'), *grid[1:]],
        [
            dict(grid[0], published_rounded_denominator='not numeric'),
            *grid[1:],
        ],
    ):
        _CHECK.assertIs(towers.valid_grid(bad_grid), False)
    towers.write_csv(path, fields, records)
    with path.open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        _CHECK.assertEqual(reader.fieldnames, list(fields))
        _CHECK.assertEqual(
            list(reader),
            [
                {column: str(row[column]) for column in fields}
                for row in records
            ],
        )

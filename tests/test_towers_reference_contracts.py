"""Check Towers numerical references and legacy verifier output.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import csv
import math
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import cast

import deal
import pytest
from conftest import (
    SCALAR_APPROX,
    HoeflinNumbers,
    TowersNumbers,
)
from hypothesis import settings
from hypothesis import strategies as st
from scipy.stats import norm
from test_contract_coverage import _DEAL_POLICY_TEST_GUARDS
from test_numeric_contracts import (
    _CHECK,
    _DEAL_POLICY_01,
    UNIT,
)


@pytest.mark.parametrize(
    'p_a,p_b,expected',
    [
        (0.02, 0.02, 0.006276274020528095),
        (0.02, 0.001, 0.0006585888039150674),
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
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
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
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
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
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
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
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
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

"""Audit decorators as syntax, rather than trusting mentions in text."""

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple
from unittest import TestCase

import deal
import pytest
from conftest import (
    AGENT_POLICY_PATH,
    CONFTEST_PATH,
    CONTRACT_AUDITOR_PATH,
    CONTRACT_NEGATIVE_PATH,
    CONTRACT_WORKFLOW_PATH,
    COVERAGE_TEST_PATH,
    DEV_REQUIREMENTS_PATH,
    DIVISION_PROBE_PATH,
    NUMERIC_LIBRARY_PATH,
    PROVENANCE_SOURCE_PATH,
    ROOT,
    SIMULATION_SOURCE_PATH,
    STATIC_LINT_PATH,
    STATISTICS_LIBRARY_PATH,
    CoverageChecker,
    protected_history_intact,
    reference_inputs_intact,
)

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyCoverageTestGuards(NamedTuple):
    """Protect source coverage, historical inputs, and audit infrastructure."""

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
    pre_coverage_checker: _PolicyValidator1 = lambda _: (
        CONTRACT_AUDITOR_PATH.is_file()
    )
    pre_lint_checker: _PolicyValidator1 = lambda _: STATIC_LINT_PATH.is_file()
    pre_negative_fixture: _PolicyValidator1 = lambda _: (
        CONTRACT_NEGATIVE_PATH.is_file()
    )
    pre_division_fixture: _PolicyValidator1 = lambda _: (
        DIVISION_PROBE_PATH.is_file()
    )
    pre_coverage_tests: _PolicyValidator1 = lambda _: (
        COVERAGE_TEST_PATH.is_file()
    )
    pre_conftest: _PolicyValidator1 = lambda _: CONFTEST_PATH.is_file()
    pre_contract_workflow: _PolicyValidator1 = lambda _: (
        CONTRACT_WORKFLOW_PATH.is_file()
    )
    pre_agent_policy: _PolicyValidator1 = lambda _: AGENT_POLICY_PATH.is_file()
    pre_dev_requirements: _PolicyValidator1 = lambda _: (
        DEV_REQUIREMENTS_PATH.is_file()
    )
    pre_numeric_library: _PolicyValidator1 = lambda _: (
        NUMERIC_LIBRARY_PATH.is_file()
    )
    pre_statistics_library: _PolicyValidator1 = lambda _: (
        STATISTICS_LIBRARY_PATH.is_file()
    )
    pre_simulation_source: _PolicyValidator1 = lambda _: (
        SIMULATION_SOURCE_PATH.is_file()
    )
    pre_provenance_source: _PolicyValidator1 = lambda _: (
        PROVENANCE_SOURCE_PATH.is_file()
    )


_DEAL_POLICY_TEST_GUARDS: Final[DealPolicyCoverageTestGuards] = (
    DealPolicyCoverageTestGuards()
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
# Contract: Allow only these declared Deal effects: read, write, stdout,
#   stderr, import.
@deal.has('read', 'write', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_coverage_finds_a_missing_function_contract(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Reject a source function that has no actual Deal decorators.

    Create an isolated bad module and check the auditor identifies its
    name and line.
    The check must use parsed syntax, not incidental mentions of a contract.
    """
    path = tmp_path / 'missing.py'
    path.write_text('import deal\n\ndef unchecked(value):\n    return value\n')
    report = coverage_checker.audit_file(path)
    _CHECK.assertIs(report['imports_deal'], True)
    _CHECK.assertTrue(
        report['function_count'] == 1 and report['contract_count'] == 0,
    )
    _CHECK.assertEqual(
        [row['name'] for row in report['missing']],
        ['unchecked'],
    )
    _CHECK.assertFalse(report['module_documented'])
    _CHECK.assertEqual(
        [row['name'] for row in report['undocumented']],
        ['unchecked'],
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
# Contract: Allow only these declared Deal effects: read, write, stdout,
#   stderr, import.
@deal.has('read', 'write', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_comments_and_strings_are_not_counted_as_contracts(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Ensure comments and quoted text cannot spoof a Deal decorator.

    The fixture contains decorator-looking prose but no real Deal import.
    A parser-based audit must therefore report zero applicable contracts.
    """
    path = tmp_path / 'mentions.py'
    path.write_text(
        '''"""import deal
@deal.post(lambda result: result > 0)
"""
# @deal.pre(lambda value: value > 0)
def unchecked(value):
    return value
''',
    )
    report = coverage_checker.audit_file(path)
    _CHECK.assertTrue(
        report['imports_deal'] is False and report['contract_count'] == 0,
    )
    _CHECK.assertEqual(
        [row['name'] for row in report['missing']],
        ['unchecked'],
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
# Contract: Allow only these declared Deal effects: read, write, stdout,
#   stderr, import.
@deal.has('read', 'write', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_import_alias_is_recognized_but_five_decorators_are_insufficient(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Check aliased Deal imports without weakening the fifteen-contract floor.

    The checker must recognize valid alias syntax and still reject
    insufficient coverage.
    This prevents implementation-specific import spelling from bypassing
    the gate.
    """
    path = tmp_path / 'aliased.py'
    path.write_text(
        'import deal as contracts\n\n@contracts.post(lambda result: '
        'isinstance(result, int))\n'
        '@contracts.post(lambda result: result > 0)\n'
        '@contracts.post(lambda result: result <= 1)\n'
        '@contracts.raises()\n@contracts.has()\n'
        'def checked():\n    return 1\n',
    )
    report = coverage_checker.audit_file(path)
    _CHECK.assertIs(report['imports_deal'], True)
    _CHECK.assertTrue(
        report['function_count'] == 1 and report['contract_count'] == 5,
    )
    _CHECK.assertEqual(report['missing'], [])
    _CHECK.assertEqual(len(report['insufficient']), 1)
    _CHECK.assertEqual(report['insufficient'][0]['distinct_contract_count'], 5)
    _CHECK.assertIs(report['insufficient_file'], True)
    _CHECK.assertEqual(report['file_distinct_contract_count'], 5)
    # Check the exact AST classification boundaries, not just aggregated
    # counts: only direct imported Deal attribute calls qualify.
    is_deal = coverage_checker.is_contract
    _CHECK.assertTrue(
        is_deal(
            ast.parse('contracts.post(lambda result: True)', mode='eval').body,
            {'contracts'},
        ),
    )
    _CHECK.assertFalse(
        is_deal(
            ast.parse('not_deal.post(lambda result: True)', mode='eval').body,
            {'contracts'},
        ),
    )
    _CHECK.assertFalse(
        is_deal(
            ast.parse('post(lambda result: True)', mode='eval').body,
            {'contracts'},
        ),
    )
    _CHECK.assertFalse(
        is_deal(
            ast.parse(
                'contracts.wrapped.post(lambda x: True)', mode='eval',
            ).body,
            {'contracts'},
        ),
    )
    _CHECK.assertFalse(
        is_deal(
            ast.parse("'@contracts.post'", mode='eval').body, {'contracts'},
        ),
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
# Contract: Allow only these declared Deal effects: read, write, stdout,
#   stderr, import.
@deal.has('read', 'write', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_coverage_checks_nested_functions(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Require coverage for named nested functions, not only module-level APIs.

    A local function remains an executable Python boundary even when
    enclosed in another.
    The AST traversal must report its missing or insufficient decorators.
    """
    path = tmp_path / 'nested.py'
    path.write_text(
        'import deal\n\n@deal.post(lambda result: callable(result))\n'
        "@deal.post(lambda result: result.__name__ == 'unchecked_inner')\n"
        '@deal.post(lambda result: result() == 1)\n'
        '@deal.raises()\n@deal.has()\n'
        'def checked_outer():\n    def unchecked_inner():\n        return 1\n'
        '    return unchecked_inner\n',
    )
    report = coverage_checker.audit_file(path)
    _CHECK.assertTrue(
        report['function_count'] == 2 and report['contract_count'] == 5,
    )
    _CHECK.assertEqual(
        [row['name'] for row in report['missing']],
        ['unchecked_inner'],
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
# Contract: Allow only these declared Deal effects: read, syscall, time,
#   stdout, stderr, import.
@deal.has('read', 'syscall', 'time', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_every_repository_python_function_has_a_real_contract(
    coverage_checker: CoverageChecker,
) -> None:
    """Audit tracked Python sources against canonical Deal requirements.

    Audit every tracked Python source against the canonical Deal
    requirements.

    Require at least fifteen distinct decorator contracts per applicable
    function.
    Exclude neither production Dask tasks nor maintained tests from the
    inventory.
    """
    files = coverage_checker.python_files(ROOT)
    _CHECK.assertTrue(files)
    # Preserve strengthened contracts in maintained Python numerical,
    # Dask and core validation interfaces; retired sources are excluded.
    # List canonical definition names, not backwards-compatible aliases;
    # public-interface renames must update this independent inventory.
    targeted = {
        'analyses/hoeflin-ferguson/scripts/verify_calculations.py': {
            'write_csv',
        },
        'library/python/hoeflin_thresholds.py': {
            'variance_factor', 'mean_threshold', 'positive_ratio',
            'valid_rows', 'thresholds',
        },
        (
            'analyses/towers-multiple-test-admissions/scripts/'
            'verify_calculations.py'
        ): {
            'probability_union',
            'conditional_probability',
            'valid_fields_rows',
            'valid_admissions',
            'valid_grid',
            'admission_rows',
            'basic_grid',
            'write_csv',
        },
        'verification/contract_ast.py': {'is_contract', 'audit_function'},
        'verification/default_policy_ast.py': {'default_policy_members'},
        'library/python/numeric.py': {
            'exact_python_int', 'finite_real', 'parse_random_seeds',
        },
        'verification/check_contract_coverage.py': {
            'audit_file',
            'python_files',
        },
        'reporting/content_provenance.py': {'digest', 'dump'},
        'library/python/statistics_schema.py': {'sample_identifiers'},
        'library/python/statistics_moments.py': {'moment_result'},
        'library/python/statistics_events.py': {'event_result'},
        'library/python/statistics_pooling.py': {'pool_rows'},
        'reporting/simulate.py': {
            'reference_data', 'checked_reference_joint',
            '_campaign_arguments', '_campaign_graph',
            '_compute_campaign_manifest',
        },
        'reporting/assets.py': {'write_assets'},
    }
    import_only = {
        'library/__init__.py',
        'library/python/__init__.py',
        'reporting/statistics.py',
        # Reviewed interface-only owner: three runtime-checkable Protocols.
        'tests/fixture_interfaces.py',
        # Reviewed interface-only parser namespace, moved byte-for-byte.
        'reporting/simulation_arguments.py',
        'library/python/statistics.py',
    }
    for path in files:
        report = coverage_checker.audit_file(path)
        relpath = path.relative_to(ROOT).as_posix()
        _CHECK.assertTrue(
            report['module_documented'],
            (path, 'missing file-purpose docstring'),
        )
        _CHECK.assertTrue(
            not report['undocumented'],
            (path, report['undocumented']),
        )
        # A module with no named function has no Deal contracts to attach.
        # Reject any other source that silently becomes import-only:
        # every new exception requires an explicit source-ownership review.
        if not report['function_count']:
            _CHECK.assertIn(relpath, import_only, relpath)
            _CHECK.assertEqual(report['contract_count'], 0)
            continue
        _CHECK.assertTrue(report['imports_deal'], path)
        _CHECK.assertTrue(
            not report['missing'],
            (path, report['missing']),
        )
        _CHECK.assertTrue(
            not report['insufficient'],
            (path, report['insufficient']),
        )
        _CHECK.assertTrue(
            not report['duplicated'],
            (path, report['duplicated']),
        )
        _CHECK.assertTrue(
            not report['insufficient_file'],
            (path, report['file_distinct_contract_count']),
        )
        _CHECK.assertTrue(report['file_distinct_contract_count'] >= 15, path)
        _CHECK.assertEqual(report['minimum_file_contracts'], 15)
        _CHECK.assertEqual(report['minimum_contracts'], 15)
        counts = {
            entry['name']: entry['distinct_contract_count']
            for entry in report['function_contracts']
        }
        _CHECK.assertTrue(
            all(count >= 15 for count in counts.values()), (path, counts),
        )
        _CHECK.assertTrue(report['contract_count'] > 0, path)
        target_names = targeted.get(path.relative_to(ROOT).as_posix(), set())
        _CHECK.assertTrue(target_names <= counts.keys(), path)
        _CHECK.assertTrue(
            all(counts[name] >= 15 for name in target_names), (path, counts),
        )


@pytest.mark.parametrize('count', (0, 1, 5, 10, 14, 15, 16, 17))
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, import.
@deal.has('read', 'write', 'import')
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_contract_floor_accepts_fifteen_or_more_distinct_decorators(
    coverage_checker: CoverageChecker, tmp_path: Path, count: int,
) -> None:
    """Accept fifteen or more distinct decorators, not an exact count.

    Accept fifteen or more distinct decorators without requiring an
    exact count.

    Construct several small, fully parsed source files around the mandatory
    boundary and reject counts below fifteen while allowing larger numbers.
    The rule is a lower bound, never a quota or an upper limit.
    """
    path = tmp_path / 'floor.py'
    declarations = [
        '@deal.has()',
        '@deal.raises()',
        '@deal.pre(lambda value: type(value) is int)',
        '@deal.pre(lambda value: 0 <= value <= 4)',
        '@deal.ensure(lambda value, result: result == value + 1)',
        '@deal.post(lambda result: type(result) is int)',
        '@deal.post(lambda result: 1 <= result <= 5)',
        '@deal.ensure(lambda value, result: result > value)',
    ]
    declarations.extend(
        f'@deal.ensure(lambda value, result, bound={i}: result >= bound)'
        for i in range(10)
    )
    path.write_text(
        'import deal\n'
        + '\n'.join(declarations[:count])
        + '\ndef checked(value):\n    return value + 1\n',
    )
    report = coverage_checker.audit_file(path)
    _CHECK.assertIs(bool(report['insufficient']), count < 15)
    _CHECK.assertEqual(report['minimum_contracts'], 15)
    _CHECK.assertIs(report['insufficient_file'], count < 15)
    _CHECK.assertEqual(report['contract_count'], count)
    _CHECK.assertEqual(
        report['function_contracts'][0]['distinct_contract_count'],
        count,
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
# Contract: Allow only these declared Deal effects: read, write, import.
@deal.has('read', 'write', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_aggregate_contracts_never_mask_below_minimum_functions(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """A 15-contract aggregate cannot mask two below-15 callables."""
    path = tmp_path / 'aggregate.py'
    decorators = [
        '@deal.raises()',
        '@deal.has()',
        '@deal.post(lambda result: isinstance(result, int))',
        '@deal.post(lambda result: result == 1)',
        '@deal.post(lambda result: result >= 0)',
        '@deal.post(lambda result: result <= 1)',
        '@deal.post(lambda result: result != 0)',
        '@deal.post(lambda result: result in (1,))',
    ]
    for last in (7, 8):
        parts = ['import deal', '']
        for name, count in (('first', 7), ('second', last)):
            parts.extend(decorators[:count])
            parts.extend([f'def {name}():', '    return 1', ''])
        path.write_text('\n'.join(parts), encoding='utf-8')
        report = coverage_checker.audit_file(path)
        _CHECK.assertEqual(report['function_count'], 2)
        _CHECK.assertEqual(len(report['insufficient']), 2)
        _CHECK.assertFalse(report['duplicated'])
        _CHECK.assertEqual(report['file_distinct_contract_count'], 7 + last)
        _CHECK.assertIs(report['insufficient_file'], last == 7)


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
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_duplicate_aliases_and_whitespace_do_not_meet_the_floor(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Reject equivalent contracts despite incidental syntax changes."""
    path = tmp_path / 'duplicates.py'
    path.write_text(
        'import deal\nimport deal as contracts\n'
        '@deal.post(lambda result: result > 0)\n'
        '@contracts.post(lambda result: result  >  0)\n'
        '@deal.post(lambda result: isinstance(result, int))\n'
        '@deal.raises()\n@deal.has()\n'
        'def checked():\n    return 1\n',
    )
    report = coverage_checker.audit_file(path)
    _CHECK.assertEqual(report['contract_count'], 5)
    (row,) = report['function_contracts']
    _CHECK.assertEqual(row['distinct_contract_count'], 4)
    _CHECK.assertEqual(row['duplicate_contract_count'], 1)
    _CHECK.assertEqual(report['insufficient'], [row])
    _CHECK.assertIs(report['insufficient_file'], True)
    _CHECK.assertEqual(report['duplicated'], [row])

    # A closed predicate must not evade duplicate detection by changing only
    # its unused lambda signature or by accepting arbitrary keyword arguments.
    closed = tmp_path / 'closed_lambda_duplicates.py'
    closed.write_text(
        'import deal\n'
        '@deal.pre(lambda: 1 == 1)\n'
        '@deal.pre(lambda *args, **kwargs: 1 == 1)\n'
        '@deal.post(lambda result: result is True)\n'
        'def checked():\n    return True\n',
    )
    closed_report = coverage_checker.audit_file(closed)
    (closed_row,) = closed_report['function_contracts']
    _CHECK.assertEqual(closed_row['duplicate_contract_count'], 1)
    _CHECK.assertEqual(closed_row['distinct_contract_count'], 2)
    _CHECK.assertEqual(closed_report['duplicated'], [closed_row])

    # Moving a closed predicate into a Final annotated lambda does not
    # manufacture a new obligation. Compare the same body through two
    # names and one inline declaration.
    named = tmp_path / 'named_lambda_duplicates.py'
    named.write_text(
        'from collections.abc import Callable\nfrom typing import '
        'Final\nimport deal\n'
        'first: Final[Callable[[object], bool]] = lambda _: 1 == 1\n'
        'second: Final[Callable[[object], bool]] = lambda _: 1 == 1\n'
        '@deal.pre(first)\n@deal.pre(second)\n@deal.pre(lambda _: 1 == 1)\n'
        'def checked(value):\n    return value\n',
        encoding='utf-8',
    )
    named_report = coverage_checker.audit_file(named)
    (named_row,) = named_report['function_contracts']
    _CHECK.assertEqual(named_row['contract_count'], 3)
    _CHECK.assertEqual(named_row['distinct_contract_count'], 1)
    _CHECK.assertEqual(named_row['duplicate_contract_count'], 2)
    _CHECK.assertEqual(named_report['duplicated'], [named_row])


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
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_grouped_policy_duplicates_and_identity_boundaries(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Reject unknown policy members and preserve async identity checks."""
    # Separately named fields still carry the original lambda obligation.
    # A frozen typed policy must not manufacture distinct contracts.
    grouped = tmp_path / 'grouped_lambda_duplicates.py'
    grouped.write_text(
        'from collections.abc import Callable\n'
        'from dataclasses import dataclass\nfrom typing import Final\n'
        'import deal\n@dataclass(frozen=True, slots=True)\n'
        'class DealPolicyProbe:\n'
        '    first: Callable[[object], bool]\n'
        '    second: Callable[[object], bool]\n'
        '_DEAL_POLICY_PROBE: Final[DealPolicyProbe] = DealPolicyProbe(\n'
        '    first=lambda _: 1 == 1, second=lambda _: 1 == 1,\n'
        ')\n@deal.pre(_DEAL_POLICY_PROBE.first)\n'
        '@deal.pre(_DEAL_POLICY_PROBE.second)\n'
        '@deal.pre(lambda _: 1 == 1)\n'
        'def checked(value):\n    return value\n',
        encoding='utf-8',
    )
    grouped_report = coverage_checker.audit_file(grouped)
    (grouped_row,) = grouped_report['function_contracts']
    _CHECK.assertEqual(grouped_row['contract_count'], 3)
    _CHECK.assertEqual(grouped_row['distinct_contract_count'], 1)
    _CHECK.assertEqual(grouped_row['duplicate_contract_count'], 2)
    _CHECK.assertEqual(grouped_report['duplicated'], [grouped_row])
    # Unknown fields and bindings are hard failures, not novel identities.
    grouped.write_text(
        grouped.read_text(encoding='utf-8').replace(
            '_DEAL_POLICY_PROBE.second)', '_DEAL_POLICY_PROBE.absent)',
        ),
        encoding='utf-8',
    )
    with pytest.raises(ValueError, match='Unresolved Deal policy member'):
        coverage_checker.audit_file(grouped)

    # Preserve lambda defaults but ignore diagnostic-only message differences.
    # Async callables must receive exactly the same structural audit.
    boundaries = tmp_path / 'identity_boundaries.py'
    boundaries.write_text(
        'import deal as d\n'
        '@d.pre(lambda unused=1: True)\n'
        '@d.pre(lambda unused=2: True)\n'
        '@d.post(lambda result: result is True, message="first")\n'
        '@d.post(lambda result: result is True, message="second")\n'
        '@d.post(lambda result: result is True, message="first")\n'
        'async def checked():\n'
        '    """Return true from this asynchronous audit fixture."""\n'
        '    return True\n',
        encoding='utf-8',
    )
    boundary_report = coverage_checker.audit_file(boundaries)
    (boundary_row,) = boundary_report['function_contracts']
    _CHECK.assertEqual(boundary_row['name'], 'checked')
    _CHECK.assertIs(boundary_row['documented'], True)
    _CHECK.assertEqual(boundary_row['contract_count'], 5)
    _CHECK.assertEqual(boundary_row['distinct_contract_count'], 3)
    _CHECK.assertEqual(boundary_row['duplicate_contract_count'], 2)
    _CHECK.assertEqual(boundary_report['duplicated'], [boundary_row])
    _CHECK.assertEqual(boundary_report['insufficient'], [boundary_row])


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: read, syscall, time,
#   stdout, stderr, import.
@deal.has('read', 'syscall', 'time', 'stdout', 'stderr', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_empty_python_inventory_cannot_establish_coverage(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Ensure the repository-wide audit cannot pass vacuously on no files.

    An empty or inaccessible source inventory must raise a validation error.
    This protects the verification result from incomplete repository
    enumeration.
    """
    with pytest.raises(ValueError):
        coverage_checker.python_files(tmp_path)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, syscall.
@deal.has('read', 'write', 'syscall')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
def test_python_source_enumeration_rejects_ignored_and_outside_files(
    coverage_checker: CoverageChecker, tmp_path: Path,
) -> None:
    """Retain deterministic regular Python sources in fallback scans."""
    first = tmp_path / 'first.py'
    nested = tmp_path / 'nested' / 'second.py'
    ignored = tmp_path / '__pycache__' / 'ignored.py'
    for path in (first, nested, ignored):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('pass\n', encoding='utf-8')
    report = coverage_checker.python_files(tmp_path)
    _CHECK.assertEqual(report, [first, nested])
    _CHECK.assertTrue(
        all(
            (
                path.is_file()
                and path.is_relative_to(tmp_path)
                and (not path.is_symlink())
                for path in report
            ),
        ),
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
# Contract: Allow only these declared Deal effects: read, write, import.
@deal.has('read', 'write', 'import')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_checker)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_checker)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_negative_fixture)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_division_fixture)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_coverage_tests)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_conftest)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_contract_workflow)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_agent_policy)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_dev_requirements)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_numeric_library)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_statistics_library)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_simulation_source)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_provenance_source)
@pytest.mark.parametrize('defaulted', [False, True])
def test_tuple_policy_preserves_lambda_identity(
    coverage_checker: CoverageChecker, tmp_path: Path, defaulted: bool,
) -> None:
    """Reject duplicates and malformed defaulted or positional policies.

    Compare two named fields and one inline expression to ensure three
    copies of the same predicate count once. A positional policy needs
    matching typed argument slots; a defaulted policy forbids overrides.
    """
    path = tmp_path / 'tuple_policy.py'
    source = (
        'from collections.abc import Callable\n'
        'from typing import Final, NamedTuple\nimport deal\n'
        'class DealPolicyProbe(NamedTuple):\n'
        '    """Typed predicates for the original result."""\n'
        '    positive: Callable[[int], bool]\n'
        '    repeated: Callable[[int], bool]\n'
        '_DEAL_ARGS_PROBE: Final[tuple[Callable[[int], bool], '
        'Callable[[int], bool]]] = (\n'
        '    lambda result: result > 0, lambda result: result > 0,\n'
        ')\n_DEAL_POLICY_PROBE: Final[DealPolicyProbe] = '
        'DealPolicyProbe(*_DEAL_ARGS_PROBE)\n'
        '@deal.post(_DEAL_POLICY_PROBE.positive)\n'
        '@deal.post(_DEAL_POLICY_PROBE.repeated)\n'
        '@deal.post(lambda result: result > 0)\n'
        'def checked():\n    return 1\n'
    )
    if defaulted:
        source = (
            source[:source.index('    positive:')]
            + (
                '    positive: Callable[[int], bool] = '
                'lambda result: result > 0\n'
            )
            + (
                '    repeated: Callable[[int], bool] = '
                'lambda result: result > 0\n'
            )
            + source[source.index('_DEAL_POLICY_PROBE: Final'):].replace(
                'DealPolicyProbe(*_DEAL_ARGS_PROBE)',
                'DealPolicyProbe()',
            )
        )
    path.write_text(source, encoding='utf-8')
    report = coverage_checker.audit_file(path)
    (row,) = report['function_contracts']
    _CHECK.assertEqual(row['contract_count'], 3)
    _CHECK.assertEqual(row['distinct_contract_count'], 1)
    _CHECK.assertEqual(row['duplicate_contract_count'], 2)
    _CHECK.assertEqual(report['duplicated'], [row])
    # Independently invalidate the constructor, annotation, and field lookup.
    malformed = (
        (
            ('DealPolicyProbe()', 'DealPolicyProbe(lambda result: False)'),
            (
                'DealPolicyProbe()',
                'DealPolicyProbe(positive=lambda result: False)',
            ),
            ('    repeated: Callable[[int], bool] = lambda result: result > 0',
             '    repeated: Callable[[int], bool]'),
            ('    repeated: Callable[[int], bool] = lambda result: result > 0',
             '    shadow = 1'),
        )
        if defaulted else (
            ('*_DEAL_ARGS_PROBE)', '*other)'),
            ('bool]]] =', 'str]]] ='),
            ('lambda result: result > 0, lambda result: result > 0,',
             'lambda result: result > 0,'),
        )
    )
    for original, replacement in (
        *malformed,
        ('_DEAL_POLICY_PROBE.positive)', '_DEAL_POLICY_PROBE.absent)'),
    ):
        path.write_text(
            source.replace(original, replacement), encoding='utf-8',
        )
        with pytest.raises(ValueError):
            coverage_checker.audit_file(path)

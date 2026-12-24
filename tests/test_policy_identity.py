"""Verify grouped policy identity and source-inventory rejection.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

from pathlib import Path

import deal
import pytest
from conftest import (
    CoverageChecker,
)
from test_contract_coverage import (
    _CHECK,
    _DEAL_POLICY_TEST_GUARDS,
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

    # Imported fields have the same structural identity as their original
    # literal expression; imports cannot manufacture countable contracts.
    imported = tmp_path / 'imported_policy.py'
    source = (
        'import deal\n'
        'from test_contract_coverage import _DEAL_POLICY_TEST_GUARDS\n'
        '@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)\n'
        '@deal.post(lambda result: result is None)\n'
        'def checked():\n    return None\n'
    )
    imported.write_text(source, encoding='utf-8')
    result = coverage_checker.audit_file(imported)
    (imported_row,) = result['function_contracts']
    _CHECK.assertEqual(imported_row['contract_count'], 2)
    _CHECK.assertEqual(imported_row['distinct_contract_count'], 1)
    for invalid in (
        source.replace('post_returns_none)', 'absent)'),
        source.replace('test_contract_coverage', 'unowned_module'),
        source.replace(
            'import _DEAL_POLICY_TEST_GUARDS',
            'import _DEAL_POLICY_TEST_GUARDS as different',
        ),
        source + '_DEAL_POLICY_TEST_GUARDS = object()\n',
    ):
        imported.write_text(invalid, encoding='utf-8')
        with pytest.raises(ValueError):
            coverage_checker.audit_file(imported)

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

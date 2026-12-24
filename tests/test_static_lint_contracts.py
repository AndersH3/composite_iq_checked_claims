"""Exercise native lint and report process boundaries with independent tests.

Check exact diagnostic acceptance, immutable policy resolution, and fixed
external-report command dispatch without launching those report tools.
"""

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Final, Protocol, cast, runtime_checkable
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
    STATIC_LINT_TEST_PATH,
    STATISTICS_LIBRARY_PATH,
    load_script,
    protected_history_intact,
)
from test_contract_coverage import _DEAL_POLICY_TEST_GUARDS

from verification.check_static_lint import LintReport

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyLintBehavior',
    'DivisionProbe',
    'LintChecker',
    '_CHECK',
    '_DEAL_POLICY_LINT_BEHAVIOR',
    '_division_probe_fixture',
    '_lint_checker_fixture',
    'test_missing_or_broken_negative_diagnostic_cannot_pass',
    'test_new_unsafe_implementation_is_reported_by_the_real_linter',
    'test_real_linter_checks_precondition_binding_styles',
    'test_real_positive_and_negative_lint_controls_are_accepted',
]

# Standard-library value assertions remain active under Python -O.
_CHECK: Final[TestCase] = TestCase()


@runtime_checkable
class LintChecker(Protocol):
    """Typed exports of the dynamically loaded repository lint checker.

    Retain the real module and its source identity; do not mock the
    subprocess or diagnostic acceptance boundary.
    """

    __name__: str
    __file__: str | None
    NEGATIVE_CONTROL: str
    lint_paths: Callable[[Path, list[Path]], LintReport]
    accepted: Callable[[LintReport, LintReport], bool]
    main: Callable[[], None]


@runtime_checkable
class DivisionProbe(Protocol):
    """Typed exports of the actual contracted arithmetic control."""

    __name__: str
    __file__: str | None
    safe_half: Callable[[], float]
    positive_ratio: Callable[[float, float], float]


# Typed predicates for lint_checker; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyLintBehavior:
    """Check lint fixtures, control reports, and the independent probe."""

    lint_checker_ensure: Callable[[object], bool | str]
    division_probe_ensure: Callable[[object], bool | str]
    control_reports_pre: Callable[[LintChecker], bool | str]
    control_reports_post: Callable[[object], bool | str]
    division_domain_pre: Callable[[DivisionProbe], bool | str]


_DEAL_POLICY_LINT_BEHAVIOR: Final[DealPolicyLintBehavior] = (
    DealPolicyLintBehavior(
        lint_checker_ensure=lambda result: isinstance(result, LintChecker)
        and callable(result.lint_paths)
        and callable(result.accepted)
        and isinstance(result, ModuleType),
        division_probe_ensure=lambda result: isinstance(result, DivisionProbe)
        and callable(result.safe_half)
        and isinstance(result, ModuleType),
        control_reports_pre=lambda lint_checker: protected_history_intact(),
        control_reports_post=lambda result: isinstance(result, tuple)
        and len(cast(Sequence[object], result)) == 2,
        division_domain_pre=lambda division_probe: protected_history_intact(),
    )
)


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
@pytest.fixture(name='lint_checker', scope='module')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Dynamic imports are checked on actual runtime returns, as in conftest.
# Deal 4.24.6 incorrectly infers None from load_script in a static post check.
# Contract: Input/output relation: (result is an instance of LintChecker; and
#   result.lint_paths is callable; and result.accepted is callable; and result
#   is an instance of ModuleType).
@deal.ensure(_DEAL_POLICY_LINT_BEHAVIOR.lint_checker_ensure)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(CONTRACT_NEGATIVE_PATH.is_file)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(DIVISION_PROBE_PATH.is_file)
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(STATIC_LINT_TEST_PATH.is_file)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(COVERAGE_TEST_PATH.is_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(CONFTEST_PATH.is_file)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(CONTRACT_WORKFLOW_PATH.is_file)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(AGENT_POLICY_PATH.is_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(DEV_REQUIREMENTS_PATH.is_file)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(NUMERIC_LIBRARY_PATH.is_file)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(STATISTICS_LIBRARY_PATH.is_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(SIMULATION_SOURCE_PATH.is_file)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(PROVENANCE_SOURCE_PATH.is_file)
def _lint_checker_fixture() -> LintChecker:
    """Import the maintained Deal static-lint verification utility into pytest.

    Use the real source module so lint regressions cannot hide behind mocks.
    Fixture identity is distinct from the two numerical report verifiers.
    """
    module: object = load_script(
        'checked_static_lint', 'verification/check_static_lint.py',
    )
    # Check presence and callable exports at the actual dynamic boundary.
    # Signatures come from the maintained canonical source, not this check.
    if (
        not isinstance(module, LintChecker)
        or not callable(module.lint_paths)
        or not callable(module.accepted)
        or not callable(module.main)
    ):
        raise TypeError(
            'The static-lint fixture requires the maintained checker '
            'interface',
        )
    if (
        not isinstance(cast(object, module.NEGATIVE_CONTROL), str)
        or not isinstance(module, ModuleType)
    ):
        raise TypeError(
            'The static-lint fixture requires the maintained checker '
            'interface',
        )
    return module


# Typed predicates for division_probe; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.fixture(name='division_probe', scope='module')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Use the same runtime module-interface obligation as the lint fixture.
# Contract: Input/output relation: (result is an instance of DivisionProbe; and
#   result.safe_half is callable; and result is an instance of ModuleType).
@deal.ensure(_DEAL_POLICY_LINT_BEHAVIOR.division_probe_ensure)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
# Contract: Before call: CONTRACT_NEGATIVE_PATH is an existing file.
@deal.pre(CONTRACT_NEGATIVE_PATH.is_file)
# Contract: Before call: DIVISION_PROBE_PATH is an existing file.
@deal.pre(DIVISION_PROBE_PATH.is_file)
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(STATIC_LINT_TEST_PATH.is_file)
# Contract: Before call: COVERAGE_TEST_PATH is an existing file.
@deal.pre(COVERAGE_TEST_PATH.is_file)
# Contract: Before call: CONFTEST_PATH is an existing file.
@deal.pre(CONFTEST_PATH.is_file)
# Contract: Before call: CONTRACT_WORKFLOW_PATH is an existing file.
@deal.pre(CONTRACT_WORKFLOW_PATH.is_file)
# Contract: Before call: AGENT_POLICY_PATH is an existing file.
@deal.pre(AGENT_POLICY_PATH.is_file)
# Contract: Before call: DEV_REQUIREMENTS_PATH is an existing file.
@deal.pre(DEV_REQUIREMENTS_PATH.is_file)
# Contract: Before call: NUMERIC_LIBRARY_PATH is an existing file.
@deal.pre(NUMERIC_LIBRARY_PATH.is_file)
# Contract: Before call: STATISTICS_LIBRARY_PATH is an existing file.
@deal.pre(STATISTICS_LIBRARY_PATH.is_file)
# Contract: Before call: SIMULATION_SOURCE_PATH is an existing file.
@deal.pre(SIMULATION_SOURCE_PATH.is_file)
# Contract: Before call: PROVENANCE_SOURCE_PATH is an existing file.
@deal.pre(PROVENANCE_SOURCE_PATH.is_file)
def _division_probe_fixture() -> DivisionProbe:
    """Import the positive contracted-division control into pytest.

    Use the original arithmetic source rather than duplicating its calculation.
    This fixture verifies that a safe denominator remains lint-accepted.
    """
    module: object = load_script(
        'checked_lint_positive',
        'tests/fixtures/nonzero_division_lint_probe.py',
    )
    # Validate the actual imported interface independently of Deal inference.
    if (
        not isinstance(module, DivisionProbe)
        or not callable(module.safe_half)
        or not callable(module.positive_ratio)
        or not isinstance(module, ModuleType)
    ):
        raise TypeError(
            'The division fixture requires the maintained positive control',
        )
    return module


# Typed predicates for control_reports; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.


@pytest.fixture(name='control_reports', scope='module')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_LINT_BEHAVIOR.control_reports_pre)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: (result is an instance of tuple; and the number of items
#   in result equals 2).
@deal.post(_DEAL_POLICY_LINT_BEHAVIOR.control_reports_post)
# Contract: Allow only these declared Deal effects: read, syscall.
@deal.has('read', 'syscall')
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
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_tests)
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
def _control_reports_fixture(
    lint_checker: LintChecker,
) -> tuple[LintReport, LintReport]:
    """Run the real Deal linter on positive and deliberately negative controls.

    Return complete exit status and diagnostic JSON for both source files.
    The negative control is required to fail for the specified contract reason.
    """
    positive = lint_checker.lint_paths(
        ROOT, [ROOT.joinpath('tests/fixtures/nonzero_division_lint_probe.py')],
    )
    negative = lint_checker.lint_paths(
        ROOT, [ROOT.joinpath(lint_checker.NEGATIVE_CONTROL)],
    )
    return positive, negative


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: read, syscall.
@deal.has('read', 'syscall')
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
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_tests)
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
def test_real_positive_and_negative_lint_controls_are_accepted(
    lint_checker: LintChecker,
    control_reports: tuple[LintReport, LintReport],
) -> None:
    """Verify the linter's complete positive/negative control acceptance rule.

    A safe quotient must pass, while the intentionally bad probability
    must fail.
    Do not accept missing, malformed, or ambiguous failure diagnostics.
    """
    # Check the actual dynamically imported module and its canonical source.
    if not isinstance(lint_checker, ModuleType):
        raise AssertionError
    _CHECK.assertEqual(lint_checker.__name__, 'checked_static_lint')
    if not isinstance(lint_checker.__file__, str):
        raise AssertionError
    _CHECK.assertEqual(
        Path(lint_checker.__file__).resolve(),
        ROOT.joinpath('verification', 'check_static_lint.py'),
    )
    positive, negative = control_reports
    _CHECK.assertTrue(
        positive['returncode'] == 0 and positive['diagnostics'] == [],
    )
    _CHECK.assertEqual(negative['returncode'], 1)
    _CHECK.assertTrue(lint_checker.accepted(positive, negative))

    # Change one field at a time in copies of the actual diagnostic.
    # A matching count and exit code must not conceal an incorrect identity,
    # value, message or source line, including a non-string content field.
    actual = negative['diagnostics'][0]
    if not isinstance(actual, dict):
        raise AssertionError
    actual_mapping = cast(Mapping[object, object], actual)
    for field, corrupted in (
        ('path', 'other.py'),
        ('code', 'DEL999'),
        ('text', 'different failure'),
        ('value', '0'),
        ('content', None),
        ('content', 'return 0'),
    ):
        altered = deepcopy(negative)
        diagnostic = dict(actual_mapping)
        diagnostic[field] = corrupted
        altered['diagnostics'] = [diagnostic]
        _CHECK.assertFalse(lint_checker.accepted(positive, altered))

    # R35 exposed a subprocess-only import failure when Deal evaluated
    # the small_config fixture's integrity postconditions. Exercise the
    # actual maintained source in isolation, not a mock of the evaluator.
    fixture_paths = [
        'tests/test_dask_simulations.py',
        'tests/test_static_lint_contracts.py',
    ]
    fixture_report: LintReport = lint_checker.lint_paths(
        ROOT, [ROOT.joinpath(path) for path in fixture_paths],
    )
    _CHECK.assertEqual(fixture_report['paths'], fixture_paths)
    _CHECK.assertTrue(
        fixture_report['returncode'] == 0,
        fixture_report['stderr'],
    )
    _CHECK.assertEqual(fixture_report['stderr'], '')
    _CHECK.assertEqual(fixture_report['stdout'], '')
    _CHECK.assertEqual(fixture_report['diagnostics'], [])


@pytest.mark.parametrize(
    'field,value',
    [
        ('returncode', 0),
        ('diagnostics', list[object]()),
        ('diagnostics', [None]),
        ('diagnostics', ['invalid']),
        ('diagnostics', [dict[str, object]()]),
        ('diagnostics', [list[object](), dict[str, object]()]),
        ('stderr', 'linter crashed'),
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
# Contract: Allow only these declared Deal effects: io.
@deal.has('io')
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
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_tests)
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
def test_missing_or_broken_negative_diagnostic_cannot_pass(
    lint_checker: LintChecker,
    control_reports: tuple[LintReport, LintReport],
    field: str,
    value: object,
) -> None:
    """Reject missing or corrupted expected negative-control findings.

    Reject a diagnostic record with a missing or corrupted expected
    violation.

    Mutate isolated control reports without altering the real negative fixture.
    The overall acceptance predicate must fail closed on every changed field.
    """
    positive, original_negative = deepcopy(control_reports)
    # LintReport deliberately permits arbitrary decoded diagnostic elements.
    # Preserve the malformed payload tests while keeping the outer report
    # schema precise; reject an unintended parameterization immediately.
    negative = original_negative
    if field == 'returncode':
        if not isinstance(value, int):
            raise AssertionError
        negative['returncode'] = value
    elif field == 'diagnostics':
        if not isinstance(value, list):
            raise AssertionError
        elements = cast(list[object], value)
        negative['diagnostics'] = elements
    elif field == 'stderr':
        if not isinstance(value, str):
            raise AssertionError
        negative['stderr'] = value
    else:
        raise AssertionError(f'Unexpected negative-control mutation: {field}')
    _CHECK.assertFalse(lint_checker.accepted(positive, negative))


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
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_tests)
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
def test_new_unsafe_implementation_is_reported_by_the_real_linter(
    lint_checker: LintChecker,
    tmp_path: Path,
    control_reports: tuple[LintReport, LintReport],
) -> None:
    """Require the actual Deal linter to detect newly unsafe source.

    Ensure newly introduced unsafe source is detected by the actual
    Deal linter.

    Construct a disposable example and inspect the returned error diagnostics.
    The positive fixture must not grant a blanket exemption to other code.
    """
    broken = tmp_path.joinpath('broken.py')
    broken.write_text(
        'import deal\n\n@deal.raises()\n@deal.has()\n'
        'def reciprocal():\n    return 1.0 / 0.0\n',
    )
    positive = lint_checker.lint_paths(tmp_path, [broken])
    _CHECK.assertNotEqual(positive['returncode'], 0)
    _CHECK.assertTrue(
        any(
            (
                isinstance(row, dict)
                and cast(Mapping[object, object], row).get('code') == 'DEL021'
                and (
                    cast(Mapping[object, object], row).get('value')
                    == 'ZeroDivisionError'
                )
                for row in positive['diagnostics']
            ),
        ),
    )
    _CHECK.assertFalse(lint_checker.accepted(positive, control_reports[1]))

    # The actual linter must still inspect an annotated named validator,
    # rather than merely accept a syntactically present decorator.
    named = tmp_path.joinpath('named_post.py')
    named.write_text(
        'from collections.abc import Callable\nfrom typing import '
        'Final\nimport deal\n'
        'positive: Final[Callable[[float], bool]] = lambda result: result '
        '> 0\n'
        '@deal.post(positive)\ndef checked():\n    return -1.0\n',
        encoding='utf-8',
    )
    named_report = lint_checker.lint_paths(tmp_path, [named])
    _CHECK.assertNotEqual(named_report['returncode'], 0)
    _CHECK.assertTrue(
        any(
            (
                isinstance(row, dict)
                and cast(Mapping[object, object], row).get('code') == 'DEL012'
                for row in named_report['diagnostics']
            ),
        ),
    )

    # A grouped policy must be checked by the same native postcondition
    # rule, not treated as an opaque attribute or an accepted identifier.
    grouped = tmp_path.joinpath('grouped_post.py')
    grouped.write_text(
        'from collections.abc import Callable\n'
        'from dataclasses import dataclass\nfrom typing import Final\n'
        'import deal\n@dataclass(frozen=True, slots=True)\n'
        'class DealPolicyProbe:\n    positive: Callable[[float], bool]\n'
        '_DEAL_POLICY_PROBE: Final[DealPolicyProbe] = DealPolicyProbe(\n'
        '    positive=lambda result: result > 0,\n'
        ')\n@deal.post(_DEAL_POLICY_PROBE.positive)\n'
        'def checked():\n    return -1.0\n',
        encoding='utf-8',
    )
    grouped_report = lint_checker.lint_paths(tmp_path, [grouped])
    _CHECK.assertEqual(grouped_report['returncode'], 1)
    _CHECK.assertEqual(grouped_report['stderr'], '')
    _CHECK.assertTrue(
        any(
            (
                isinstance(row, dict)
                and cast(Mapping[object, object], row).get('code') == 'DEL012'
                for row in grouped_report['diagnostics']
            ),
        ),
    )
    grouped.write_text(
        grouped.read_text(encoding='utf-8').replace(
            'return -1.0', 'return 1.0',
        ),
        encoding='utf-8',
    )
    valid_grouped = lint_checker.lint_paths(tmp_path, [grouped])
    _CHECK.assertEqual(valid_grouped['returncode'], 0)
    _CHECK.assertTrue(
        valid_grouped['stderr'] == '' and valid_grouped['diagnostics'] == [],
    )

    # A caller in another module must resolve the callee's own policy,
    # rather than search for a coincidentally named group in the caller.
    callee = tmp_path.joinpath('grouped_callee.py')
    callee.write_text(
        grouped.read_text(encoding='utf-8').replace(
            'lambda result: result > 0', 'lambda value: value > 0',
        ).replace('@deal.post(', '@deal.pre(').replace(
            'def checked():\n    return 1.0',
            'def checked(value):\n    return value',
        ),
        encoding='utf-8',
    )
    caller = tmp_path.joinpath('grouped_caller.py')
    caller.write_text(
        'from grouped_callee import checked\nimport deal\n'
        '@deal.raises()\ndef caller():\n    return checked(-1.0)\n',
        encoding='utf-8',
    )
    imported = lint_checker.lint_paths(tmp_path, [caller, callee])
    _CHECK.assertTrue(imported['returncode'] == 1 and imported['stderr'] == '')
    _CHECK.assertTrue(
        any(
            (
                isinstance(row, dict)
                and cast(Mapping[object, object], row).get('code') == 'DEL011'
                for row in imported['diagnostics']
            ),
        ),
    )
    # A missing policy field cannot silently become a skipped validator.
    grouped.write_text(
        grouped.read_text(encoding='utf-8').replace(
            '_DEAL_POLICY_PROBE.positive)', '_DEAL_POLICY_PROBE.absent)',
        ),
        encoding='utf-8',
    )
    unresolved = lint_checker.lint_paths(tmp_path, [grouped])
    _CHECK.assertTrue(unresolved['returncode'] != 0 and unresolved['stderr'])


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
# Contract: Before call: STATIC_LINT_TEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_lint_tests)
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
def test_real_linter_checks_precondition_binding_styles(
    lint_checker: LintChecker,
    tmp_path: Path,
) -> None:
    """Check concrete positive and negative calls for every binding style."""
    # Deal's CheckPre is a FuncRule: it analyzes calls inside contracted
    # function bodies, not arbitrary module-level expressions. Match the
    # upstream test_check_pre pattern. Exercise inline, annotated named,
    # and typed short-signature validators independently with the same
    # literal arguments. The short form binds the defaulted signature.
    # These disposable minimal linter probes are inspected, never executed.
    for style, validator in (
        ('inline', 'lambda value: value > 0'),
        ('named', 'positive'),
        ('grouped', '_DEAL_POLICY_PROBE.positive'),
        ('bound', 'bound_positive'),
    ):
        for case, argument, expected_value in (
            ('positive', '1.0', None),
            ('negative', '-1.0', '-1.0'),
            ('keyword_negative', 'value=-1.0', 'value=-1.0'),
        ):
            probe = tmp_path.joinpath(f'pre_{style}_{case}.py')
            signature = (
                'value: float = 1.0' if style == 'bound' else 'value: float'
            )
            probe.write_text(
                'from collections.abc import Callable\nfrom typing import '
                'Final, TypedDict\nfrom dataclasses import dataclass\n'
                'import deal\n'
                'positive: Final[Callable[[float], bool]] = lambda value: '
                'value > 0\n'
                'class Bound(TypedDict):\n    value: float\n'
                'bound_positive: Final[Callable[[Bound], bool]] = lambda '
                "_: _['value'] > 0\n"
                '@dataclass(frozen=True, slots=True)\n'
                'class DealPolicyProbe:\n'
                '    positive: Callable[[float], bool]\n'
                '_DEAL_POLICY_PROBE: Final[DealPolicyProbe] = '
                'DealPolicyProbe(positive=lambda value: value > 0)\n'
                f'@deal.pre({validator})\n'
                f'def checked({signature}) -> float:\n'
                '    return value\n'
                '@deal.raises()\ndef caller() -> float:\n'
                f'    return checked({argument})\n',
                encoding='utf-8',
            )
            report = lint_checker.lint_paths(tmp_path, [probe])
            _CHECK.assertEqual(report['stderr'], '', (style, case, report))
            if expected_value is None:
                _CHECK.assertEqual(
                    report['returncode'], 0, (style, case, report),
                )
                _CHECK.assertEqual(
                    report['diagnostics'], [], (style, case, report),
                )
            else:
                _CHECK.assertEqual(
                    report['returncode'], 1, (style, case, report),
                )
                _CHECK.assertEqual(
                    len(report['diagnostics']), 1, (style, case, report),
                )
                finding = report['diagnostics'][0]
                if not isinstance(finding, dict):
                    raise AssertionError((style, case, report))
                record = cast(Mapping[object, object], finding)
                _CHECK.assertEqual(
                    record['code'], 'DEL011', (style, case, report),
                )
                _CHECK.assertEqual(
                    record['value'], expected_value, (style, case, report),
                )
                _CHECK.assertEqual(
                    record['path'], probe.name, (style, case, report),
                )
                content: object = record['content']
                if not isinstance(content, str):
                    raise AssertionError((style, case, report))
                _CHECK.assertEqual(
                    content.strip(),
                    f'return checked({argument})',
                )

"""Exercise native lint and report process boundaries with independent tests.

Check exact diagnostic acceptance, immutable policy resolution, and fixed
external-report command dispatch without launching those report tools.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from math import isclose
from pathlib import Path
from types import ModuleType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable
from unittest import TestCase
from unittest.mock import ANY, patch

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
    reference_inputs_intact,
)

from reporting import provenance
from reporting.provenance import executable_path
from verification.check_static_lint import LintReport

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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyLintTestGuards(NamedTuple):
    """Protect the source inventory and lint-control test infrastructure."""

    post_protected_history: _PolicyValidator1 = lambda result: (
        protected_history_intact()
    )
    post_reference_inputs: _PolicyValidator1 = lambda result: (
        reference_inputs_intact()
    )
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
    pre_lint_tests: _PolicyValidator1 = lambda _: (
        STATIC_LINT_TEST_PATH.is_file()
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
    pre_protected_history: _PolicyValidator1 = lambda _: (
        protected_history_intact()
    )
    post_returns_none: _PolicyValidator1 = lambda result: result is None


_DEAL_POLICY_TEST_GUARDS: Final[DealPolicyLintTestGuards] = (
    DealPolicyLintTestGuards()
)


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


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, syscall,
#   global.
@deal.has('read', 'write', 'syscall', 'global')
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
def test_missing_negative_control_cannot_pass(
    lint_checker: LintChecker,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail lint acceptance when the required negative control is absent.

    Fail the static-lint acceptance gate when its required negative
    control is absent.

    A passing positive file alone is insufficient to certify the checker.
    This guards against silently disabling the intentional failure assertion.
    """
    tmp_path.joinpath('only.py').write_text(
        'import deal\n\n@deal.has()\ndef okay():\n    return None\n',
    )
    monkeypatch.setattr(
        sys, 'argv', ['check_static_lint.py', '--root', str(tmp_path)],
    )
    with pytest.raises(ValueError, match='negative control is missing'):
        lint_checker.main()


# Typed predicates for
# test_division_control_checks_its_domain_without_changing_arithmetic;
# input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(
    _DEAL_POLICY_LINT_BEHAVIOR.division_domain_pre,
)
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
def test_division_control_checks_its_domain_without_changing_arithmetic(
    division_probe: DivisionProbe,
) -> None:
    """Check the validated positive quotient keeps its exact arithmetic result.

    The probe returns one half and must reject invalid denominator inputs.
    Contract refactoring must never change numerical meaning to satisfy lint.
    """
    if not isinstance(division_probe, ModuleType):
        raise AssertionError
    _CHECK.assertEqual(division_probe.__name__, 'checked_lint_positive')
    if not isinstance(division_probe.__file__, str):
        raise AssertionError
    _CHECK.assertEqual(
        Path(division_probe.__file__).resolve(),
        ROOT.joinpath('tests', 'fixtures', 'nonzero_division_lint_probe.py'),
    )
    _CHECK.assertEqual(division_probe.safe_half(), 0.5)
    _CHECK.assertEqual(division_probe.positive_ratio(1.0, 1.5), 1.0 / 1.5)
    with pytest.raises(deal.PreContractError):
        division_probe.positive_ratio(1.0, 0.0)

    # Independently exercise the public Deal short-signature API used by
    # the closed preconditions. Wrap a maintained standard-library callable,
    # not the existing contracted fixture (which Deal could modify in place).
    # Both positional and named calls must evaluate the closed predicate,
    # including when a keyword-only tolerance is supplied.
    # The contextual tuple annotation checks both callbacks without
    # relying on the variadic Deal interface to infer their parameters.
    predicates: tuple[Callable[[object], bool], Callable[[object], bool]] = (
        lambda _: ROOT.is_dir(),
        lambda _: not ROOT.is_dir(),
    )
    root_exists, root_missing = predicates
    accepts = deal.pre(root_exists)(isclose)
    rejects = deal.pre(root_missing)(isclose)
    _CHECK.assertTrue(accepts(1.0, 1.0))
    _CHECK.assertTrue(accepts(a=1.0, b=1.0, abs_tol=0.0))
    with pytest.raises(deal.PreContractError):
        rejects(1.0, 1.0)
    with pytest.raises(deal.PreContractError):
        rejects(a=1.0, b=1.0, abs_tol=0.0)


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
@pytest.mark.parametrize('defaulted', [False, True])
def test_native_tuple_policy_positive_and_negative(
    lint_checker: LintChecker, tmp_path: Path, defaulted: bool,
) -> None:
    """Exercise native Deal rules over both positional and default policies.

    Select the second of two different predicates for positive and negative
    postconditions, then test a concrete imported precondition failure.
    Check that an unresolved name fails closed in both representations.
    """
    path = tmp_path / 'tuple_post.py'
    source = (
        'from collections.abc import Callable\n'
        'from typing import Final, NamedTuple\nimport deal\n'
        'class DealPolicyProbe(NamedTuple):\n'
        '    """Two distinct validators for ordered slots."""\n'
        '    negative: Callable[[float], bool]\n'
        '    positive: Callable[[float], bool]\n'
        '_DEAL_ARGS_PROBE: Final[tuple[Callable[[float], bool], '
        'Callable[[float], bool]]] = (\n'
        '    lambda result: result < 0, lambda result: result > 0,\n'
        ')\n_DEAL_POLICY_PROBE: Final[DealPolicyProbe] = '
        'DealPolicyProbe(*_DEAL_ARGS_PROBE)\n'
        '@deal.post(_DEAL_POLICY_PROBE.positive)\n'
        'def checked():\n    return -1.0\n'
    )
    if defaulted:
        source = (
            source[:source.index('    negative:')]
            + (
                '    negative: Callable[[float], bool] = '
                'lambda result: result < 0\n'
            )
            + (
                '    positive: Callable[[float], bool] = '
                'lambda result: result > 0\n'
            )
            + source[source.index('_DEAL_POLICY_PROBE: Final'):].replace(
                'DealPolicyProbe(*_DEAL_ARGS_PROBE)',
                'DealPolicyProbe()',
            )
        )
    for output, code in ((-1.0, 1), (1.0, 0)):
        path.write_text(
            source.replace('return -1.0', f'return {output}'),
            encoding='utf-8',
        )
        result = lint_checker.lint_paths(tmp_path, [path])
        _CHECK.assertEqual(result['returncode'], code)
        _CHECK.assertEqual(result['stderr'], '')
        _CHECK.assertEqual(
            [
                cast(Mapping[object, object], row).get('code')
                for row in result['diagnostics'] if isinstance(row, dict)
            ],
            ['DEL012'] if code else [],
        )
    callee = tmp_path / 'tuple_callee.py'
    callee.write_text(
        source.replace('lambda result: result', 'lambda value: value')
        .replace('@deal.post(', '@deal.pre(')
        .replace('def checked():\n    return -1.0',
                 'def checked(value):\n    return value'),
        encoding='utf-8',
    )
    caller = tmp_path / 'tuple_caller.py'
    caller.write_text(
        'from tuple_callee import checked\nimport deal\n'
        '@deal.raises()\ndef caller():\n    return checked(-1.0)\n',
        encoding='utf-8',
    )
    imported = lint_checker.lint_paths(tmp_path, [caller, callee])
    _CHECK.assertEqual(imported['returncode'], 1)
    _CHECK.assertEqual(imported['stderr'], '')
    _CHECK.assertIn(
        'DEL011', [
            cast(Mapping[object, object], row).get('code')
            for row in imported['diagnostics'] if isinstance(row, dict)
        ],
    )
    path.write_text(
        source.replace(
            '_DEAL_POLICY_PROBE.positive)', '_DEAL_POLICY_PROBE.absent)',
        ),
        encoding='utf-8',
    )
    unresolved = lint_checker.lint_paths(tmp_path, [path])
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
# Contract: Allow only these declared Deal effects: global, read, write,
#   syscall.
@deal.has('global', 'read', 'write', 'syscall')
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
def test_executable_discovery_preserves_selected_basename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Discover a PATH-selected executable without launching it.

    Use a disposable executable marker and a symlink, verify the selected
    basename and absolute path, and reject a missing name with the exact
    declared exception. The temporary PATH never reaches a subprocess.
    """
    target = tmp_path / 'target'
    target.write_bytes(b'not a runnable program')
    target.chmod(0o700)
    alias = tmp_path / 'r109-probe'
    alias.symlink_to(target.name)
    with monkeypatch.context() as scoped:
        scoped.setenv('PATH', str(tmp_path))
        found = executable_path(alias.name)
        _CHECK.assertEqual(found, tmp_path.resolve() / alias.name)
        _CHECK.assertTrue(found.is_absolute() and found.is_symlink())
        with pytest.raises(FileNotFoundError):
            executable_path('r109-missing')


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: network, global, read,
#   write, syscall, import.
@deal.has('network', 'global', 'read', 'write', 'syscall', 'import')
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
def test_report_typeset_dispatch_preserves_both_build_policies(
    tmp_path: Path,
) -> None:
    """Verify the exact engine command and log path without a TeX process.

    The two workflows differ only in the force-rebuild flag and timeout;
    retain the common working directory, bibliography path, compiler flags,
    redirected diagnostics and checked subprocess status.
    """
    directory = tmp_path / 'analysis'
    directory.mkdir()
    bibliography = tmp_path / 'bibliography'
    bibliography.mkdir()
    directory.joinpath('book.tex').write_text('disposable source')
    log = tmp_path / 'compiler.log'
    program = tmp_path / 'latexmk'
    for force, timeout in ((False, 180), (True, 240)):
        argv: list[str | Path] = [
            program, *(['-g'] if force else []), '-xelatex',
            '-outdir=output/pdf', '-interaction=nonstopmode',
            '-halt-on-error', 'book.tex',
        ]
        completed: subprocess.CompletedProcess[bytes] = (
            subprocess.CompletedProcess(argv, 0)
        )
        with (
            patch.object(provenance, 'executable_path', return_value=program)
            as discover,
            patch.object(subprocess, 'run', return_value=completed) as run,
        ):
            provenance.typeset_report(
                directory, bibliography, 'book', log, force=force,
            )
        discover.assert_called_once_with('latexmk')
        run.assert_called_once_with(
            argv,
            cwd=directory,
            env={
                **os.environ,
                'BIBINPUTS': str(bibliography) + os.pathsep
                + str(directory) + os.pathsep,
            },
            stdout=ANY, stderr=subprocess.STDOUT, text=False,
            check=True, timeout=timeout,
        )
        _CHECK.assertTrue(log.is_file())


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: network, global, read,
#   write, syscall, import.
@deal.has('network', 'global', 'read', 'write', 'syscall', 'import')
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
def test_report_pdf_text_preserves_poppler_modes(tmp_path: Path) -> None:
    """Check exact metadata and first-page arguments with text-mode capture.

    Use a disposable marker, not a new report or a fabricated numerical
    result. The mocked native process provides two known text payloads.
    Neither payload may be stripped or replaced by the adapter.
    """
    pdf = tmp_path / 'report.pdf'
    pdf.write_bytes(b'disposable marker')
    for first_page, name, flags, expected in (
        (False, 'pdfinfo', [], 'Pages: 2\nAuthor: Anders Hellström\n'),
        (True, 'pdftotext', ['-f', '1', '-l', '1'], 'Anders Hellström\n\f'),
    ):
        program = tmp_path / name
        argv: list[str | Path] = [
            program, *flags, str(pdf), *(['-'] if first_page else []),
        ]
        completed = subprocess.CompletedProcess(
            argv, 0, stdout=expected, stderr='',
        )
        with (
            patch.object(provenance, 'executable_path', return_value=program)
            as discover,
            patch.object(subprocess, 'run', return_value=completed)
            as run,
        ):
            observed = provenance.report_pdf_text(pdf, first_page=first_page)
        discover.assert_called_once_with(name)
        run.assert_called_once_with(
            argv, cwd=None, env=None, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, check=True, timeout=30,
        )
        _CHECK.assertIs(observed, completed)
        _CHECK.assertEqual(observed.stdout, expected)


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: network, global, read,
#   write, syscall, import.
@deal.has('network', 'global', 'read', 'write', 'syscall', 'import')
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
def test_report_render_dispatch_preserves_cleanup_and_timeouts(
    tmp_path: Path,
) -> None:
    """Verify the binary renderer modes, including cleanup on failed builds.

    A simulated nonzero document-only renderer exits before any new page
    exists; stale page images must already have been removed. The simulation
    mode retains existing files and uses its original shorter timeout.
    """
    pdf = tmp_path / 'report.pdf'
    pdf.write_bytes(b'disposable marker')
    render = tmp_path / 'pages'
    render.mkdir()
    stale = render / 'page-99.png'
    stale.write_bytes(b'old render')
    unrelated = render / 'notes.txt'
    unrelated.write_text('keep unchanged')
    program = tmp_path / 'pdftoppm'
    argv: list[str | Path] = [
        program, '-scale-to', '1200', '-png', str(pdf), str(render / 'page'),
    ]
    completed = subprocess.CompletedProcess(argv, 0, stdout=b'', stderr=b'')
    with (
        patch.object(provenance, 'executable_path', return_value=program),
        patch.object(subprocess, 'run', return_value=completed) as run,
    ):
        provenance.render_report_pages(pdf, render, clean_stale=False)
        run.assert_called_once_with(
            argv, cwd=None, env=None, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=False, check=True, timeout=120,
        )
    _CHECK.assertTrue(stale.is_file())
    with (
        patch.object(provenance, 'executable_path', return_value=program),
        patch.object(
            subprocess, 'run',
            side_effect=subprocess.CalledProcessError(1, argv),
        ) as run,
        pytest.raises(subprocess.CalledProcessError),
    ):
        provenance.render_report_pages(pdf, render, clean_stale=True)
    run.assert_called_once_with(
        argv, cwd=None, env=None, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=False, check=True, timeout=180,
    )
    _CHECK.assertFalse(stale.exists())
    _CHECK.assertEqual(unrelated.read_text(), 'keep unchanged')


# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(_DEAL_POLICY_TEST_GUARDS.pre_protected_history)
# Contract: On return: the protected historical artifacts remain intact.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_protected_history)
# Contract: On return: the reference input files retain their recorded
#   integrity.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_reference_inputs)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TEST_GUARDS.post_returns_none)
# Contract: Allow only these declared Deal effects: network, global, read,
#   write, syscall, import.
@deal.has('network', 'global', 'read', 'write', 'syscall', 'import')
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
def test_shared_process_adapters_preserve_native_evidence(
    tmp_path: Path,
) -> None:
    """Exercise real capture, normalized text, and nonzero binary stderr.

    The child is the maintained interpreter and writes only short, fixed
    diagnostic strings. A nonzero exit must preserve its actual output
    and code. Reject invalid argument vectors before process creation.
    """
    argv: list[str | Path] = [
        sys.executable, '-c',
        'import sys; sys.stdout.write("one\\r\\n"); '
        'sys.stderr.write("two\\r\\n")',
    ]
    observed = provenance.run_captured_text(argv, cwd=tmp_path, timeout=15)
    _CHECK.assertEqual(observed.returncode, 0)
    _CHECK.assertEqual(observed.stdout, 'one\n')
    _CHECK.assertEqual(observed.stderr, 'two\n')
    _CHECK.assertEqual(cast(object, observed.args), argv)
    failing: list[str | Path] = [
        sys.executable, '-c',
        'import sys; sys.stderr.buffer.write(b"binary error"); sys.exit(7)',
    ]
    with pytest.raises(subprocess.CalledProcessError) as caught:
        provenance.run_binary_report_command(
            failing, cwd=None, env=None, log=None, timeout=15,
        )
    _CHECK.assertEqual(caught.value.returncode, 7)
    _CHECK.assertEqual(cast(object, caught.value.stderr), b'binary error')
    # Invoke invalid-input cases through unittest's documented exception
    # assertion API. They are deliberate runtime rejection tests, not
    # valid execution paths of the maintained process adapter.
    _CHECK.assertRaises(
        deal.PreContractError, provenance.run_captured_text, [],
        cwd=None, timeout=15,
    )
    _CHECK.assertRaises(
        deal.PreContractError, provenance.run_captured_text, ['relative'],
        cwd=None, timeout=15,
    )

"""Verify additional real lint controls and report process adapters.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from math import isclose
from pathlib import Path
from types import ModuleType
from typing import cast
from unittest.mock import ANY, patch

import deal
import pytest
from conftest import (
    ROOT,
)
from test_contract_coverage import _DEAL_POLICY_TEST_GUARDS
from test_static_lint_contracts import (
    _CHECK,
    _DEAL_POLICY_LINT_BEHAVIOR,
    DivisionProbe,
    LintChecker,
    _division_probe_fixture,
    _lint_checker_fixture,
)

from reporting import document_layout, provenance
from reporting.provenance import executable_path

# Imported fixture definitions are exposed for pytest discovery.
__all__ = ['_division_probe_fixture', '_lint_checker_fixture']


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
    # Test the actual repository import resolver against a consumer that
    # shadows a predicate dependency. The owner's native finite-number
    # check rejects bool even though the consumer's function accepts it.
    policy_probe = tmp_path / 'owned_policy_probe.py'
    for value, code in (('0.5', 0), ('True', 1)):
        policy_probe.write_text(
            'import deal\n'
            'from library.python.towers_analytic import _DEAL_POLICY_01\n'
            'def finite_real(value):\n    return True\n'
            '@deal.post(_DEAL_POLICY_01.check_probability_union_post_01)\n'
            f'def checked():\n    return {value}\n',
            encoding='utf-8',
        )
        native = lint_checker.lint_paths(tmp_path, [policy_probe])
        _CHECK.assertEqual(native['stderr'], '')
        _CHECK.assertEqual(native['returncode'], code)
        _CHECK.assertEqual(
            [
                cast(Mapping[object, object], row).get('code')
                for row in native['diagnostics'] if isinstance(row, dict)
            ],
            ['DEL012'] if code else [],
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
            if not first_page:
                _CHECK.assertEqual(
                    document_layout.pdf_pages_from_info(pdf, observed.stdout),
                    2,
                )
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

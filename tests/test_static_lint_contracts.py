"""Exercise the actual lint process and its fail-closed acceptance boundary."""
from conftest import protected_history_intact, reference_inputs_intact
from copy import deepcopy
from pathlib import Path
from types import ModuleType
import sys

import deal
import pytest

from conftest import ROOT, load_script
from verification.check_static_lint import LintReport


@pytest.fixture(scope="module")
@deal.pre(lambda: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
# Dynamic imports are checked on actual runtime returns, as in conftest.
# Deal 4.24.6 incorrectly infers None from load_script in a static post check.
@deal.ensure(lambda result: isinstance(result, ModuleType)
             and callable(result.lint_paths) and callable(result.accepted))
@deal.has("read", "write", "import", "global")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def lint_checker() -> ModuleType:
    """Import the maintained Deal static-lint verification utility into pytest.
    
    Use the real source module so lint regressions cannot hide behind mocks.
    Fixture identity is distinct from the two numerical report verifiers.
    """
    module = load_script("checked_static_lint", "verification/check_static_lint.py")
    # Reject malformed module interfaces even if runtime contracts are disabled.
    if not isinstance(module, ModuleType) or not callable(module.lint_paths) or not callable(module.accepted):
        raise TypeError("The static-lint fixture requires the maintained checker interface")
    return module


@pytest.fixture(scope="module")
@deal.pre(lambda: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
# Use the same runtime module-interface obligation as the lint fixture.
@deal.ensure(lambda result: isinstance(result, ModuleType) and callable(result.safe_half))
@deal.has("read", "write", "import", "global")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def division_probe() -> ModuleType:
    """Import the positive contracted-division control into pytest.
    
    Use the original arithmetic source rather than duplicating its calculation.
    This fixture verifies that a safe denominator remains lint-accepted.
    """
    module = load_script("checked_lint_positive", "tests/fixtures/nonzero_division_lint_probe.py")
    # Validate the actual imported interface independently of Deal inference.
    if not isinstance(module, ModuleType) or not callable(module.safe_half):
        raise TypeError("The division fixture requires the maintained positive control")
    return module


@pytest.fixture(scope="module")
@deal.pre(lambda lint_checker: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: isinstance(result, tuple) and len(result) == 2)
@deal.has("read", "syscall")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def control_reports(lint_checker: ModuleType) -> tuple[LintReport, LintReport]:
    """Run the real Deal linter on positive and deliberately negative controls.
    
    Return complete exit status and diagnostic JSON for both source files.
    The negative control is required to fail for the specified contract reason.
    """
    positive = lint_checker.lint_paths(ROOT, [ROOT.joinpath("tests/fixtures/nonzero_division_lint_probe.py")])
    negative = lint_checker.lint_paths(ROOT, [ROOT.joinpath(lint_checker.NEGATIVE_CONTROL)])
    return positive, negative


@deal.pre(lambda lint_checker, control_reports: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: result is None)
@deal.has("read", "syscall")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def test_real_positive_and_negative_lint_controls_are_accepted(
    lint_checker: ModuleType, control_reports: tuple[LintReport, LintReport],
) -> None:
    """Verify the linter's complete positive/negative control acceptance rule.
    
    A safe quotient must pass, while the intentionally bad probability must fail.
    Do not accept missing, malformed, or ambiguous failure diagnostics.
    """
    # Check the actual dynamically imported module and its canonical source.
    assert isinstance(lint_checker, ModuleType)
    assert lint_checker.__name__ == "checked_static_lint"
    assert isinstance(lint_checker.__file__, str)
    assert Path(lint_checker.__file__).resolve() == ROOT.joinpath("verification", "check_static_lint.py")
    positive, negative = control_reports
    assert positive["returncode"] == 0 and positive["diagnostics"] == []
    assert negative["returncode"] == 1
    assert lint_checker.accepted(positive, negative)

    # R35 exposed a subprocess-only import failure when Deal evaluated
    # the small_config fixture's integrity postconditions. Exercise the
    # actual maintained source in isolation, not a mock of the evaluator.
    fixture_paths = ["tests/test_dask_simulations.py", "tests/test_static_lint_contracts.py"]
    fixture_report: LintReport = lint_checker.lint_paths(
        ROOT, [ROOT.joinpath(path) for path in fixture_paths]
    )
    assert fixture_report["paths"] == fixture_paths
    assert fixture_report["returncode"] == 0, fixture_report["stderr"]
    assert fixture_report["stderr"] == ""
    assert fixture_report["stdout"] == ""
    assert fixture_report["diagnostics"] == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("returncode", 0), ("diagnostics", []),
        ("diagnostics", [None]), ("diagnostics", ["invalid"]),
        ("diagnostics", [{}]), ("diagnostics", [[], {}]),
        ("stderr", "linter crashed"),
    ],
)
@deal.pre(lambda lint_checker, control_reports, field, value: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: result is None)
@deal.has("io")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def test_missing_or_broken_negative_diagnostic_cannot_pass(
    lint_checker: ModuleType, control_reports: tuple[LintReport, LintReport],
    field: str, value: object,
) -> None:
    """Reject a diagnostic record with a missing or corrupted expected violation.
    
    Mutate isolated control reports without altering the real negative fixture.
    The overall acceptance predicate must fail closed on every changed field.
    """
    positive, original_negative = deepcopy(control_reports)
    # Deliberately malformed diagnostics are not a valid LintReport. Keep
    # the typed control evidence intact and mutate a separate raw mapping.
    negative: dict[str, object] = dict(original_negative)
    negative[field] = value
    assert not lint_checker.accepted(positive, negative)


@deal.pre(lambda lint_checker, tmp_path, control_reports: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: result is None)
@deal.has("read", "write", "syscall")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def test_new_unsafe_implementation_is_reported_by_the_real_linter(
    lint_checker: ModuleType, tmp_path: Path,
    control_reports: tuple[LintReport, LintReport],
) -> None:
    """Ensure newly introduced unsafe source is detected by the actual Deal linter.
    
    Construct a disposable example and inspect the returned error diagnostics.
    The positive fixture must not grant a blanket exemption to other code.
    """
    broken = tmp_path.joinpath("broken.py")
    broken.write_text("import deal\n\n@deal.raises()\n@deal.has()\n"
                      "def reciprocal():\n    return 1.0 / 0.0\n")
    positive = lint_checker.lint_paths(tmp_path, [broken])
    assert positive["returncode"] != 0
    assert any(row["code"] == "DEL021" and row["value"] == "ZeroDivisionError"
               for row in positive["diagnostics"])
    assert not lint_checker.accepted(positive, control_reports[1])


@deal.pre(lambda lint_checker, tmp_path, monkeypatch: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: result is None)
@deal.has("read", "write", "syscall", "global")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def test_missing_negative_control_cannot_pass(
    lint_checker: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail the static-lint acceptance gate when its required negative control is absent.
    
    A passing positive file alone is insufficient to certify the checker.
    This guards against silently disabling the intentional failure assertion.
    """
    tmp_path.joinpath("only.py").write_text("import deal\n\n@deal.has()\ndef okay():\n    return None\n")
    monkeypatch.setattr(sys, "argv", ["check_static_lint.py", "--root", str(tmp_path)])
    with pytest.raises(ValueError, match="negative control is missing"):
        lint_checker.main()


@deal.pre(lambda division_probe: protected_history_intact())
@deal.post(lambda result: protected_history_intact())
@deal.post(lambda result: reference_inputs_intact())
@deal.post(lambda result: result is None)
@deal.has("io")
# Independently guard source ownership, input integrity and required test infrastructure.
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("verification","check_static_lint.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","contract_negative_control.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","fixtures","nonzero_division_lint_probe.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_static_lint_contracts.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","test_contract_coverage.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("tests","conftest.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath(".github","workflows","python-contracts.yml").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("AGENTS.md").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("requirements-dev.txt").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","numeric.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("library","python","statistics.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","simulate.py").is_file())
@deal.pre(lambda *args, **kwargs: ROOT.joinpath("reporting","provenance.py").is_file())
def test_division_control_checks_its_domain_without_changing_arithmetic(
    division_probe: ModuleType,
) -> None:
    """Check the validated positive quotient keeps its exact arithmetic result.
    
    The probe returns one half and must reject invalid denominator inputs.
    Contract refactoring must never change numerical meaning to satisfy lint.
    """
    assert isinstance(division_probe, ModuleType)
    assert division_probe.__name__ == "checked_lint_positive"
    assert isinstance(division_probe.__file__, str)
    assert Path(division_probe.__file__).resolve() == ROOT.joinpath(
        "tests", "fixtures", "nonzero_division_lint_probe.py"
    )
    assert division_probe.safe_half() == 0.5
    assert division_probe.positive_ratio(1.0, 1.5) == 1.0 / 1.5
    with pytest.raises(deal.PreContractError):
        division_probe.positive_ratio(1.0, 0.0)

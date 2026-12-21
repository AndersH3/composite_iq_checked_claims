"""Load standalone analysis scripts under distinct module names."""

import ast
import hashlib
import importlib.util
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable

import deal
import pytest

from library.python.statistics import AdmissionRow, GridRow
from verification.check_contract_coverage import FileAudit

# Pytest's documented scalar comparator returns an opaque comparison
# object. Keep that exact implementation and all caller-supplied rel/abs
# keywords; no test infers fields or a numerical type for the result.
# The callable is already known; this binding widens its return to object.
scalar_approx: Final[Callable[..., object]] = cast(
    Callable[..., object], pytest.approx,
)


@runtime_checkable
class HoeflinNumbers(Protocol):
    """Exports of the canonical Hoeflin verifier used by numerical tests.

    Signatures mirror the production source, including its CSV tuple schema.
    Runtime presence checks do not claim to prove callable signatures.
    """

    FIELDS: tuple[str, ...]
    CSV_PATH: Path
    variance_factor: Callable[[int, float], float]
    mean_threshold: Callable[[int, float, float], float]
    thresholds: Callable[[], list[tuple[str, float, float]]]
    verify_csv: Callable[[list[tuple[str, float, float]]], None]
    verify_source_values: Callable[[list[tuple[str, float, float]]], None]
    verify_examples: Callable[[], None]
    write_csv: Callable[[list[tuple[str, float, float]]], None]
    finite_real: Callable[[object], bool]
    valid_rows: Callable[[object], bool]


@runtime_checkable
class TowersNumbers(Protocol):
    """Exports of the canonical Towers analytic and BASIC grid verifier.

    Share the production row definitions so tests cannot drift to a
    different statistical table schema.
    """

    ROOT: Path
    RHO: float
    CASES: tuple[tuple[str, float, float], ...]
    ADMISSION_FIELDS: tuple[str, ...]
    GRID_FIELDS: tuple[str, ...]
    probability_union: Callable[[float, float, float], float]
    conditional_probability: Callable[[float, float], float]
    # The test uses the three required arguments and the default tolerances.
    close: Callable[[float, float, str], None]
    joint_tail: Callable[[float, float, float], float]
    admission_rows: Callable[[], list[AdmissionRow]]
    basic_grid: Callable[[], list[GridRow]]
    verify_csv: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], None,
    ]
    verify_known_results: Callable[
        [Sequence[AdmissionRow], Sequence[GridRow]], None,
    ]
    write_csv: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], None,
    ]
    finite_real: Callable[[object], bool]
    valid_admissions: Callable[[object], bool]
    valid_grid: Callable[[object], bool]
    valid_fields_rows: Callable[[object, object], bool]


@runtime_checkable
class CoverageChecker(Protocol):
    """Callable interface of the real dynamically loaded contract auditor.

    The source loader checks repository identity; the fixture checks the
    actual exported callables. The protocol supplies their maintained static
    signatures without replacing the module or its independent audit.
    """

    audit_file: Callable[[Path], FileAudit]
    is_contract: Callable[[ast.expr, set[str]], bool]
    python_files: Callable[[Path], list[Path]]


ROOT = Path(__file__).resolve().parents[1]
# Guard active Dask inputs and independent reference CSVs during tests.
# Archived compiler evidence remains accessible through Git history only.
_PROTECTED_PATHS = tuple(
    sorted(
        [
            ROOT / 'reporting/run.json',
            *(ROOT.glob('analyses/*/simulation-data/summary.json')),
            *(ROOT.glob('analyses/*/simulation-data/moments.csv')),
            *(ROOT.glob('analyses/*/simulation-data/events.csv')),
        ],
    ),
)
_PROTECTED_HASHES = tuple(
    (path, hashlib.sha256(path.read_bytes()).hexdigest())
    for path in _PROTECTED_PATHS
    if path.is_file()
)
# Assign the snapshot once. The fallback is evaluated only when the
# reference CSV inventory is empty, exactly as in the previous code.
_REFERENCE_HASHES = tuple(
    (path, hashlib.sha256(path.read_bytes()).hexdigest())
    for path in sorted(ROOT.glob('analyses/*/data/*.csv'))
) or (
    (
        ROOT / 'reporting/run.json',
        hashlib.sha256((ROOT / 'reporting/run.json').read_bytes()).hexdigest(),
    ),
)

deal.enable(warn=False)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyProtectedHistoryIntact(NamedTuple):
    """Immutable named validators for protected history intact."""

    guard_pre_root_absolute: _PolicyValidator1
    guard_pre_root_exists: _PolicyValidator1
    guard_pre_protected_inventory_present: _PolicyValidator1
    guard_pre_reference_inventory_present: _PolicyValidator1
    guard_pre_reporting_run_json_file: _PolicyValidator1
    guard_pre_analyses_hoefli__data_thresholds_csv_file: _PolicyValidator1
    guard_pre_towers_admission_csv_file: _PolicyValidator1
    guard_pre_verification_ch_contract_coverage_py_file: _PolicyValidator1
    guard_pre_verification_check_static_lint_py_file: _PolicyValidator1
    guard_post_returns_none: _PolicyValidator1
    r72_check_protected_history_intact_post_02: Callable[[object], bool | str]
    r72_check_protected_history_intact_ensure_03: Callable[[bool], bool | str]
    closed_root_absolute: Callable[[], bool]
    closed_root_directory: Callable[[], bool]
    closed_reference_inventory_present: Callable[[], bool]
    closed_reporting_run_json: Callable[[], bool]
    closed_thresholds_csv: Callable[[], bool]
    closed_admission_probabilities_csv: Callable[[], bool]
    closed_check_contract_coverage_py: Callable[[], bool]
    closed_verification_check_static_lint_py: Callable[[], bool]
    closed_protected_inventory_present: Callable[[], bool]


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, Callable[[object], bool | str],
        Callable[[bool], bool | str],
        Callable[[], bool], Callable[[], bool], Callable[[], bool],
        Callable[[], bool], Callable[[], bool], Callable[[], bool],
        Callable[[], bool], Callable[[], bool], Callable[[], bool],
    ]
] = (
    # guard_pre_root_absolute
    (lambda _: ROOT.is_absolute()),
    # guard_pre_root_exists
    (lambda _: ROOT.is_dir()),
    # guard_pre_protected_inventory_present
    (
        lambda _: bool(_PROTECTED_HASHES)
    ),
    # guard_pre_reference_inventory_present
    (
        lambda _: bool(_REFERENCE_HASHES)
    ),
    # guard_pre_reporting_run_json_file
    (
        lambda _: ROOT.joinpath('reporting', 'run.json').is_file()
    ),
    # guard_pre_analyses_hoefli__data_thresholds_csv_file
    (
        lambda _: ROOT.joinpath(
            'analyses', 'hoeflin-ferguson', 'data', 'thresholds.csv',
        ).is_file()
    ),
    # guard_pre_towers_admission_csv_file
    (
        lambda _: ROOT.joinpath(
            'analyses',
            'towers-multiple-test-admissions',
            'data',
            'admission_probabilities.csv',
        ).is_file()
    ),
    # guard_pre_verification_ch_contract_coverage_py_file
    (
        lambda _: ROOT.joinpath(
            'verification', 'check_contract_coverage.py',
        ).is_file()
    ),
    # guard_pre_verification_check_static_lint_py_file
    (
        lambda _: ROOT.joinpath(
            'verification', 'check_static_lint.py',
        ).is_file()
    ),
    # guard_post_returns_none
    (lambda result: result is None),
    # Typed predicates for protected_history_intact; input and result types
    # mirror its signature.
    # Preserve the complete original lambda and its runtime argument names.
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    # r72_check_protected_history_intact_post_02
    (
        lambda result: isinstance(result, bool)
    ),
    # r72_check_protected_history_intact_ensure_03
    (
        lambda result: not result
        or all(
            (
                path.is_file()
                and hashlib.sha256(path.read_bytes()).hexdigest() == digest
                for path, digest in _PROTECTED_HASHES
            ),
        )
    ),
    # closed_root_absolute
    lambda: ROOT.is_absolute(),
    # closed_root_directory
    lambda: ROOT.is_dir(),
    # closed_reference_inventory_present
    lambda: bool(_REFERENCE_HASHES),
    # closed_reporting_run_json
    lambda: ROOT.joinpath('reporting', 'run.json').is_file(),
    # closed_thresholds_csv
    lambda: ROOT.joinpath(
        'analyses', 'hoeflin-ferguson', 'data', 'thresholds.csv',
    ).is_file(),
    # closed_admission_probabilities_csv
    lambda: ROOT.joinpath(
        'analyses',
        'towers-multiple-test-admissions',
        'data',
        'admission_probabilities.csv',
    ).is_file(),
    # closed_check_contract_coverage_py
    lambda: ROOT.joinpath(
        'verification', 'check_contract_coverage.py',
    ).is_file(),
    # closed_verification_check_static_lint_py
    lambda: ROOT.joinpath('verification', 'check_static_lint.py').is_file(),
    # closed_protected_inventory_present
    lambda: bool(_PROTECTED_HASHES),
)


_DEAL_POLICY_01: Final[DealPolicyProtectedHistoryIntact] = (
    DealPolicyProtectedHistoryIntact(*_DEAL_ARGS_01)
)


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
@deal.pre(
    lambda: bool(_PROTECTED_HASHES)
    and all(
        isinstance(cast(object, path), Path)
        and path.is_absolute()
        and path.is_relative_to(ROOT)
        and isinstance(cast(object, digest), str)
        and len(digest) == 64
        for path, digest in _PROTECTED_HASHES
    ),
)
@deal.post(_DEAL_POLICY_01.r72_check_protected_history_intact_post_02)
@deal.ensure(_DEAL_POLICY_01.r72_check_protected_history_intact_ensure_03)
@deal.has('read')
@deal.raises()
# The compound precondition already checks this snapshot's nonemptiness,
# containment and digest length; do not count those propositions twice.
# Retain the independent cross-snapshot and infrastructure checks.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def protected_history_intact() -> bool:
    """Observe the immutable-input frame at test entry and return."""
    try:
        return all(
            path.is_file()
            and hashlib.sha256(path.read_bytes()).hexdigest() == digest
            for path, digest in _PROTECTED_HASHES
        )
    except OSError:
        return False


# Typed predicates for reference_inputs_intact; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
@dataclass(frozen=True, slots=True)
class DealPolicyReferenceInputsIntact:
    """Immutable named validators for reference inputs intact."""

    ensure_03: Callable[[bool], bool | str]
    closed_protected_history_intact: Callable[[], bool]


_DEAL_POLICY_02: Final[DealPolicyReferenceInputsIntact] = (
    DealPolicyReferenceInputsIntact(
        ensure_03=(
            lambda result: not result
            or all(
                (
                    path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == digest
                    for path, digest in _REFERENCE_HASHES
                ),
            )
        ),
        closed_protected_history_intact=lambda: protected_history_intact(),
    )
)


@deal.pre(
    lambda: bool(_REFERENCE_HASHES)
    and all(
        isinstance(cast(object, path), Path)
        and path.is_absolute()
        and path.is_relative_to(ROOT)
        and isinstance(cast(object, digest), str)
        and len(digest) == 64
        for path, digest in _REFERENCE_HASHES
    ),
)
@deal.post(_DEAL_POLICY_01.r72_check_protected_history_intact_post_02)
@deal.ensure(_DEAL_POLICY_02.ensure_03)
@deal.has('read')
@deal.raises()
# The compound precondition already checks this snapshot's nonemptiness,
# containment and digest length; do not count those propositions twice.
# Retain the independent cross-snapshot and infrastructure checks.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def reference_inputs_intact() -> bool:
    """Observe the separate frame protecting published tables and reports."""
    try:
        return all(
            path.is_file()
            and hashlib.sha256(path.read_bytes()).hexdigest() == digest
            for path, digest in _REFERENCE_HASHES
        )
    except OSError:
        return False


# Typed predicates for load_script; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyLoadScript:
    """Immutable named validators for load script."""

    pre_01: Callable[[object, object], bool | str]
    ensure_02: Callable[[str, str, object], bool | str]
    ensure_03: Callable[[str, str, ModuleType], bool | str]


_DEAL_POLICY_03: Final[DealPolicyLoadScript] = DealPolicyLoadScript(
    pre_01=(
        lambda name, relative: isinstance(name, str)
        and name.isidentifier()
        and isinstance(relative, str)
        and (ROOT / relative).resolve().is_relative_to(ROOT)
        and (ROOT / relative).is_file()
        and relative.endswith('.py')
    ),
    ensure_02=(
        lambda name, relative, result: isinstance(result, ModuleType)
        and result.__name__ == name
        and isinstance(result.__file__, str)
        and (Path(result.__file__).resolve() == (ROOT / relative).resolve())
    ),
    ensure_03=(lambda name, relative, result: sys.modules.get(name) is result),
)


@deal.pre(_DEAL_POLICY_03.pre_01)
@deal.ensure(_DEAL_POLICY_03.ensure_02)
@deal.ensure(_DEAL_POLICY_03.ensure_03)
@deal.raises(OSError, ImportError, SyntaxError, ValueError)
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_inventory_present)
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_run_json_file)
@deal.pre(_DEAL_POLICY_01.guard_pre_analyses_hoefli__data_thresholds_csv_file)
@deal.pre(
    _DEAL_POLICY_01.guard_pre_towers_admission_csv_file,
)
@deal.pre(_DEAL_POLICY_01.guard_pre_verification_ch_contract_coverage_py_file)
@deal.pre(_DEAL_POLICY_01.guard_pre_verification_check_static_lint_py_file)
def load_script(name: str, relative: str) -> ModuleType:
    """Load an analysis module from its canonical repository source path.

    A unique import name prevents similarly named report scripts from
    colliding.
    Reject missing or invalid module specifications rather than
    borrowing cached code.
    """
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    # A missing specification or loader is a real import failure, not a
    # nonoptional value that can safely be assumed by a static checker.
    if spec is None or spec.loader is None:
        raise ImportError(f'Cannot load analysis module: {relative}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Typed predicates for contracts_enabled; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyContractsEnabled:
    """Immutable named validators for contracts enabled."""

    ensure_03: Callable[[None], bool | str]
    ensure_04: Callable[[None], bool | str]


_DEAL_POLICY_04: Final[DealPolicyContractsEnabled] = (
    DealPolicyContractsEnabled(
        ensure_03=(lambda result: protected_history_intact()),
        ensure_04=(lambda result: reference_inputs_intact()),
    )
)


@pytest.fixture(autouse=True)
@deal.pre(_DEAL_POLICY_02.closed_protected_history_intact)
@deal.ensure(_DEAL_POLICY_04.ensure_03)
@deal.ensure(_DEAL_POLICY_04.ensure_04)
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
@deal.has('global', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def contracts_enabled() -> None:
    """Activate real Deal runtime contract checks for the pytest session.

    The tests deliberately reject invalid numerical inputs through
    preconditions.
    Do not downgrade failures to mere warnings or bypass the maintained
    validators.
    """
    deal.enable(warn=False)


# Typed predicates for hoeflin; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyHoeflin:
    """Immutable named validators for hoeflin callable boundaries."""

    ensure_03: Callable[[HoeflinNumbers], bool | str]
    ensure_04: Callable[[HoeflinNumbers], bool | str]
    ensure_05: Callable[[object], bool | str]


_DEAL_POLICY_05: Final[DealPolicyHoeflin] = DealPolicyHoeflin(
    ensure_03=(lambda result: protected_history_intact()),
    ensure_04=(lambda result: reference_inputs_intact()),
    ensure_05=(
        lambda result: isinstance(result, HoeflinNumbers)
        and callable(result.variance_factor)
        and callable(result.thresholds)
        and isinstance(result, ModuleType)
    ),
)


@pytest.fixture(scope='session')
@deal.pre(_DEAL_POLICY_02.closed_protected_history_intact)
@deal.ensure(_DEAL_POLICY_05.ensure_03)
@deal.ensure(_DEAL_POLICY_05.ensure_04)
@deal.ensure(_DEAL_POLICY_05.ensure_05)
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def hoeflin() -> HoeflinNumbers:
    """Provide the isolated Hoeflin calculation module for tests.

    Provide the isolated Hoeflin report calculation module for
    regression tests.

    Load the production verifier rather than a test-only approximation.
    Keep the same source and strict Deal checks used to regenerate the report.
    """
    module: object = load_script(
        'checked_hoeflin_numbers',
        'analyses/hoeflin-ferguson/scripts/verify_calculations.py',
    )
    # Keep the actual module, but reject missing/noncallable exports
    # independently of enabled Deal checks.
    if (
        not isinstance(module, HoeflinNumbers)
        or not all(
            callable(export)
            for export in (
                module.variance_factor,
                module.thresholds,
                module.mean_threshold,
                module.verify_csv,
                module.verify_source_values,
                module.verify_examples,
                module.write_csv,
                module.finite_real,
                module.valid_rows,
            )
        )
        or not isinstance(module, ModuleType)
    ):
        raise TypeError(
            'The hoeflin fixture requires the maintained numerical interface',
        )
    return module


# Typed predicates for towers; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyTowers:
    """Immutable named validators for towers callable boundaries."""

    ensure_03: Callable[[TowersNumbers], bool | str]
    ensure_04: Callable[[TowersNumbers], bool | str]
    ensure_05: Callable[[object], bool | str]


_DEAL_POLICY_06: Final[DealPolicyTowers] = DealPolicyTowers(
    ensure_03=(lambda result: protected_history_intact()),
    ensure_04=(lambda result: reference_inputs_intact()),
    ensure_05=(
        lambda result: isinstance(result, TowersNumbers)
        and callable(result.joint_tail)
        and callable(result.admission_rows)
        and isinstance(result, ModuleType)
    ),
)


@pytest.fixture(scope='session')
@deal.pre(_DEAL_POLICY_02.closed_protected_history_intact)
@deal.ensure(_DEAL_POLICY_06.ensure_03)
@deal.ensure(_DEAL_POLICY_06.ensure_04)
@deal.ensure(_DEAL_POLICY_06.ensure_05)
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def towers() -> TowersNumbers:
    """Provide the isolated Towers admission reference implementation to tests.

    Use the maintained Gaussian quadrature module and its original constants.
    Avoid accidentally importing the unrelated Hoeflin verifier of the
    same name.
    """
    module: object = load_script(
        'checked_towers_numbers',
        'analyses/towers-multiple-test-admissions/scripts/'
        'verify_calculations.py',
    )
    # Keep the actual module, but reject missing/noncallable exports
    # independently of enabled Deal checks.
    if (
        not isinstance(module, TowersNumbers)
        or not all(
            callable(export)
            for export in (
                module.joint_tail,
                module.admission_rows,
                module.probability_union,
                module.conditional_probability,
                module.close,
                module.basic_grid,
                module.verify_csv,
                module.verify_known_results,
                module.write_csv,
                module.finite_real,
                module.valid_admissions,
                module.valid_grid,
                module.valid_fields_rows,
            )
        )
        or not isinstance(module, ModuleType)
    ):
        raise TypeError(
            'The towers fixture requires the maintained numerical interface',
        )
    return module


# Typed predicates for coverage_checker; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
@dataclass(frozen=True, slots=True)
class DealPolicyCoverageChecker:
    """Immutable named validators for coverage checker."""

    ensure_03: Callable[[CoverageChecker], bool | str]
    ensure_04: Callable[[CoverageChecker], bool | str]
    ensure_05: Callable[[object], bool | str]


_DEAL_POLICY_07: Final[DealPolicyCoverageChecker] = DealPolicyCoverageChecker(
    ensure_03=(lambda result: protected_history_intact()),
    ensure_04=(lambda result: reference_inputs_intact()),
    ensure_05=(
        lambda result: isinstance(result, CoverageChecker)
        and callable(result.audit_file)
        and callable(result.python_files)
        and isinstance(result, ModuleType)
    ),
)


@pytest.fixture(scope='session')
@deal.pre(_DEAL_POLICY_02.closed_protected_history_intact)
@deal.ensure(_DEAL_POLICY_07.ensure_03)
@deal.ensure(_DEAL_POLICY_07.ensure_04)
@deal.ensure(_DEAL_POLICY_07.ensure_05)
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
@deal.pre(_DEAL_POLICY_01.closed_root_absolute)
@deal.pre(_DEAL_POLICY_01.closed_root_directory)
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
@deal.pre(_DEAL_POLICY_01.closed_reporting_run_json)
@deal.pre(
    _DEAL_POLICY_01.closed_thresholds_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_admission_probabilities_csv,
)
@deal.pre(
    _DEAL_POLICY_01.closed_check_contract_coverage_py,
)
@deal.pre(
    _DEAL_POLICY_01.closed_verification_check_static_lint_py,
)
def coverage_checker() -> CoverageChecker:
    """Provide the exact repository-wide Deal contract auditor to pytest.

    Tests exercise its real AST parser and file inventory, not a mock checker.
    The fixture keeps expected negative controls separate from
    maintained modules.
    """
    module: object = load_script(
        'checked_contract_coverage', 'verification/check_contract_coverage.py',
    )
    if (
        not isinstance(module, CoverageChecker)
        or not callable(module.audit_file)
        or not callable(module.is_contract)
        or not callable(module.python_files)
        or not isinstance(module, ModuleType)
    ):
        raise TypeError(
            'The coverage fixture requires the maintained auditor interface',
        )
    return module

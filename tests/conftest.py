"""Load standalone analysis scripts under distinct module names."""

import ast
import hashlib
import importlib.util
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType, ModuleType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable

import deal
import pytest

from library.python.statistics import AdmissionRow, GridRow
from verification.check_contract_coverage import FileAudit

# Pytest's documented scalar comparator returns an opaque comparison
# object. Keep that exact implementation and all caller-supplied rel/abs
# keywords; no test infers fields or a numerical type for the result.
# The callable is already known; this binding widens its return to object.
SCALAR_APPROX: Final[Callable[..., object]] = cast(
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


ROOT: Final[Path] = Path(__file__).resolve().parents[1]
# Canonical test infrastructure paths, shared by all guard policies.
# Path identities are fixed; file checks and content hashing still
# run at each applicable test boundary. No numerical oracle is shared.
RUN_MANIFEST_PATH: Final[Path] = ROOT.joinpath('reporting', 'run.json')
HOEFLIN_THRESHOLDS_PATH: Final[Path] = ROOT.joinpath(
    'analyses',
    'hoeflin-ferguson',
    'data',
    'thresholds.csv',
)
TOWERS_ADMISSIONS_PATH: Final[Path] = ROOT.joinpath(
    'analyses',
    'towers-multiple-test-admissions',
    'data',
    'admission_probabilities.csv',
)
CONTRACT_AUDITOR_PATH: Final[Path] = ROOT.joinpath(
    'verification',
    'check_contract_coverage.py',
)
STATIC_LINT_PATH: Final[Path] = ROOT.joinpath(
    'verification',
    'check_static_lint.py',
)
CONTRACT_NEGATIVE_PATH: Final[Path] = ROOT.joinpath(
    'tests',
    'fixtures',
    'contract_negative_control.py',
)
DIVISION_PROBE_PATH: Final[Path] = ROOT.joinpath(
    'tests',
    'fixtures',
    'nonzero_division_lint_probe.py',
)
STATIC_LINT_TEST_PATH: Final[Path] = ROOT.joinpath(
    'tests',
    'test_static_lint_contracts.py',
)
COVERAGE_TEST_PATH: Final[Path] = ROOT.joinpath(
    'tests',
    'test_contract_coverage.py',
)
CONFTEST_PATH: Final[Path] = ROOT.joinpath('tests', 'conftest.py')
CONTRACT_WORKFLOW_PATH: Final[Path] = ROOT.joinpath(
    '.github',
    'workflows',
    'python-contracts.yml',
)
AGENT_POLICY_PATH: Final[Path] = ROOT.joinpath('AGENTS.md')
DEV_REQUIREMENTS_PATH: Final[Path] = ROOT.joinpath('requirements-dev.txt')
NUMERIC_LIBRARY_PATH: Final[Path] = ROOT.joinpath(
    'library',
    'python',
    'numeric.py',
)
STATISTICS_LIBRARY_PATH: Final[Path] = ROOT.joinpath(
    'library',
    'python',
    'statistics.py',
)
SIMULATION_SOURCE_PATH: Final[Path] = ROOT.joinpath('reporting', 'simulate.py')
PROVENANCE_SOURCE_PATH: Final[Path] = ROOT.joinpath(
    'reporting',
    'provenance.py',
)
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

    guard_pre_root_absolute: _PolicyValidator1 = lambda _: ROOT.is_absolute()
    guard_pre_root_exists: _PolicyValidator1 = lambda _: ROOT.is_dir()
    guard_pre_protected_inventory_present: _PolicyValidator1 = lambda _: bool(
        _PROTECTED_HASHES,
    )
    guard_pre_reference_inventory_present: _PolicyValidator1 = lambda _: bool(
        _REFERENCE_HASHES,
    )
    guard_pre_reporting_run_json_file: _PolicyValidator1 = lambda _: (
        RUN_MANIFEST_PATH.is_file()
    )
    guard_pre_analyses_hoefli__data_thresholds_csv_file: _PolicyValidator1 = (
        lambda _: HOEFLIN_THRESHOLDS_PATH.is_file()
    )
    guard_pre_towers_admission_csv_file: _PolicyValidator1 = lambda _: (
        TOWERS_ADMISSIONS_PATH.is_file()
    )
    guard_pre_verification_ch_contract_coverage_py_file: _PolicyValidator1 = (
        lambda _: CONTRACT_AUDITOR_PATH.is_file()
    )
    guard_pre_verification_check_static_lint_py_file: _PolicyValidator1 = (
        lambda _: STATIC_LINT_PATH.is_file()
    )
    guard_post_returns_none: _PolicyValidator1 = lambda result: result is None
    # Typed predicates for protected_history_intact; input and result types

    # mirror its signature.

    # Preserve the complete original lambda and its runtime argument names.

    # Runtime return-class validation must be able to inspect an arbitrary

    # object.
    r72_check_protected_history_intact_post_02: Callable[
        [object], bool | str,
    ] = lambda result: isinstance(result, bool)
    closed_reference_inventory_present: Callable[[], bool] = lambda: bool(
        _REFERENCE_HASHES,
    )
    closed_protected_inventory_present: Callable[[], bool] = lambda: bool(
        _PROTECTED_HASHES,
    )


_DEAL_POLICY_01: Final[DealPolicyProtectedHistoryIntact] = (
    DealPolicyProtectedHistoryIntact()
)


@dataclass(frozen=True, slots=True)
class DealPolicyProtectedHistoryIntactCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    r72_check_protected_history_intact_ensure_03: Callable[[bool], bool | str]


_DEAL_POLICY_01_COLLECTION: Final[
    DealPolicyProtectedHistoryIntactCollectionChecks
] = DealPolicyProtectedHistoryIntactCollectionChecks(
    r72_check_protected_history_intact_ensure_03=(
        lambda result: (
            not result
            or all(
                (
                    path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == digest
                    for path, digest in _PROTECTED_HASHES
                ),
            )
        )
    ),
)


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
# Contract: Before call: (_PROTECTED_HASHES is truthy (nonempty or nonzero);
#   and for every (path, digest) in _PROTECTED_HASHES, (path is an instance of
#   Path; and path is an absolute path; and path lies within ROOT; and digest
#   is an instance of str; and the number of items in digest equals 64)).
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
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_01.r72_check_protected_history_intact_post_02)
# Contract: Input/output relation: if result is truthy, then for every (path,
#   digest) in _PROTECTED_HASHES, (path is an existing file; and
#   hashlib.sha256(path.read_bytes()).hexdigest() equals digest).
@deal.ensure(
    _DEAL_POLICY_01_COLLECTION.r72_check_protected_history_intact_ensure_03,
)
# Contract: Allow only these declared Deal effects: read.
@deal.has('read')
# Contract: No exception may escape this callable.
@deal.raises()
# The compound precondition already checks this snapshot's nonemptiness,
# containment and digest length; do not count those propositions twice.
# Retain the independent cross-snapshot and infrastructure checks.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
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
    )
)


# Contract: Before call: (_REFERENCE_HASHES is truthy (nonempty or nonzero);
#   and for every (path, digest) in _REFERENCE_HASHES, (path is an instance of
#   Path; and path is an absolute path; and path lies within ROOT; and digest
#   is an instance of str; and the number of items in digest equals 64)).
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
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_01.r72_check_protected_history_intact_post_02)
# Contract: Input/output relation: if result is truthy, then for every (path,
#   digest) in _REFERENCE_HASHES, (path is an existing file; and
#   hashlib.sha256(path.read_bytes()).hexdigest() equals digest).
@deal.ensure(_DEAL_POLICY_02.ensure_03)
# Contract: Allow only these declared Deal effects: read.
@deal.has('read')
# Contract: No exception may escape this callable.
@deal.raises()
# The compound precondition already checks this snapshot's nonemptiness,
# containment and digest length; do not count those propositions twice.
# Retain the independent cross-snapshot and infrastructure checks.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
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


class DealPolicyImportedTestFixtures(NamedTuple):
    """Check imported modules and the protected-input frame of fixtures."""

    fixture_history: Callable[[object], bool] = lambda result: (
        protected_history_intact()
    )
    fixture_reference: Callable[[object], bool] = lambda result: (
        reference_inputs_intact()
    )
    script_loader_pre_01: Callable[[object, object], bool | str] = (
        lambda name, relative: (
            isinstance(name, str)
            and name.isidentifier()
            and isinstance(relative, str)
            and (ROOT / relative).resolve().is_relative_to(ROOT)
            and (ROOT / relative).is_file()
            and relative.endswith('.py')
        )
    )
    script_loader_ensure_02: Callable[[str, str, object], bool | str] = (
        lambda name, relative, result: (
            isinstance(result, ModuleType)
            and result.__name__ == name
            and isinstance(result.__file__, str)
            and (
                Path(result.__file__).resolve() == (ROOT / relative).resolve()
            )
        )
    )
    script_loader_ensure_03: Callable[[str, str, ModuleType], bool | str] = (
        lambda name, relative, result: sys.modules.get(name) is result
    )
    hoeflin_fixture_ensure_05: Callable[
        [object], bool | str,
    ] = lambda result: (
        isinstance(result, HoeflinNumbers)
        and callable(result.variance_factor)
        and callable(result.thresholds)
        and isinstance(result, ModuleType)
    )
    towers_fixture_ensure_05: Callable[[object], bool | str] = lambda result: (
        isinstance(result, TowersNumbers)
        and callable(result.joint_tail)
        and callable(result.admission_rows)
        and isinstance(result, ModuleType)
    )
    coverage_fixture_ensure_05: Callable[[object], bool | str] = (
        lambda result: (
            isinstance(result, CoverageChecker)
            and callable(result.audit_file)
            and callable(result.python_files)
            and isinstance(result, ModuleType)
        )
    )


_DEAL_POLICY_03: Final[DealPolicyImportedTestFixtures] = (
    DealPolicyImportedTestFixtures()
)


# Contract: Before call: (name is an instance of str; and name is a valid
#   identifier; and relative is an instance of str; and the resolved path of
#   ROOT / relative lies within ROOT; and ROOT / relative is an existing file;
#   and relative ends with '.py').
@deal.pre(_DEAL_POLICY_03.script_loader_pre_01)
# Contract: Input/output relation: (result is an instance of ModuleType; and
#   result.__name__ equals name; and result.__file__ is an instance of str; and
#   the resolved path of Path(result.__file__) equals the resolved path of ROOT
#   / relative).
@deal.ensure(_DEAL_POLICY_03.script_loader_ensure_02)
# Contract: Input/output relation: sys.modules.get(name) is identical to
#   result.
@deal.ensure(_DEAL_POLICY_03.script_loader_ensure_03)
# Contract: Permit only these exception types to escape: OSError, ImportError,
#   SyntaxError, ValueError.
@deal.raises(OSError, ImportError, SyntaxError, ValueError)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.guard_pre_protected_inventory_present)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.guard_pre_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_reporting_run_json_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_analyses_hoefli__data_thresholds_csv_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(
    _DEAL_POLICY_01.guard_pre_towers_admission_csv_file,
)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_DEAL_POLICY_01.guard_pre_verification_ch_contract_coverage_py_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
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


@pytest.fixture(autouse=True)
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Input/output relation: the protected historical artifacts remain
#   intact.
@deal.ensure(_DEAL_POLICY_03.fixture_history)
# Contract: Input/output relation: the reference input files retain their
#   recorded integrity.
@deal.ensure(_DEAL_POLICY_03.fixture_reference)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: global, stderr, read.
@deal.has('global', 'stderr', 'read')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
def contracts_enabled() -> None:
    """Activate real Deal runtime contract checks for the pytest session.

    The tests deliberately reject invalid numerical inputs through
    preconditions.
    Do not downgrade failures to mere warnings or bypass the maintained
    validators.
    """
    deal.enable(warn=False)


@pytest.fixture(scope='session')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Input/output relation: the protected historical artifacts remain
#   intact.
@deal.ensure(_DEAL_POLICY_03.fixture_history)
# Contract: Input/output relation: the reference input files retain their
#   recorded integrity.
@deal.ensure(_DEAL_POLICY_03.fixture_reference)
# Contract: Input/output relation: (result is an instance of HoeflinNumbers;
#   and result.variance_factor is callable; and result.thresholds is callable;
#   and result is an instance of ModuleType).
@deal.ensure(_DEAL_POLICY_03.hoeflin_fixture_ensure_05)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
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


@pytest.fixture(scope='session')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Input/output relation: the protected historical artifacts remain
#   intact.
@deal.ensure(_DEAL_POLICY_03.fixture_history)
# Contract: Input/output relation: the reference input files retain their
#   recorded integrity.
@deal.ensure(_DEAL_POLICY_03.fixture_reference)
# Contract: Input/output relation: (result is an instance of TowersNumbers; and
#   result.joint_tail is callable; and result.admission_rows is callable; and
#   result is an instance of ModuleType).
@deal.ensure(_DEAL_POLICY_03.towers_fixture_ensure_05)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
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


@pytest.fixture(scope='session')
# Contract: Before call: the protected historical artifacts remain intact.
@deal.pre(protected_history_intact)
# Contract: Input/output relation: the protected historical artifacts remain
#   intact.
@deal.ensure(_DEAL_POLICY_03.fixture_history)
# Contract: Input/output relation: the reference input files retain their
#   recorded integrity.
@deal.ensure(_DEAL_POLICY_03.fixture_reference)
# Contract: Input/output relation: (result is an instance of CoverageChecker;
#   and result.audit_file is callable; and result.python_files is callable; and
#   result is an instance of ModuleType).
@deal.ensure(_DEAL_POLICY_03.coverage_fixture_ensure_05)
# Contract: Allow only these declared Deal effects: read, write, import,
#   global.
@deal.has('read', 'write', 'import', 'global')
# Independently guard source ownership, input integrity and required
# test infrastructure.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: _PROTECTED_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_protected_inventory_present)
# Contract: Before call: _REFERENCE_HASHES is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.closed_reference_inventory_present)
# Contract: Before call: the number of items in {path for path, _ in
#   _PROTECTED_HASHES} equals the number of items in _PROTECTED_HASHES.
@deal.pre(
    lambda *args, **kwargs: len({path for path, _ in _PROTECTED_HASHES})
    == len(_PROTECTED_HASHES),
)
# Contract: Before call: for every (path, _) in _PROTECTED_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _PROTECTED_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _PROTECTED_HASHES
    ),
)
# Contract: Before call: for every (path, _) in _REFERENCE_HASHES, path lies
#   within ROOT.
@deal.pre(
    lambda *args, **kwargs: all(
        path.is_relative_to(ROOT) for path, _ in _REFERENCE_HASHES
    ),
)
# Contract: Before call: for every (_, digest) in _REFERENCE_HASHES, the number
#   of items in digest equals 64.
@deal.pre(
    lambda *args, **kwargs: all(
        len(digest) == 64 for _, digest in _REFERENCE_HASHES
    ),
)
# Contract: Before call: RUN_MANIFEST_PATH is an existing file.
@deal.pre(RUN_MANIFEST_PATH.is_file)
# Contract: Before call: HOEFLIN_THRESHOLDS_PATH is an existing file.
@deal.pre(HOEFLIN_THRESHOLDS_PATH.is_file)
# Contract: Before call: TOWERS_ADMISSIONS_PATH is an existing file.
@deal.pre(TOWERS_ADMISSIONS_PATH.is_file)
# Contract: Before call: CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: STATIC_LINT_PATH is an existing file.
@deal.pre(STATIC_LINT_PATH.is_file)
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


# Independent synthetic two-test model, shared by the block finalization and
# scalar moment regression tests. Each test still declares its own stream
# identifiers and sample counts. The mapping cannot be mutated by a test.
HOEFLIN_SYNTHETIC_MODEL: Final[Mapping[str, int | float]] = MappingProxyType(
    {
        'n': 2,
        'theory_mean': 0.0,
        'theory_variance': 1.0,
        'theory_sd': 0.8**0.5,
        'theory_mse': 0.25,
    },
)

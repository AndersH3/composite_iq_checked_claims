"""Structural interfaces for the independently loaded verifier fixtures.

Runtime presence checks and precise static signatures share one source.
No test oracle or fixture execution is deferred to this module.
Researcher/requester: Anders Hellström; AI-assisted refactoring.
"""

import ast
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

from library.python.statistics import AdmissionRow, GridRow
from verification.check_contract_coverage import FileAudit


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

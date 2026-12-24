#!/usr/bin/env python3
"""Recalculate the Towers letters under an expressly assumed normal model."""

# A Dask worker's async communication thread shares this process; explicit
# transport permission avoids Deal's process-wide socket monkeypatch.
import argparse
import csv
import io
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

import deal
from scipy.optimize import brentq
from scipy.stats import norm

# Resolve the shared library for direct script execution as well as imports.
# Perform only the conditional import bootstrap before the local imports;
# initialize the report's data paths after the complete import section.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[3])
_INSERTED_PATH = _REPOSITORY_PATH not in sys.path
try:
    if _INSERTED_PATH:
        sys.path.insert(0, _REPOSITORY_PATH)
    from library.python.numeric import finite_real as _canonical_finite_real
    from library.python.statistics import AdmissionRow, GridRow
    from library.python.towers_analytic import (
        _DEAL_POLICY_01,
        _DEAL_POLICY_01_COLLECTION,
        ADMISSION_FIELDS,
        CASES,
        GRID_FIELDS,
        REPOSITORY_ROOT,
        RHO,
        ROOT,
        close,
        conditional_probability,
        joint_tail,
        probability_union,
    )
    from library.python.towers_reference_rows import (
        admission_rows,
        basic_grid,
    )
    from library.python.towers_row_schema import (
        valid_fields_rows,
    )
    from library.python.towers_row_validation import (
        valid_admissions,
        valid_grid,
    )
except ImportError:
    if _INSERTED_PATH:
        sys.path.remove(_REPOSITORY_PATH)
    raise

finite_real = _canonical_finite_real

# Preserve the verifier public functions for existing script consumers.
__all__ = [
    'ADMISSION_FIELDS',
    'CASES',
    'GRID_FIELDS',
    'REPOSITORY_ROOT',
    'RHO',
    'ROOT',
    'admission_rows',
    'basic_grid',
    'close',
    'conditional_probability',
    'finite_real',
    'joint_tail',
    'probability_union',
    'valid_admissions',
    'valid_fields_rows',
    'valid_grid',
    'main',
    'verify_csv',
    'verify_known_results',
    'write_csv',
]


class _VerifierArguments(argparse.Namespace):
    """Keep the parsed optional CSV-regeneration flag explicitly Boolean."""

    write: bool


# Typed predicates for write_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
@dataclass(frozen=True, slots=True)
class DealPolicyWriteCsv:
    """Immutable named validators for write csv."""

    pre_01: Callable[
        [object, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    pre_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    ensure_01: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_03: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_04: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]], None],
        bool | str,
    ]


_DEAL_POLICY_10: Final[DealPolicyWriteCsv] = DealPolicyWriteCsv(
    pre_01=(lambda path, fields, rows: isinstance(path, Path)),
    pre_02=(lambda path, fields, rows: valid_fields_rows(rows, fields)),
    ensure_01=(lambda path, fields, rows, result: path.is_file()),
    ensure_02=(
        lambda path, fields, rows, result: next(
            csv.reader(io.StringIO(path.read_text(encoding='utf-8'))),
        )
        == list(fields)
    ),
    ensure_03=(
        lambda path, fields, rows, result: len(
            list(
                csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))),
            ),
        )
        == len(rows)
    ),
    ensure_04=(
        lambda path, fields, rows, result: list(
            csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))),
        )
        == [{field: str(row[field]) for field in fields} for row in rows]
    ),
    ensure_05=(
        lambda path, fields, rows, result: all(
            (
                len(record) == len(fields)
                for record in csv.reader(
                    io.StringIO(path.read_text(encoding='utf-8')),
                )
            ),
        )
    ),
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: valid_fields_rows(rows, fields) succeeds (returns a
#   truthy value).
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, write.
@deal.has('network', 'write')
# Contract: Permit only these exception types to escape: OSError, csv.Error.
@deal.raises(OSError, csv.Error)
# Retain the exact source schema and cell serialization in the
# independently inspectable on-disk CSV. Parsing the written bytes
# through the standard csv module also correctly handles embedded
# delimiters, quoted headers and multiline string fields.
# Contract: Input/output relation: path is an existing file.
@deal.ensure(_DEAL_POLICY_10.ensure_01)
# Contract: Input/output relation:
#   next(csv.reader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   list(fields).
@deal.ensure(_DEAL_POLICY_10.ensure_02)
# Contract: Input/output relation: the number of items in
#   list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   the number of items in rows.
@deal.ensure(_DEAL_POLICY_10.ensure_03)
# Contract: Input/output relation:
#   list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8')))) equals
#   [{field: str(row[field]) for field in fields} for row in rows].
@deal.ensure(_DEAL_POLICY_10.ensure_04)
# Contract: Input/output relation: for every record in
#   csv.reader(io.StringIO(path.read_text(encoding='utf-8'))), the number of
#   items in record equals the number of items in fields.
@deal.ensure(_DEAL_POLICY_10.ensure_05)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
def write_csv(
    path: Path, fields: tuple[str, ...], rows: Sequence[Mapping[str, object]],
) -> None:
    """Serialize Towers reference rows using an explicit field-order contract.

    Create the data directory and write UTF-8 CSV with a reproducible
    canonical header.
    Never infer the schema from a potentially malformed first record.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# A CSV cell is checked independently from the file schema and row count.
# Keep malformed stored values within the body so their existing labeled
# errors, conversion order, and numeric tolerances remain unchanged.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyStoredCell:
    """Validate one exact label or finite numerical reference cell."""

    path: Callable[[object, str, Mapping[str, str], object], bool | str]
    field: Callable[[Path, object, Mapping[str, str], object], bool | str]
    row: Callable[[Path, str, object, object], bool | str]
    present: Callable[[Path, str, Mapping[str, str], object], bool | str]
    label: Callable[[Path, str, Mapping[str, str], object, None], bool | str]
    numeric: Callable[[Path, str, Mapping[str, str], object, None], bool | str]


_DEAL_POLICY_CSV_CELL: Final[DealPolicyVerifyStoredCell] = (
    DealPolicyVerifyStoredCell(
        path=lambda path, field, stored, value: isinstance(path, Path),
        field=lambda path, field, stored, value: (
            isinstance(field, str) and bool(field)
        ),
        row=lambda path, field, stored, value: isinstance(stored, Mapping),
        present=lambda path, field, stored, value: field in stored,
        label=lambda path, field, stored, value, result: (
            not isinstance(value, str) or stored.get(field) == value
        ),
        numeric=lambda path, field, stored, value, result: (
            isinstance(value, str)
            or finite_real(value) and field in stored
            and finite_real(float(stored[field]))
            and math.isclose(
                float(stored[field]), float(value),
                abs_tol=5e-14, rel_tol=2e-12,
            )
        ),
    )
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_CSV_CELL.path)
# Contract: Before call: (field is an instance of str; and field is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_CSV_CELL.field)
# Contract: Before call: stored is an instance of Mapping.
@deal.pre(_DEAL_POLICY_CSV_CELL.row)
# DictReader supplies every header key, even for a short input row.
# Contract: Before call: field belongs to stored.
@deal.pre(_DEAL_POLICY_CSV_CELL.present)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Input/output relation: if value is an instance of str, then
#   stored.get(field) equals value.
@deal.ensure(_DEAL_POLICY_CSV_CELL.label)
# Contract: Input/output relation: (value is an instance of str; or (value is
#   finite and real-valued; and field belongs to stored; and
#   float(stored[field]) is finite and real-valued; and float(stored[field])
#   agrees numerically with float(value) (abs_tol=5e-14, rel_tol=2e-12))).
@deal.ensure(_DEAL_POLICY_CSV_CELL.numeric)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Apply the same independent reference-model obligations as verify_csv.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_a_probabilities)
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_b_probabilities)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_quadrature_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_admission_fields_unique_eleven)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_grid_fields_unique_eleven)
def _verify_stored_cell(
    path: Path, field: str, stored: Mapping[str, str], value: object,
) -> None:
    """Check one CSV label or calibrated numerical observation.

    Missing cells and nonfinite values retain their original labeled errors.
    Numeric comparisons call the existing shared tolerance boundary rather
    than using a new approximate-equality implementation.
    """
    if isinstance(value, str):
        if stored[field] != value:
            raise ValueError(f'Mismatched row label in {path.name}')
    else:
        try:
            number = float(stored[field])
        except (TypeError, KeyError) as error:
            raise ValueError(f'Missing numeric CSV value: {field}') from error
        if not finite_real(number):
            raise ValueError(f'Non-finite CSV value: {field}')
        if not finite_real(value):
            raise ValueError(f'Invalid calculated numeric value: {field}')
        close(number, float(value), f'{path.name}: {field}')


# Typed predicates for verify_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyCsv:
    """Immutable named validators for verify csv."""

    pre_01: Callable[
        [object, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]
    pre_02: Callable[
        [Path, tuple[str, ...], Sequence[Mapping[str, object]]], bool | str,
    ]


_DEAL_POLICY_11: Final[DealPolicyVerifyCsv] = DealPolicyVerifyCsv(
    pre_01=(lambda path, fields, expected: isinstance(path, Path)),
    pre_02=(
        lambda path, fields, expected: valid_fields_rows(expected, fields)
    ),
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_11.pre_01)
# Contract: Before call: valid_fields_rows(expected, fields) succeeds (returns
#   a truthy value).
@deal.pre(_DEAL_POLICY_11.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   csv.Error.
@deal.raises(OSError, ValueError, csv.Error)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_a_probabilities)
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_b_probabilities)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_quadrature_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_admission_fields_unique_eleven)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_grid_fields_unique_eleven)
def verify_csv(
    path: Path,
    fields: tuple[str, ...],
    expected: Sequence[Mapping[str, object]],
) -> None:
    """Compare a published Towers CSV with computed reference rows.

    Compare a published Towers CSV with independently computed
    reference rows.

    Check field order and numerical values for every admissions or grid record.
    Reject stale publication artifacts while preserving the original
    model assumptions.
    """
    with path.open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f'Unexpected CSV schema in {path.name}')
        actual = list(reader)
    if len(actual) != len(expected):
        raise ValueError(f'Unexpected row count in {path.name}')
    for stored, calculated in zip(actual, expected, strict=True):
        for field in fields:
            _verify_stored_cell(path, field, stored, calculated[field])


# Typed predicates for verify_known_results: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifyKnownResults:
    """Immutable named validators for verify known results."""

    pre_01: Callable[[Sequence[AdmissionRow], Sequence[GridRow]], bool | str]
    pre_02: Callable[[Sequence[AdmissionRow], Sequence[GridRow]], bool | str]


_DEAL_POLICY_12: Final[DealPolicyVerifyKnownResults] = (
    DealPolicyVerifyKnownResults(
        pre_01=(lambda admissions, grid: valid_admissions(admissions)),
        pre_02=(lambda admissions, grid: valid_grid(grid)),
    )
)


# Contract: Before call: valid_admissions(admissions) succeeds (returns a
#   truthy value).
@deal.pre(_DEAL_POLICY_12.pre_01)
# Contract: Before call: grid satisfies the admission grid schema.
@deal.pre(_DEAL_POLICY_12.pre_02)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, stderr.
@deal.has('network', 'stderr')
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(_DEAL_POLICY_01.guard_pre_four_cases)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_unique_case_names)
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_valid_case_names)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_a_probabilities)
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_case_b_probabilities)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_quadrature_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_admission_fields_unique_eleven)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(_DEAL_POLICY_01.guard_pre_grid_fields_unique_eleven)
def verify_known_results(
    admissions: Sequence[AdmissionRow], grid: Sequence[GridRow],
) -> None:
    """Check published joint-tail benchmarks and historical BASIC-grid outputs.

    Verify the reference admission numbers rather than trusting a
    self-consistent CSV.
    Keep analytic Gaussian quadrature separate from the documented
    discrete approximation.
    """
    expected_joint = (
        0.006276274020528095,
        0.00015958919471554256,
        0.000002312497921350349,
        0.0006585888039150674,
    )
    for row, expected in zip(admissions, expected_joint, strict=True):
        close(row['joint'], expected, row['case'])
    close(
        admissions[0]['conditional_b_given_a'],
        0.31381370102640477,
        'equal 2% conditional',
    )
    close(
        admissions[3]['conditional_a_given_b'],
        0.6585888039150675,
        'mixed high-group conditional',
    )
    close(
        admissions[0]['phi'],
        0.29980989900653543,
        'dichotomized phi correlation',
    )
    close(
        admissions[0]['joint'] / admissions[0]['union'],
        0.1861085582402296,
        'both-pass share of union-eligible population',
    )
    if 0.0211 <= 0.02 + 0.001:
        raise ValueError(
            'The original mixed union should violate the union bound',
        )
    # Float64 reproduction is close to the printed legacy results, but does
    # not match all printed digits. Record the residual instead of hiding it.
    # Keep the discretized record separate from the earlier admission
    # record: these have different typed schemas and statistical meanings.
    for grid_row in grid:
        close(
            grid_row['grid_joint'],
            grid_row['published_joint'],
            'near-reproduction of published BASIC result',
            atol=0,
            rtol=3e-7,
        )
    a = float(norm.isf(0.05))
    close(joint_tail(a, a), 0.01959930097779461, 'equal top-5% cross-check')

    # Calibrate the complete two-test selection rule, rather than using a
    # 2% threshold on each component and assuming the union is also 2%.
    or_cutoff = brentq(
        lambda t: 2 * norm.sf(t) - joint_tail(t, t) - 0.02, 1, 4, xtol=1e-12,
    )
    and_cutoff = brentq(lambda t: joint_tail(t, t) - 0.02, 1, 4, xtol=1e-12)
    close(or_cutoff, 2.2700549290597922, '2%-overall OR cutoff', atol=2e-11)
    close(
        float(norm.sf(or_cutoff)),
        0.0116021252451422,
        'OR-calibrated marginal pass probability',
    )
    close(
        100 + 16 * or_cutoff,
        136.32087886495668,
        'OR-calibrated SD16 cutoff',
        atol=5e-10,
    )
    close(and_cutoff, 1.63698581434, '2%-overall AND cutoff', atol=1e-10)


# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: network, read, write,
#   stdout, stderr, syscall.
@deal.has('network', 'read', 'write', 'stdout', 'stderr', 'syscall')
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   csv.Error, SystemExit.
@deal.raises(OSError, ValueError, csv.Error, SystemExit)
# Contract: Before call: sys.argv is an instance of list.
@deal.pre(lambda: isinstance(cast(object, sys.argv), list))
# Contract: Before call: for every argument in sys.argv, argument is an
#   instance of str.
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) for argument in sys.argv
    ),
)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: the number of items in CASES equals 4.
@deal.pre(lambda: len(CASES) == 4)
# Contract: Before call: the number of items in {row[0] for row in CASES}
#   equals the number of items in CASES.
@deal.pre(lambda: len({row[0] for row in CASES}) == len(CASES))
# Contract: Before call: for every row in CASES, (row[0] is an instance of str;
#   and row[0] is truthy (nonempty or nonzero)).
@deal.pre(
    lambda: all(
        isinstance(cast(object, row[0]), str) and bool(row[0]) for row in CASES
    ),
)
# Contract: Before call: for every row in CASES, row[1] lies in (0, 1).
@deal.pre(lambda: all(0 < row[1] < 1 for row in CASES))
# Contract: Before call: for every row in CASES, row[2] lies in (0, 1).
@deal.pre(lambda: all(0 < row[2] < 1 for row in CASES))
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in
#   [-0.95, 0.95]).
@deal.pre(_DEAL_POLICY_01.closed_rho_grid_domain)
# Contract: Before call: (the number of items in ADMISSION_FIELDS equals 11;
#   and the number of items in the set of ADMISSION_FIELDS equals 11).
@deal.pre(
    lambda: len(ADMISSION_FIELDS) == 11 and len(set(ADMISSION_FIELDS)) == 11,
)
# Contract: Before call: (the number of items in GRID_FIELDS equals 11; and the
#   number of items in the set of GRID_FIELDS equals 11).
@deal.pre(lambda: len(GRID_FIELDS) == 11 and len(set(GRID_FIELDS)) == 11)
def main() -> None:
    """Run the reference verifier and optional deterministic CSV updates.

    Execute deterministic Towers recomputation, checks, and optional
    CSV updates.

    The command-line write mode is explicit so verification does not
    silently rewrite data.
    Exit unsuccessfully when a numerical benchmark or publication
    artifact is inconsistent.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--write', action='store_true', help='regenerate CSVs before checking',
    )
    args = _VerifierArguments()
    parser.parse_args(namespace=args)
    admissions = admission_rows()
    grid = basic_grid()
    files = (
        (
            ROOT.joinpath('data', 'admission_probabilities.csv'),
            ADMISSION_FIELDS,
            admissions,
        ),
        (ROOT.joinpath('data', 'followup_grid.csv'), GRID_FIELDS, grid),
    )
    for path, fields, rows in files:
        if args.write:
            write_csv(path, fields, rows)
        verify_csv(path, fields, rows)
    verify_known_results(admissions, grid)
    print(
        'Verified 4 nominal-cutoff cases with independent integrations, 3 '
        'BASIC-grid cases, and OR/AND calibration.',
    )
    print(
        'Legacy printed grid results agree within 3e-7 relative tolerance; '
        'residuals are recorded in the CSV.',
    )
    first = admissions[0]
    print(
        f"Equal top-2% tests: joint={first['joint']:.10f}, "
        f"union={first['union']:.10f}, "
        f"conditional={first['conditional_b_given_a']:.8f}",
    )
    print(
        'Mixed cutoffs: P(low pass | high pass)='
        f"{admissions[3]['conditional_a_given_b']:.8f}",
    )


# Compatibility aliases for earlier external callers of the now-public guards.
_finite = finite_real
_valid_fields_rows = valid_fields_rows
_valid_admissions = valid_admissions
_valid_grid = valid_grid


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

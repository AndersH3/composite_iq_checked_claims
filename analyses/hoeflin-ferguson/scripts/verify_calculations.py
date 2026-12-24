#!/usr/bin/env python3
"""Recompute conditional normal results and verify report data."""

import argparse
import csv
import math
import re
import sys
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal
from scipy.stats import norm

# Resolve the shared library for direct script execution as well as imports.
# Perform only the conditional import bootstrap before the local imports;
# initialize the report's data paths after the complete import section.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[3])
with ExitStack() as _import_rollback:
    if _REPOSITORY_PATH not in sys.path:
        sys.path.insert(0, _REPOSITORY_PATH)
        _import_rollback.callback(sys.path.remove, _REPOSITORY_PATH)
    from library.python import hoeflin_thresholds
    from library.python.numeric import exact_python_int
    from library.python.numeric import finite_real as _canonical_finite_real
    # Keep the resolved root on success for later imports by Deal and Dask.
    # On failure, ExitStack restores a path inserted by this module only.
    _import_rollback.pop_all()

# Public compatibility alias retains the exact imported predicate identity.
finite_real = _canonical_finite_real

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = ROOT.parents[1]
CSV_PATH = ROOT / 'data' / 'thresholds.csv'
TEX_PATH = ROOT / 'composite_iq_analysis.tex'
# The calculation functions and model constants share their canonical owner.
RHO = hoeflin_thresholds.RHO
Q = hoeflin_thresholds.Q
COUNTS = hoeflin_thresholds.COUNTS
variance_factor = hoeflin_thresholds.variance_factor
mean_threshold = hoeflin_thresholds.mean_threshold
_positive_ratio = hoeflin_thresholds.positive_ratio
valid_rows = hoeflin_thresholds.valid_rows
thresholds = hoeflin_thresholds.thresholds
FIELDS = ('tests', 'mean_z', 'mean_score_sd16')


class _VerifierArguments(argparse.Namespace):
    """Keep the parsed optional CSV-regeneration flag explicitly Boolean."""

    write: bool


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool]


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
class DealPolicyHoeflinVerifierGuards(NamedTuple):
    """Immutable file and analytic-inventory checks for the verifier."""

    guard_post_returns_none: _PolicyValidator1 = lambda result: result is None
    guard_pre_root_absolute: _PolicyValidator1 = lambda _: ROOT.is_absolute()
    guard_pre_root_exists: _PolicyValidator1 = lambda _: ROOT.is_dir()
    guard_pre_counts_begin_one: _PolicyValidator1 = lambda _: COUNTS[0] == 1
    guard_pre_counts_end_thousand: _PolicyValidator1 = lambda _: (
        COUNTS[-1] == 1000
    )
    guard_pre_eight_counts: _PolicyValidator1 = lambda _: len(COUNTS) == 8
    guard_pre_counts_sorted: _PolicyValidator1 = lambda _: (
        tuple(sorted(COUNTS)) == COUNTS
    )
    guard_pre_counts_unique: _PolicyValidator1 = lambda _: (
        len(set(COUNTS)) == len(COUNTS)
    )
    guard_pre_rho_in_unit_interval: _PolicyValidator1 = lambda _: (
        finite_real(RHO) and 0 <= RHO <= 1
    )
    guard_pre_quantile_in_domain: _PolicyValidator1 = lambda _: (
        finite_real(Q) and 0 < Q <= 10
    )
    guard_pre_fields_exact: _PolicyValidator1 = lambda _: (
        FIELDS == ('tests', 'mean_z', 'mean_score_sd16')
    )
    guard_pre_three_fields: _PolicyValidator1 = lambda _: len(FIELDS) == 3
    guard_pre_fields_unique: _PolicyValidator1 = lambda _: (
        len(set(FIELDS)) == len(FIELDS)
    )
    guard_pre_csv_suffix: _PolicyValidator1 = lambda _: (
        CSV_PATH.suffix == '.csv'
    )
    closed_finite_q_domain: Callable[[], bool] = lambda: (
        finite_real(Q) and 0 < Q <= 10
    )
    closed_first_count: Callable[[], bool] = lambda: COUNTS[0] == 1
    closed_last_count: Callable[[], bool] = lambda: COUNTS[-1] == 1000
    closed_eight_counts: Callable[[], bool] = lambda: len(COUNTS) == 8
    closed_counts_ordered: Callable[[], bool] = lambda: (
        tuple(sorted(COUNTS)) == COUNTS
    )
    closed_counts_distinct: Callable[[], bool] = lambda: (
        len(set(COUNTS)) == len(COUNTS)
    )
    closed_rho_unit_domain: Callable[[], bool] = lambda: (
        finite_real(RHO) and 0 <= RHO <= 1
    )


_DEAL_POLICY_01: Final[DealPolicyHoeflinVerifierGuards] = (
    DealPolicyHoeflinVerifierGuards()
)


@dataclass(frozen=True, slots=True)
class DealPolicyVarianceFactorCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    guard_pre_counts_positive_integers: _PolicyValidator1
    closed_counts_positive_exact_integers: Callable[[], bool]


_DEAL_POLICY_01_COLLECTION: Final[DealPolicyVarianceFactorCollectionChecks] = (
    DealPolicyVarianceFactorCollectionChecks(
        guard_pre_counts_positive_integers=(
            lambda _: all(exact_python_int(n) and n >= 1 for n in COUNTS)
        ),
        closed_counts_positive_exact_integers=(
            lambda: all(exact_python_int(n) and n >= 1 for n in COUNTS)
        ),
    )
)


# Typed predicates for check_close: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyCheckClose:
    """Immutable named validators for check close."""

    pre_01: Callable[[float, float, object], bool | str]
    reason: Callable[[float, float, str], bool]


_DEAL_POLICY_06: Final[DealPolicyCheckClose] = DealPolicyCheckClose(
    pre_01=(
        lambda actual, expected, label: finite_real(actual)
        and finite_real(expected)
        and isinstance(label, str)
    ),
    # Keep the mismatch condition independently typed, including the labeled
    # error.
    reason=(
        lambda actual, expected, label: not math.isclose(
            actual, expected, rel_tol=0, abs_tol=1e-09,
        )
    ),
)


# Contract: Before call: (actual is finite and real-valued; and expected is
#   finite and real-valued; and label is an instance of str).
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Permit ValueError only when it is not the case that actual agrees
#   numerically with expected (rel_tol=0, abs_tol=1e-09).
@deal.reason(ValueError, _DEAL_POLICY_06.reason)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: COUNTS[0] equals 1.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_begin_one)
# Contract: Before call: COUNTS[-1] equals 1000.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_end_thousand)
# Contract: Before call: the number of items in COUNTS equals 8.
@deal.pre(_DEAL_POLICY_01.guard_pre_eight_counts)
# Contract: Before call: tuple(sorted(COUNTS)) equals COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_sorted)
# Contract: Before call: the number of items in the set of COUNTS equals the
#   number of items in COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_unique)
# Contract: Before call: for every n in COUNTS, (n has the exact built-in
#   integer type; and n is at least 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_counts_positive_integers)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_unit_interval)
# Contract: Before call: (Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(_DEAL_POLICY_01.guard_pre_quantile_in_domain)
def check_close(actual: float, expected: float, label: str) -> None:
    """Reject any reference number outside the fixed verification tolerance.

    Compare the independently recomputed model result against its
    published reference.
    The labeled exception identifies numerical drift rather than
    silently updating the report.
    """
    if not math.isclose(actual, expected, rel_tol=0, abs_tol=1e-9):
        raise ValueError(f'{label}: got {actual!r}, expected {expected!r}')


# Typed predicates for write_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyWriteCsv:
    """Immutable named validators for write csv."""

    ensure_01: Callable[[list[tuple[str, float, float]], None], bool | str]
    ensure_02: Callable[[list[tuple[str, float, float]], None], bool | str]
    ensure_03: Callable[[list[tuple[str, float, float]], None], bool | str]
    ensure_04: Callable[[list[tuple[str, float, float]], None], bool | str]
    ensure_05: Callable[[list[tuple[str, float, float]], None], bool | str]
    ensure_06: Callable[[list[tuple[str, float, float]], None], bool | str]


_DEAL_POLICY_07: Final[DealPolicyWriteCsv] = DealPolicyWriteCsv(
    ensure_01=(lambda rows, result: CSV_PATH.is_file()),
    ensure_02=(
        lambda rows, result: CSV_PATH.read_text(encoding='utf-8').splitlines()[
            0
        ]
        == ','.join(FIELDS)
    ),
    ensure_03=(
        lambda rows, result: len(
            CSV_PATH.read_text(encoding='utf-8').splitlines(),
        )
        == len(rows) + 1
    ),
    ensure_04=(
        lambda rows, result: [
            line.split(',')[0]
            for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
        ]
        == [name for name, _, _ in rows]
    ),
    ensure_05=(
        lambda rows, result: [
            line.split(',')[1]
            for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
        ]
        == [f'{z:.12f}' for _, z, _ in rows]
    ),
    ensure_06=(
        lambda rows, result: [
            line.split(',')[2]
            for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
        ]
        == [f'{score:.12f}' for _, _, score in rows]
    ),
)


# Contract: Before call: valid_rows accepts the supplied value(s).
@deal.pre(valid_rows)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: read, write.
@deal.has('read', 'write')
# Contract: Permit only these exception types to escape: OSError, csv.Error.
@deal.raises(OSError, csv.Error)
# Contract: Input/output relation: CSV_PATH is an existing file.
@deal.ensure(_DEAL_POLICY_07.ensure_01)
# Preserve the actual on-disk source table: exact column names,
# complete row count, source labels, and the declared twelve-decimal
# formatting of each separately calculated z and IQ-score field.
# Since this is a writer, these properties are checked after I/O.
# Contract: Input/output relation:
#   CSV_PATH.read_text(encoding='utf-8').splitlines()[0] equals
#   ','.join(FIELDS).
@deal.ensure(_DEAL_POLICY_07.ensure_02)
# Contract: Input/output relation: the number of items in
#   CSV_PATH.read_text(encoding='utf-8').splitlines() equals len(rows) + 1.
@deal.ensure(_DEAL_POLICY_07.ensure_03)
# Contract: Input/output relation: [line.split(',')[0] for line in
#   CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]] equals [name for
#   name, _, _ in rows].
@deal.ensure(_DEAL_POLICY_07.ensure_04)
# Contract: Input/output relation: [line.split(',')[1] for line in
#   CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]] equals [f'{z:.12f}'
#   for _, z, _ in rows].
@deal.ensure(_DEAL_POLICY_07.ensure_05)
# Contract: Input/output relation: [line.split(',')[2] for line in
#   CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]] equals
#   [f'{score:.12f}' for _, _, score in rows].
@deal.ensure(_DEAL_POLICY_07.ensure_06)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: FIELDS equals ('tests', 'mean_z', 'mean_score_sd16').
@deal.pre(_DEAL_POLICY_01.guard_pre_fields_exact)
# Contract: Before call: the number of items in FIELDS equals 3.
@deal.pre(_DEAL_POLICY_01.guard_pre_three_fields)
# Contract: Before call: the number of items in the set of FIELDS equals the
#   number of items in FIELDS.
@deal.pre(_DEAL_POLICY_01.guard_pre_fields_unique)
# Contract: Before call: CSV_PATH.suffix equals '.csv'.
@deal.pre(_DEAL_POLICY_01.guard_pre_csv_suffix)
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
def write_csv(rows: list[tuple[str, float, float]]) -> None:
    """Publish validated Hoeflin threshold rows in canonical CSV order.

    Publish the fully validated Hoeflin threshold rows in canonical
    CSV order.

    Create the maintained data directory and emit the exact field names
    expected by the report.
    Keep numeric values machine-readable instead of deriving evidence
    from formatted TeX.
    """
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for n, z, score in rows:
            writer.writerow((n, f'{z:.12f}', f'{score:.12f}'))


# Typed predicates for verify_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyVerifierOutputs:
    """Preserve CSV, report-source, and example verification obligations."""

    csv_ensure: Callable[[list[tuple[str, float, float]], None], bool | str]
    examples_ensure: Callable[[None], bool | str]


_DEAL_POLICY_VERIFIER_OUTPUTS: Final[DealPolicyVerifierOutputs] = (
    DealPolicyVerifierOutputs(
        csv_ensure=lambda rows, result: valid_rows(rows),
        examples_ensure=lambda result: math.isclose(
            Q, 4.753424308822899, rel_tol=0, abs_tol=1e-09,
        ),
    )
)


# Contract: Before call: valid_rows accepts the supplied value(s).
@deal.pre(valid_rows)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: read.
@deal.has('read')
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   csv.Error.
@deal.raises(OSError, ValueError, csv.Error)
# Contract: Input/output relation: rows satisfies the Hoeflin row and score
#   schema.
@deal.ensure(_DEAL_POLICY_VERIFIER_OUTPUTS.csv_ensure)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: COUNTS[0] equals 1.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_begin_one)
# Contract: Before call: COUNTS[-1] equals 1000.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_end_thousand)
# Contract: Before call: the number of items in COUNTS equals 8.
@deal.pre(_DEAL_POLICY_01.guard_pre_eight_counts)
# Contract: Before call: tuple(sorted(COUNTS)) equals COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_sorted)
# Contract: Before call: the number of items in the set of COUNTS equals the
#   number of items in COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_unique)
# Contract: Before call: for every n in COUNTS, (n has the exact built-in
#   integer type; and n is at least 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_counts_positive_integers)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_unit_interval)
# Contract: Before call: (Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(_DEAL_POLICY_01.guard_pre_quantile_in_domain)
def verify_csv(rows: list[tuple[str, float, float]]) -> None:
    """Check that the published Hoeflin CSV reproduces the expected rows.

    Require the canonical header and compare every stored numeric value
    with its calculation.
    Fail on stale or malformed artifacts instead of accepting
    approximate table shape alone.
    """
    with CSV_PATH.open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('CSV headers do not match the documented schema')
        stored = list(reader)
    if len(stored) != len(rows):
        raise ValueError('CSV row count differs from the expected table')
    for record, (n, z, score) in zip(stored, rows, strict=True):
        if record['tests'] != n:
            raise ValueError(f"Unexpected test count: {record['tests']!r}")
        try:
            stored_z = float(record['mean_z'])
            stored_score = float(record['mean_score_sd16'])
        except (TypeError, KeyError) as error:
            raise ValueError(f'CSV n={n}: missing numeric value') from error
        if not finite_real(stored_z) or not finite_real(stored_score):
            raise ValueError(f'CSV n={n}: non-finite numeric value')
        check_close(stored_z, z, f'CSV n={n}, mean z')
        check_close(stored_score, score, f'CSV n={n}, mean SD-16 score')


# Typed predicates for verify_source_values: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.


# Contract: Before call: valid_rows accepts the supplied value(s).
@deal.pre(valid_rows)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: read, stdout.
@deal.has('read', 'stdout')
# Contract: Permit only these exception types to escape: OSError, ValueError.
@deal.raises(OSError, ValueError)
# Contract: Input/output relation: rows satisfies the Hoeflin row and score
#   schema.
@deal.ensure(_DEAL_POLICY_VERIFIER_OUTPUTS.csv_ensure)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(_DEAL_POLICY_01.guard_pre_root_exists)
# Contract: Before call: COUNTS[0] equals 1.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_begin_one)
# Contract: Before call: COUNTS[-1] equals 1000.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_end_thousand)
# Contract: Before call: the number of items in COUNTS equals 8.
@deal.pre(_DEAL_POLICY_01.guard_pre_eight_counts)
# Contract: Before call: tuple(sorted(COUNTS)) equals COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_sorted)
# Contract: Before call: the number of items in the set of COUNTS equals the
#   number of items in COUNTS.
@deal.pre(_DEAL_POLICY_01.guard_pre_counts_unique)
# Contract: Before call: for every n in COUNTS, (n has the exact built-in
#   integer type; and n is at least 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.guard_pre_counts_positive_integers)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]).
@deal.pre(_DEAL_POLICY_01.guard_pre_rho_in_unit_interval)
# Contract: Before call: (Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(_DEAL_POLICY_01.guard_pre_quantile_in_domain)
def verify_source_values(rows: list[tuple[str, float, float]]) -> None:
    """Cross-check displayed XeLaTeX constants with computed results.

    Cross-check the XeLaTeX report's displayed constants against
    computed results.

    When the optional source exists, inspect its maintained values
    without rewriting prose.
    Avoid claiming source verification when the TeX input is absent from
    a workspace.
    """
    if not TEX_PATH.exists():
        print('XeLaTeX source not present; source-value check skipped.')
        return
    source = TEX_PATH.read_text(encoding='utf-8')
    table_rows = [
        (match[1], match[2], match[3])
        for match in re.finditer(
            r'(?m)^\s*(.*?)\s*&\s*(\d+\.\d+)\s*&\s*(\d+\.\d+)\s*\\\\\s*$',
            source,
        )
    ]
    if len(table_rows) != len(rows):
        raise ValueError(
            'XeLaTeX table row count differs from the expected table',
        )
    for (label, displayed_z, displayed_score), (n, z, score) in zip(
        table_rows, rows, strict=True,
    ):
        expected_label = (
            r'Limit as \(n\) increases' if n == 'infinity' else f'{int(n):,}'
        )
        if (
            label != expected_label
            or displayed_z != f'{z:.4f}'
            or displayed_score != f'{score:.2f}'
        ):
            raise ValueError(
                f'XeLaTeX table row for n={n} does not match the calculation',
            )


# Typed predicates for verify_examples: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.


# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Input/output relation: Q agrees numerically with 4.753424308822899
#   (rel_tol=0, abs_tol=1e-09).
@deal.ensure(_DEAL_POLICY_VERIFIER_OUTPUTS.examples_ensure)
# Contract: Before call: (Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(_DEAL_POLICY_01.closed_finite_q_domain)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in (0,
#   1)).
@deal.pre(lambda: finite_real(RHO) and 0 < RHO < 1)
# Independent domain, reference-model and data-integrity obligations.
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: COUNTS[0] equals 1.
@deal.pre(_DEAL_POLICY_01.closed_first_count)
# Contract: Before call: COUNTS[-1] equals 1000.
@deal.pre(_DEAL_POLICY_01.closed_last_count)
# Contract: Before call: the number of items in COUNTS equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_counts)
# Contract: Before call: tuple(sorted(COUNTS)) equals COUNTS.
@deal.pre(_DEAL_POLICY_01.closed_counts_ordered)
# Contract: Before call: the number of items in the set of COUNTS equals the
#   number of items in COUNTS.
@deal.pre(_DEAL_POLICY_01.closed_counts_distinct)
# Contract: Before call: for every n in COUNTS, (n has the exact built-in
#   integer type; and n is at least 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.closed_counts_positive_exact_integers)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]).
@deal.pre(_DEAL_POLICY_01.closed_rho_unit_domain)
# Contract: Before call: (the number of items in FIELDS equals 3; and the
#   number of items in the set of FIELDS equals 3).
@deal.pre(lambda: len(FIELDS) == 3 and len(set(FIELDS)) == 3)
def verify_examples() -> None:
    """Verify Gaussian quantile and finite-composite regression examples.

    Verify independent Gaussian quantile and finite-composite
    regression examples.

    Check the extreme-tail normalization and representative
    intertest-correlation cases.
    These regression anchors detect sign, variance-factor, and IQ-scale
    mistakes.
    """
    check_close(Q, 4.753424308822899, 'upper-tail normal quantile')
    check_close(float(norm.sf(Q)), 1e-6, "quantile's upper-tail probability")

    n = 3
    mean_z = (160 - 100) * 0.0625
    composite_z = _positive_ratio(mean_z, math.sqrt(variance_factor(n, RHO)))
    check_close(
        100 + 16 * composite_z,
        170.06490497453706,
        'three-test worked composite',
    )

    # This factor-model illustration assumes independent Gaussian residuals.
    reliability = _positive_ratio(n * RHO, 1 + (n - 1) * RHO)
    latent_mean = math.sqrt(reliability) * Q
    latent_sd = math.sqrt(_positive_ratio(1 - RHO, 1 + (n - 1) * RHO))
    check_close(
        100 + 16 * latent_mean,
        168.7941450256873,
        'latent-factor conditional mean on the SD-16 scale',
    )
    check_close(
        16 * latent_sd,
        6.822422923379534,
        'latent-factor conditional standard deviation',
    )

    higher_rho_z = mean_threshold(n, 0.90, Q)
    check_close(
        100 + 16 * higher_rho_z,
        173.47590665989093,
        'three-test correlation sensitivity example',
    )


# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_01.guard_post_returns_none)
# Contract: Allow only these declared Deal effects: read, write, stdout,
#   stderr, syscall.
@deal.has('read', 'write', 'stdout', 'stderr', 'syscall')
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
# Contract: Before call: COUNTS[0] equals 1.
@deal.pre(_DEAL_POLICY_01.closed_first_count)
# Contract: Before call: COUNTS[-1] equals 1000.
@deal.pre(_DEAL_POLICY_01.closed_last_count)
# Contract: Before call: the number of items in COUNTS equals 8.
@deal.pre(_DEAL_POLICY_01.closed_eight_counts)
# Contract: Before call: tuple(sorted(COUNTS)) equals COUNTS.
@deal.pre(_DEAL_POLICY_01.closed_counts_ordered)
# Contract: Before call: the number of items in the set of COUNTS equals the
#   number of items in COUNTS.
@deal.pre(_DEAL_POLICY_01.closed_counts_distinct)
# Contract: Before call: for every n in COUNTS, (n has the exact built-in
#   integer type; and n is at least 1).
@deal.pre(_DEAL_POLICY_01_COLLECTION.closed_counts_positive_exact_integers)
# Contract: Before call: (RHO is finite and real-valued; and RHO lies in [0,
#   1]).
@deal.pre(_DEAL_POLICY_01.closed_rho_unit_domain)
# Contract: Before call: (Q is finite and real-valued; and Q lies in (0, 10]).
@deal.pre(_DEAL_POLICY_01.closed_finite_q_domain)
def main() -> None:
    """Run the reference verifier and optional deterministic CSV updates.

    Run the Hoeflin reference verifier and optional deterministic CSV
    regeneration.

    Parse the explicit write flag and recompute the reference table
    before comparing artifacts.
    Preserve a failing exit on invalid model constants or mismatched
    published data.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--write',
        action='store_true',
        help='regenerate data/thresholds.csv before checking',
    )
    args = _VerifierArguments()
    parser.parse_args(namespace=args)
    rows = thresholds()
    if args.write:
        write_csv(rows)
        print(f'Wrote {CSV_PATH.relative_to(ROOT)}')
    verify_csv(rows)
    verify_examples()
    verify_source_values(rows)
    print(f'Verified {len(rows)} table rows and the worked examples.')
    print(f'One-in-a-million upper-tail normal quantile: {Q:.12f}')


# Compatibility aliases for earlier external callers of the now-public guards.
_finite = finite_real
_valid_rows = valid_rows


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

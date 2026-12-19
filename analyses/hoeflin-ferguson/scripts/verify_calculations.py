#!/usr/bin/env python3
"""Recompute the report's conditional normal-model results and verify
its data.
"""

import argparse
import csv
import math
from pathlib import Path
import re

import sys

from collections.abc import Callable, Sequence
from typing import Final, cast
import deal

from scipy.stats import norm


# Resolve the shared library for direct script execution as well as imports.
# Perform only the conditional import bootstrap before the local imports;
# initialize the report's data paths after the complete import section.
if (
    _repository_path := str(Path(__file__).resolve().parents[3])
) not in sys.path:
    sys.path.insert(0, _repository_path)

from library.python.numeric import finite_real as finite_real

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = ROOT.parents[1]
CSV_PATH = ROOT / 'data' / 'thresholds.csv'
TEX_PATH = ROOT / 'composite_iq_analysis.tex'
RHO = 0.60
Q = float(norm.isf(1e-6))
COUNTS = (1, 2, 3, 4, 5, 10, 100, 1000)
FIELDS = ('tests', 'mean_z', 'mean_score_sd16')


class _VerifierArguments(argparse.Namespace):
    """Keep the parsed optional CSV-regeneration flag explicitly Boolean."""

    write: bool


# Reusable, explicitly typed value predicates. The short precondition
# parameter receives Deal's bound-argument mapping, but no field is used;
# object is therefore the precise accepted supertype. The postconditions
# also accept any result and check the original frame or None invariant.
# Keep the original lambda bodies and evaluate them at each contract call,
# not at import time. Final prevents accidental reassignment.
_GUARD_POST_RETURNS_NONE: Final[Callable[[object], bool]] = (
    lambda result: result is None
)
_GUARD_PRE_ROOT_ABSOLUTE: Final[Callable[[object], bool]] = (
    lambda _: ROOT.is_absolute()
)
_GUARD_PRE_ROOT_EXISTS: Final[Callable[[object], bool]] = (
    lambda _: ROOT.is_dir()
)
_GUARD_PRE_COUNTS_BEGIN_ONE: Final[Callable[[object], bool]] = (
    lambda _: COUNTS[0] == 1
)
_GUARD_PRE_COUNTS_END_THOUSAND: Final[Callable[[object], bool]] = (
    lambda _: COUNTS[-1] == 1000
)
_GUARD_PRE_EIGHT_COUNTS: Final[Callable[[object], bool]] = (
    lambda _: len(COUNTS) == 8
)
_GUARD_PRE_COUNTS_SORTED: Final[Callable[[object], bool]] = (
    lambda _: tuple(sorted(COUNTS)) == COUNTS
)
_GUARD_PRE_COUNTS_UNIQUE: Final[Callable[[object], bool]] = lambda _: len(
    set(COUNTS),
) == len(COUNTS)
_GUARD_PRE_COUNTS_POSITIVE_INTEGERS: Final[Callable[[object], bool]] = (
    lambda _: all(type(n) is int and n >= 1 for n in COUNTS)
)
_GUARD_PRE_RHO_IN_UNIT_INTERVAL: Final[Callable[[object], bool]] = (
    lambda _: finite_real(RHO) and 0 <= RHO <= 1
)
_GUARD_PRE_QUANTILE_IN_DOMAIN: Final[Callable[[object], bool]] = (
    lambda _: finite_real(Q) and 0 < Q <= 10
)
_GUARD_PRE_FIELDS_EXACT: Final[Callable[[object], bool]] = (
    lambda _: FIELDS == ('tests', 'mean_z', 'mean_score_sd16')
)
_GUARD_PRE_THREE_FIELDS: Final[Callable[[object], bool]] = (
    lambda _: len(FIELDS) == 3
)
_GUARD_PRE_FIELDS_UNIQUE: Final[Callable[[object], bool]] = lambda _: len(
    set(FIELDS),
) == len(FIELDS)
_GUARD_PRE_CSV_SUFFIX: Final[Callable[[object], bool]] = (
    lambda _: CSV_PATH.suffix == '.csv'
)


# Typed predicates for variance_factor: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_VARIANCE_FACTOR_PRE_01: Final[Callable[[object, float], bool | str]] = (
    lambda n, rho: isinstance(n, int)
    and not isinstance(n, bool)
    and 1 <= n <= 1_000_000
    and finite_real(rho)
    and 0 <= rho <= 1
)

_CHECK_VARIANCE_FACTOR_POST_01: Final[Callable[[float], bool | str]] = (
    lambda result: finite_real(result) and 0 < result <= 1
)

_CHECK_VARIANCE_FACTOR_ENSURE_01: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: math.isclose(
    n * result, 1 + (n - 1) * rho, rel_tol=8e-15, abs_tol=1e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_02: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: rho != 0 or math.isclose(
    result, 1 / n, rel_tol=0, abs_tol=2e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_03: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: rho != 1 or math.isclose(
    result, 1, rel_tol=0, abs_tol=2e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_04: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: n != 1 or math.isclose(
    result, 1, rel_tol=0, abs_tol=2e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_05: Final[
    Callable[[int, float, float], bool | str]
] = (lambda n, rho, result: result + 2e-15 >= rho)

_CHECK_VARIANCE_FACTOR_ENSURE_06: Final[
    Callable[[int, float, float], bool | str]
] = (lambda n, rho, result: result + 2e-15 >= 1 / n)

_CHECK_VARIANCE_FACTOR_ENSURE_07: Final[
    Callable[[int, float, float], bool | str]
] = (lambda n, rho, result: result >= (1 - rho) / n)

_CHECK_VARIANCE_FACTOR_ENSURE_08: Final[
    Callable[[int, float, float], bool | str]
] = (lambda n, rho, result: result <= rho + 1 / n)

_CHECK_VARIANCE_FACTOR_ENSURE_09: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: math.isclose(
    result, (rho * (n - 1) + 1) / n, rel_tol=2e-14, abs_tol=2e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_10: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: math.isclose(
    result, (1 - rho) / n + rho, rel_tol=0, abs_tol=2e-15,
)

_CHECK_VARIANCE_FACTOR_ENSURE_11: Final[
    Callable[[int, float, float], bool | str]
] = lambda n, rho, result: math.isclose(
    result - rho, (1 - rho) / n, rel_tol=2e-12, abs_tol=2e-15,
)


@deal.pre(_CHECK_VARIANCE_FACTOR_PRE_01)
@deal.post(_CHECK_VARIANCE_FACTOR_POST_01)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_01)
@deal.has()
@deal.raises()
# Independently specify no correlation, perfect correlation, singleton basis,
# and the two lower variance bounds implied by the equicorrelation model.
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_02)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_03)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_04)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_05)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_06)
# Independent algebraic, extremal-domain and table-integrity laws.
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_07)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_08)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_09)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_10)
@deal.ensure(_CHECK_VARIANCE_FACTOR_ENSURE_11)
def variance_factor(n: int, rho: float) -> float:
    """Variance of an equally weighted mean for the
    nonnegative-correlation model.
    """
    return rho + (1 - rho) / n


# Typed predicates for mean_threshold: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_MEAN_THRESHOLD_PRE_01: Final[
    Callable[[object, float, float], bool | str]
] = (
    lambda n, rho, quantile: isinstance(n, int)
    and not isinstance(n, bool)
    and 1 <= n <= 1_000_000
    and finite_real(rho)
    and 0 <= rho <= 1
    and finite_real(quantile)
    and 0 <= quantile <= 10
)

_CHECK_MEAN_THRESHOLD_POST_01: Final[Callable[[float], bool | str]] = (
    lambda result: finite_real(result) and result >= 0
)

_CHECK_MEAN_THRESHOLD_ENSURE_01: Final[
    Callable[[int, float, float, float], bool | str]
] = (lambda n, rho, quantile, result: result <= quantile)

_CHECK_MEAN_THRESHOLD_ENSURE_02: Final[
    Callable[[int, float, float, float], bool | str]
] = (lambda n, rho, quantile, result: quantile != 0 or result == 0)

_CHECK_MEAN_THRESHOLD_ENSURE_03: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: n != 1 or math.isclose(
    result, quantile, rel_tol=0, abs_tol=2e-14,
)

_CHECK_MEAN_THRESHOLD_ENSURE_04: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: rho != 1 or math.isclose(
    result, quantile, rel_tol=0, abs_tol=2e-14,
)

_CHECK_MEAN_THRESHOLD_ENSURE_05: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: rho != 0 or math.isclose(
    result, quantile / math.sqrt(n), rel_tol=5e-15, abs_tol=2e-14,
)

_CHECK_MEAN_THRESHOLD_ENSURE_06: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: result + 2e-14 >= quantile / math.sqrt(n)

_CHECK_MEAN_THRESHOLD_ENSURE_07: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: result + 2e-14 >= quantile * math.sqrt(
    rho,
)

_CHECK_MEAN_THRESHOLD_ENSURE_08: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: math.isclose(
    result**2,
    quantile**2 * variance_factor(n, rho),
    rel_tol=2e-13,
    abs_tol=1e-12,
)

_CHECK_MEAN_THRESHOLD_ENSURE_09: Final[
    Callable[[int, float, float, float], bool | str]
] = (lambda n, rho, quantile, result: result <= quantile + 2e-14)

_CHECK_MEAN_THRESHOLD_ENSURE_10: Final[
    Callable[[int, float, float, float], bool | str]
] = (
    lambda n, rho, quantile, result: quantile == 0
    or 0 <= result / quantile <= 1 + 1e-13
)

_CHECK_MEAN_THRESHOLD_ENSURE_11: Final[
    Callable[[int, float, float, float], bool | str]
] = lambda n, rho, quantile, result: math.isclose(
    result,
    quantile * math.sqrt((1 + (n - 1) * rho) / n),
    rel_tol=2e-13,
    abs_tol=2e-13,
)


@deal.pre(_CHECK_MEAN_THRESHOLD_PRE_01)
@deal.post(_CHECK_MEAN_THRESHOLD_POST_01)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_01)
@deal.has()
@deal.raises()
# The component threshold must reduce correctly at zero, singleton, perfect
# and zero correlation, and never undershoot the independent-score bound.
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_02)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_03)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_04)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_05)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_06)
# Independent algebraic, extremal-domain and table-integrity laws.
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_07)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_08)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_09)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_10)
@deal.ensure(_CHECK_MEAN_THRESHOLD_ENSURE_11)
def mean_threshold(n: int, rho: float, quantile: float) -> float:
    """Convert a positive composite quantile to a required component mean."""
    return quantile * math.sqrt(variance_factor(n, rho))


# Typed predicates for _positive_ratio: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_POSITIVE_RATIO_PRE_01: Final[Callable[[float, float], bool | str]] = (
    lambda numerator, denominator: finite_real(numerator)
)

_CHECK_POSITIVE_RATIO_PRE_02: Final[Callable[[float, float], bool | str]] = (
    lambda numerator, denominator: abs(numerator) <= 1e100
    and finite_real(denominator)
    and (1e-100 <= denominator <= 1e100)
)

_CHECK_POSITIVE_RATIO_POST_01: Final[Callable[[float], bool | str]] = (
    lambda result: finite_real(result)
)

_CHECK_POSITIVE_RATIO_ENSURE_01: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator != 0 or result == 0)

_CHECK_POSITIVE_RATIO_ENSURE_02: Final[
    Callable[[float, float, float], bool | str]
] = (
    lambda numerator, denominator, result: denominator != 1
    or result == numerator
)

_CHECK_POSITIVE_RATIO_ENSURE_03: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator <= 0 or result >= 0)

_CHECK_POSITIVE_RATIO_ENSURE_04: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: numerator >= 0 or result <= 0)

_CHECK_POSITIVE_RATIO_ENSURE_05: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: math.isclose(
    result * denominator, numerator, rel_tol=8e-15, abs_tol=1e-15,
)

_CHECK_POSITIVE_RATIO_ENSURE_06: Final[
    Callable[[float, float, float], bool | str]
] = (lambda numerator, denominator, result: -1e201 <= result <= 1e201)

_CHECK_POSITIVE_RATIO_ENSURE_07: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: math.isclose(
    abs(result) * denominator, abs(numerator), rel_tol=1e-12, abs_tol=1e-15,
)

_CHECK_POSITIVE_RATIO_ENSURE_08: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: result == 0 or math.copysign(
    1, result,
) == math.copysign(
    1, numerator,
)

_CHECK_POSITIVE_RATIO_ENSURE_09: Final[
    Callable[[float, float, float], bool | str]
] = lambda numerator, denominator, result: math.isclose(
    result, numerator / denominator, rel_tol=0, abs_tol=0,
)

_CHECK_POSITIVE_RATIO_ENSURE_10: Final[
    Callable[[float, float, float], bool | str]
] = (
    lambda numerator, denominator, result: denominator <= 1
    or abs(result) <= abs(numerator) + 1e-12
)


@deal.pre(_CHECK_POSITIVE_RATIO_PRE_01)
@deal.pre(_CHECK_POSITIVE_RATIO_PRE_02)
@deal.post(_CHECK_POSITIVE_RATIO_POST_01)
@deal.has()
@deal.raises()
# Check exact zero and unit denominators, quotient sign preservation
# and numerical recovery of the numerator on the declared finite domain.
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_01)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_02)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_03)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_04)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_05)
# Independent algebraic, extremal-domain and table-integrity laws.
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_06)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_07)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_08)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_09)
@deal.ensure(_CHECK_POSITIVE_RATIO_ENSURE_10)
def _positive_ratio(numerator: float, denominator: float) -> float:
    """A finite scalar quotient on the documented numerical working range."""
    return numerator / denominator


# Typed predicates for valid_rows: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_VALID_ROWS_POST_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, bool)
)

# After a concrete list/tuple guard, the read-only sequence contains
# arbitrary objects. Shape, label and finite-real obligations are unchanged.
_CHECK_VALID_ROWS_ENSURE_01: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and len(cast(Sequence[object], rows)) == len(COUNTS) + 1
    )
)

_CHECK_VALID_ROWS_ENSURE_02: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (list, tuple))
            and len(cast(Sequence[object], row)) == 3
            for row in cast(Sequence[object], rows)
        )
        and [
            cast(Sequence[object], row)[0]
            for row in cast(Sequence[object], rows)
        ]
        == [str(n) for n in COUNTS] + ['infinity']
    )
)

_CHECK_VALID_ROWS_ENSURE_03: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result or isinstance(rows, (list, tuple))
)

_CHECK_VALID_ROWS_ENSURE_04: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            for row in cast(Sequence[object], rows)
        )
    )
)

_CHECK_VALID_ROWS_ENSURE_05: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and finite_real(cast(Sequence[object], row)[1])
            and finite_real(cast(Sequence[object], row)[2])
            for row in cast(Sequence[object], rows)
        )
    )
)

_CHECK_VALID_ROWS_ENSURE_06: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and finite_real(z := cast(Sequence[object], row)[1])
            and z >= 0
            for row in cast(Sequence[object], rows)
        )
    )
)

_CHECK_VALID_ROWS_ENSURE_07: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and finite_real(z := cast(Sequence[object], row)[1])
            and finite_real(score := cast(Sequence[object], row)[2])
            and math.isclose(score, 100 + 16 * z, rel_tol=0, abs_tol=1e-12)
            for row in cast(Sequence[object], rows)
        )
    )
)

_CHECK_VALID_ROWS_ENSURE_08: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and bool(cast(Sequence[object], rows))
        and isinstance(row := cast(Sequence[object], rows)[0], (tuple, list))
        and len(cast(Sequence[object], row)) == 3
        and cast(Sequence[object], row)[0] == str(COUNTS[0])
    )
)

_CHECK_VALID_ROWS_ENSURE_09: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and bool(cast(Sequence[object], rows))
        and isinstance(row := cast(Sequence[object], rows)[-1], (tuple, list))
        and len(cast(Sequence[object], row)) == 3
        and cast(Sequence[object], row)[0] == 'infinity'
    )
)

_CHECK_VALID_ROWS_ENSURE_10: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and isinstance(cast(Sequence[object], row)[0], str)
            for row in cast(Sequence[object], rows)
        )
        and len(
            {
                cast(Sequence[object], row)[0]
                for row in cast(Sequence[object], rows)
            },
        )
        == len(cast(Sequence[object], rows))
    )
)

_CHECK_VALID_ROWS_ENSURE_11: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and finite_real(score := cast(Sequence[object], row)[2])
            and score >= 100
            for row in cast(Sequence[object], rows)
        )
    )
)

_CHECK_VALID_ROWS_ENSURE_12: Final[Callable[[object, bool], bool | str]] = (
    lambda rows, result: not result
    or (
        isinstance(rows, (list, tuple))
        and all(
            isinstance(row, (tuple, list))
            and len(cast(Sequence[object], row)) == 3
            and finite_real(z := cast(Sequence[object], row)[1])
            and finite_real(score := cast(Sequence[object], row)[2])
            and score >= 16 * z
            for row in cast(Sequence[object], rows)
        )
    )
)


@deal.post(_CHECK_VALID_ROWS_POST_01)
@deal.has()
@deal.raises()
# Every implication narrows its own arbitrary object before inspecting it.
# A false result still accepts malformed inputs; a true result must satisfy
# the same individual schema and arithmetic obligations as before.
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_01)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_02)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_03)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_04)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_05)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_06)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_07)
# Retain independent endpoint, uniqueness, and affine-scale assertions.
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_08)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_09)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_10)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_11)
@deal.ensure(_CHECK_VALID_ROWS_ENSURE_12)
def valid_rows(rows: object) -> bool:
    """Validate the complete Hoeflin reference-table schema and
    numerical domain.

    Require exactly the maintained composite-size rows plus the limiting case.
    Reject malformed columns, nonfinite values, and inconsistent model
    labels before publication.
    """
    if not isinstance(rows, (list, tuple)):
        return False
    # A checked list/tuple is a read-only sequence of arbitrary objects.
    # Its elements still need independent row and numerical validation.
    values = cast(Sequence[object], rows)
    if len(values) != len(COUNTS) + 1:
        return False
    for row, label in zip(
        values, [str(n) for n in COUNTS] + ['infinity'], strict=True,
    ):
        if not isinstance(row, (list, tuple)):
            return False
        cells = cast(Sequence[object], row)
        if len(cells) != 3 or cells[0] != label:
            return False
        z, score = cells[1], cells[2]
        if not finite_real(z) or not finite_real(score) or z < 0:
            return False
        if not math.isclose(score, 100 + 16 * z, rel_tol=0, abs_tol=1e-12):
            return False
    return True


# Typed predicates for thresholds: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_THRESHOLDS_POST_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, list)
)

_CHECK_THRESHOLDS_POST_02: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = (lambda result: not result or len(result) == len(COUNTS) + 1)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_CHECK_THRESHOLDS_POST_03: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: all(
    isinstance(cast(object, row), tuple) and len(row) == 3 for row in result
)

_CHECK_THRESHOLDS_POST_04: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: all(0 <= row[1] <= Q + 2e-14 for row in result)

_CHECK_THRESHOLDS_POST_05: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: all(
    abs(row[2] - (100 + 16 * row[1])) <= 1e-12 for row in result
)

_CHECK_THRESHOLDS_POST_06: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: not result or abs(
    result[-1][1] - Q * math.sqrt(RHO),
) <= max(
    1e-14, 2e-14 * max(abs(result[-1][1]), abs(Q * math.sqrt(RHO))),
)

_CHECK_THRESHOLDS_POST_07: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: not result or [row[0] for row in result] == [
    str(n) for n in COUNTS
] + [
    'infinity',
]

_CHECK_THRESHOLDS_POST_08: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: all(
    result[i][1] + 1e-14 >= result[i + 1][1] for i in range(len(result) - 1)
)

_CHECK_THRESHOLDS_POST_09: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: all(
    result[i][2] + 1e-12 >= result[i + 1][2] for i in range(len(result) - 1)
)

_CHECK_THRESHOLDS_POST_10: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = lambda result: not result or abs(result[0][1] - Q) <= max(
    1e-12, 1e-12 * max(abs(result[0][1]), abs(Q)),
)

_CHECK_THRESHOLDS_POST_11: Final[
    Callable[[list[tuple[str, float, float]]], bool | str]
] = (lambda result: not result or result[-1][2] == 100 + 16 * result[-1][1])


@deal.post(_CHECK_THRESHOLDS_POST_01)
@deal.has()
@deal.raises(ValueError)
@deal.pre(
    lambda: bool(COUNTS)
    and len(COUNTS) == len(set(COUNTS))
    and all(type(n) is int and 1 <= n <= 1_000_000 for n in COUNTS),
)
@deal.pre(
    lambda: finite_real(RHO)
    and 0 <= RHO <= 1
    and finite_real(Q)
    and 0 < Q <= 10,
)
# Every threshold-table entry preserves the expected label, independent
# positive-scale bounds and exact IQ = 100 + 16 z conversion.
@deal.post(_CHECK_THRESHOLDS_POST_02)
@deal.post(_CHECK_THRESHOLDS_POST_03)
@deal.post(_CHECK_THRESHOLDS_POST_04)
@deal.post(_CHECK_THRESHOLDS_POST_05)
# The nonnegative power is equivalent to sqrt(RHO) at the guarded
# covariance-domain boundary; it avoids a Deal 4.24.6 AST compiler bug.
@deal.post(_CHECK_THRESHOLDS_POST_06)
# Independent algebraic, extremal-domain and table-integrity laws.
@deal.post(_CHECK_THRESHOLDS_POST_07)
@deal.post(_CHECK_THRESHOLDS_POST_08)
@deal.post(_CHECK_THRESHOLDS_POST_09)
@deal.post(_CHECK_THRESHOLDS_POST_10)
@deal.post(_CHECK_THRESHOLDS_POST_11)
def thresholds() -> list[tuple[str, float, float]]:
    """Calculate each finite-composite threshold and the infinite-size limit.

    Reuse the shared Gaussian variance factor for the chosen correlation
    and tail quantile.
    Return labeled standardized and IQ-scale cutoffs without Monte Carlo
    approximation.
    """
    rows: list[tuple[str, float, float]] = []
    for n in COUNTS:
        z = mean_threshold(n, RHO, Q)
        rows.append((str(n), z, 100 + 16 * z))
    z_limit = Q * math.sqrt(RHO)
    rows.append(('infinity', z_limit, 100 + 16 * z_limit))
    # Reuse the writer's contracted predicate at the computation boundary
    # as well, including when runtime Deal checking is disabled.
    if not valid_rows(rows):
        raise ValueError(
            'Computed threshold table violates its expected schema',
        )
    return rows


# Typed predicates for check_close: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_CHECK_CLOSE_PRE_01: Final[
    Callable[[float, float, object], bool | str]
] = (
    lambda actual, expected, label: finite_real(actual)
    and finite_real(expected)
    and isinstance(label, str)
)

# Keep the mismatch condition independently typed, including the labeled error.
_CHECK_CHECK_CLOSE_REASON: Final[Callable[[float, float, str], bool]] = (
    lambda actual, expected, label: not math.isclose(
        actual, expected, rel_tol=0, abs_tol=1e-9,
    )
)


@deal.pre(_CHECK_CHECK_CLOSE_PRE_01)
@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.raises(ValueError)
@deal.reason(ValueError, _CHECK_CHECK_CLOSE_REASON)
@deal.has()
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(_GUARD_PRE_ROOT_ABSOLUTE)
@deal.pre(_GUARD_PRE_ROOT_EXISTS)
@deal.pre(_GUARD_PRE_COUNTS_BEGIN_ONE)
@deal.pre(_GUARD_PRE_COUNTS_END_THOUSAND)
@deal.pre(_GUARD_PRE_EIGHT_COUNTS)
@deal.pre(_GUARD_PRE_COUNTS_SORTED)
@deal.pre(_GUARD_PRE_COUNTS_UNIQUE)
@deal.pre(_GUARD_PRE_COUNTS_POSITIVE_INTEGERS)
@deal.pre(_GUARD_PRE_RHO_IN_UNIT_INTERVAL)
@deal.pre(_GUARD_PRE_QUANTILE_IN_DOMAIN)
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
_CHECK_WRITE_CSV_ENSURE_01: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: CSV_PATH.is_file()

_CHECK_WRITE_CSV_ENSURE_02: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: CSV_PATH.read_text(encoding='utf-8').splitlines()[
    0
] == ','.join(
    FIELDS,
)

_CHECK_WRITE_CSV_ENSURE_03: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = (
    lambda rows, result: len(CSV_PATH.read_text(encoding='utf-8').splitlines())
    == len(rows) + 1
)

_CHECK_WRITE_CSV_ENSURE_04: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: [
    line.split(',')[0]
    for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
] == [
    name for name, _, _ in rows
]

_CHECK_WRITE_CSV_ENSURE_05: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: [
    line.split(',')[1]
    for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
] == [
    f'{z:.12f}' for _, z, _ in rows
]

_CHECK_WRITE_CSV_ENSURE_06: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: [
    line.split(',')[2]
    for line in CSV_PATH.read_text(encoding='utf-8').splitlines()[1:]
] == [
    f'{score:.12f}' for _, _, score in rows
]


@deal.pre(valid_rows)
@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.has('read', 'write')
@deal.raises(OSError, csv.Error)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_01)
# Preserve the actual on-disk source table: exact column names,
# complete row count, source labels, and the declared twelve-decimal
# formatting of each separately calculated z and IQ-score field.
# Since this is a writer, these properties are checked after I/O.
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_02)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_03)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_04)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_05)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_06)
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(_GUARD_PRE_FIELDS_EXACT)
@deal.pre(_GUARD_PRE_THREE_FIELDS)
@deal.pre(_GUARD_PRE_FIELDS_UNIQUE)
@deal.pre(_GUARD_PRE_CSV_SUFFIX)
@deal.pre(_GUARD_PRE_ROOT_ABSOLUTE)
def write_csv(rows: list[tuple[str, float, float]]) -> None:
    """Publish the fully validated Hoeflin threshold rows in canonical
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
_CHECK_VERIFY_CSV_ENSURE_01: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: valid_rows(rows)


@deal.pre(valid_rows)
@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.has('read')
@deal.raises(OSError, ValueError, csv.Error)
@deal.ensure(_CHECK_VERIFY_CSV_ENSURE_01)
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(_GUARD_PRE_ROOT_ABSOLUTE)
@deal.pre(_GUARD_PRE_ROOT_EXISTS)
@deal.pre(_GUARD_PRE_COUNTS_BEGIN_ONE)
@deal.pre(_GUARD_PRE_COUNTS_END_THOUSAND)
@deal.pre(_GUARD_PRE_EIGHT_COUNTS)
@deal.pre(_GUARD_PRE_COUNTS_SORTED)
@deal.pre(_GUARD_PRE_COUNTS_UNIQUE)
@deal.pre(_GUARD_PRE_COUNTS_POSITIVE_INTEGERS)
@deal.pre(_GUARD_PRE_RHO_IN_UNIT_INTERVAL)
@deal.pre(_GUARD_PRE_QUANTILE_IN_DOMAIN)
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
_CHECK_VERIFY_SOURCE_VALUES_ENSURE_01: Final[
    Callable[[list[tuple[str, float, float]], None], bool | str]
] = lambda rows, result: valid_rows(rows)


@deal.pre(valid_rows)
@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.has('read', 'stdout')
@deal.raises(OSError, ValueError)
@deal.ensure(_CHECK_VERIFY_SOURCE_VALUES_ENSURE_01)
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(_GUARD_PRE_ROOT_ABSOLUTE)
@deal.pre(_GUARD_PRE_ROOT_EXISTS)
@deal.pre(_GUARD_PRE_COUNTS_BEGIN_ONE)
@deal.pre(_GUARD_PRE_COUNTS_END_THOUSAND)
@deal.pre(_GUARD_PRE_EIGHT_COUNTS)
@deal.pre(_GUARD_PRE_COUNTS_SORTED)
@deal.pre(_GUARD_PRE_COUNTS_UNIQUE)
@deal.pre(_GUARD_PRE_COUNTS_POSITIVE_INTEGERS)
@deal.pre(_GUARD_PRE_RHO_IN_UNIT_INTERVAL)
@deal.pre(_GUARD_PRE_QUANTILE_IN_DOMAIN)
def verify_source_values(rows: list[tuple[str, float, float]]) -> None:
    """Cross-check the XeLaTeX report's displayed constants against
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
_CHECK_VERIFY_EXAMPLES_ENSURE_01: Final[Callable[[None], bool | str]] = (
    lambda result: math.isclose(Q, 4.753424308822899, rel_tol=0, abs_tol=1e-9)
)


@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.raises(ValueError)
@deal.ensure(_CHECK_VERIFY_EXAMPLES_ENSURE_01)
@deal.pre(lambda: finite_real(Q) and 0 < Q <= 10)
@deal.pre(lambda: finite_real(RHO) and 0 < RHO < 1)
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(lambda: ROOT.is_absolute())
@deal.pre(lambda: ROOT.is_dir())
@deal.pre(lambda: COUNTS[0] == 1)
@deal.pre(lambda: COUNTS[-1] == 1000)
@deal.pre(lambda: len(COUNTS) == 8)
@deal.pre(lambda: tuple(sorted(COUNTS)) == COUNTS)
@deal.pre(lambda: len(set(COUNTS)) == len(COUNTS))
@deal.pre(lambda: all(type(n) is int and n >= 1 for n in COUNTS))
@deal.pre(lambda: finite_real(RHO) and 0 <= RHO <= 1)
@deal.pre(lambda: len(FIELDS) == 3 and len(set(FIELDS)) == 3)
def verify_examples() -> None:
    """Verify independent Gaussian quantile and finite-composite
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


@deal.post(_GUARD_POST_RETURNS_NONE)
@deal.has('read', 'write', 'stdout', 'stderr', 'syscall')
@deal.raises(OSError, ValueError, csv.Error, SystemExit)
@deal.pre(lambda: isinstance(cast(object, sys.argv), list))
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) for argument in sys.argv
    ),
)
# Independent domain, reference-model and data-integrity obligations.
@deal.pre(lambda: ROOT.is_absolute())
@deal.pre(lambda: ROOT.is_dir())
@deal.pre(lambda: COUNTS[0] == 1)
@deal.pre(lambda: COUNTS[-1] == 1000)
@deal.pre(lambda: len(COUNTS) == 8)
@deal.pre(lambda: tuple(sorted(COUNTS)) == COUNTS)
@deal.pre(lambda: len(set(COUNTS)) == len(COUNTS))
@deal.pre(lambda: all(type(n) is int and n >= 1 for n in COUNTS))
@deal.pre(lambda: finite_real(RHO) and 0 <= RHO <= 1)
@deal.pre(lambda: finite_real(Q) and 0 < Q <= 10)
def main() -> None:
    """Run the Hoeflin reference verifier and optional deterministic CSV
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

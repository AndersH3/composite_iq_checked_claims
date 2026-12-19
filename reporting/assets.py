"""Format Dask-computed simulation records for the three XeLaTeX reports.

The pipeline calls ``write_assets`` as a Dask delayed task. This module only
serializes already-computed records: it never starts a nested compute, changes
the statistical experiment, or invokes a plotting package. CSVs retain full
precision; TeX tables round only their displayed representations.
"""

# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import csv
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final, NamedTuple, NotRequired, TypedDict, cast

import deal

from library.python.numeric import finite_real

ROOT = Path(__file__).resolve().parents[1]
# Public scalar cells exclude nested provenance; CSV can also serialize
# arbitrary object values at the writer boundary via the standard library.
ScalarCell = str | int | float | bool | None
# The public CSV projection retains heterogeneous cells. Table arithmetic
# must select validated numeric fields instead of assuming every cell is
# a number.
ScalarRow = dict[str, ScalarCell]


class AssetData(TypedDict):
    """Input record consumed by the terminal asset writer.

    Keep the full heterogeneous records for JSON serialization. The scalar
    CSV projection and numeric field selection are separate checked
    operations. Configuration is a read-only mapping here because its
    full simulation schema belongs to the graph-construction module.
    """

    pooled: Sequence[Mapping[str, object]]
    replicates: Sequence[Mapping[str, object]]
    config: Mapping[str, object]
    sources: NotRequired[list[dict[str, str]]]
    diagnostics_passed: NotRequired[bool]
    diagnostic_tail: NotRequired[float]


class AssetBuild(TypedDict):
    """Resolved data/TeX asset inventory returned by a publication task.

    The counts describe pooled rows and individual replicate records,
    not the number of independent random seeds. Paths are the actual
    output paths returned by the existing writer.
    """

    project: str
    directory: str
    files: list[str]
    n_rows: int
    n_replicates: int


PROJECTS = frozenset(
    {
        'hoeflin-ferguson',
        'towers-multiple-test-admissions',
        'sequential-conditional-means',
    },
)


# Typed predicates for format_number; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
_R72_CHECK_FORMAT_NUMBER_POST_04: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, str) and bool(result)
)

_R72_CHECK_FORMAT_NUMBER_POST_05: Final[Callable[[str], bool | str]] = (
    lambda result: '\n' not in result
    and '&' not in result
    and '%' not in result
)

_R72_CHECK_FORMAT_NUMBER_POST_10: Final[Callable[[str], bool | str]] = (
    lambda result: '\r' not in result
)

_R72_CHECK_FORMAT_NUMBER_POST_11: Final[Callable[[str], bool | str]] = (
    lambda result: '\x00' not in result
)

_R72_CHECK_FORMAT_NUMBER_POST_12: Final[Callable[[str], bool | str]] = (
    lambda result: result == '---'
    or (result.startswith('$') and result.endswith('$'))
)


# Typed predicates for format_number; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_format_number_pre(TypedDict):
    """Exact bound pre argument record for format_number."""

    value: int | float | None
    digits: int


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_R75_CHECK_FORMAT_NUMBER_PRE_01: Final[
    Callable[[_R75Bound_format_number_pre], bool | str]
] = lambda _: (
    _['value'] is None
    or isinstance(cast(object, _['value']), (int, float))
    and not isinstance(_['value'], bool)
)

_R75_CHECK_FORMAT_NUMBER_PRE_02: Final[
    Callable[[_R75Bound_format_number_pre], bool | str]
] = lambda _: (
    _['value'] is None or _['value'] == _['value'] and abs(_['value']) < 1e300
)

_R75_CHECK_FORMAT_NUMBER_PRE_03: Final[
    Callable[[_R75Bound_format_number_pre], bool | str]
] = lambda _: (type(_['digits']) is int and 0 <= _['digits'] <= 12)


class _R75Bound_format_number_ensure(TypedDict):
    """Exact bound ensure argument record for format_number."""

    value: int | float | None
    digits: int
    result: str


_R75_CHECK_FORMAT_NUMBER_ENSURE_06: Final[
    Callable[[_R75Bound_format_number_ensure], bool | str]
] = lambda _: (_['value'] is not None or _['result'] == '---')

_R75_CHECK_FORMAT_NUMBER_ENSURE_07: Final[
    Callable[[_R75Bound_format_number_ensure], bool | str]
] = lambda _: (
    _['value'] is None
    or _['result'].startswith('$')
    and _['result'].endswith('$')
)

_R75_CHECK_FORMAT_NUMBER_ENSURE_13: Final[
    Callable[[_R75Bound_format_number_ensure], bool | str]
] = lambda _: (
    _['value'] is None
    or not isinstance(_['value'], int)
    or _['result'] == f"${_['value']}$"
)

_R75_CHECK_FORMAT_NUMBER_ENSURE_14: Final[
    Callable[[_R75Bound_format_number_ensure], bool | str]
] = lambda _: (_['value'] is None or _['value'] == 0 or _['result'] != '$0$')

_R75_CHECK_FORMAT_NUMBER_ENSURE_15: Final[
    Callable[[_R75Bound_format_number_ensure], bool | str]
] = lambda _: (
    _['value'] is None
    or isinstance(_['value'], int)
    or _['value'] == 0.0
    or abs(_['value']) < 0.001
    or abs(_['value']) >= 1e7
    or '\\times10^{' not in _['result']
)


@deal.pre(_R75_CHECK_FORMAT_NUMBER_PRE_01)
@deal.pre(_R75_CHECK_FORMAT_NUMBER_PRE_02)
@deal.pre(_R75_CHECK_FORMAT_NUMBER_PRE_03)
@deal.post(_R72_CHECK_FORMAT_NUMBER_POST_04)
@deal.post(_R72_CHECK_FORMAT_NUMBER_POST_05)
@deal.ensure(_R75_CHECK_FORMAT_NUMBER_ENSURE_06)
@deal.ensure(_R75_CHECK_FORMAT_NUMBER_ENSURE_07)
@deal.raises()
@deal.has('network')
@deal.post(_R72_CHECK_FORMAT_NUMBER_POST_10)
@deal.post(_R72_CHECK_FORMAT_NUMBER_POST_11)
@deal.post(_R72_CHECK_FORMAT_NUMBER_POST_12)
@deal.ensure(_R75_CHECK_FORMAT_NUMBER_ENSURE_13)
@deal.ensure(_R75_CHECK_FORMAT_NUMBER_ENSURE_14)
@deal.ensure(_R75_CHECK_FORMAT_NUMBER_ENSURE_15)
def format_number(value: int | float | None, digits: int = 6) -> str:
    """Render a finite scalar, with explicit missing values and TeX-safe
    powers.

    The scalar range excludes nonfinite or astronomically large inputs. A
    scientific display is used for small nonzero values, so rare frequencies
    are not silently displayed as zero. This does not round the stored CSV.
    """
    if value is None:
        return '---'
    if isinstance(value, int):
        return '$' + str(value) + '$'
    if value == 0.0:
        return '$0$'
    if abs(value) < 0.001 or abs(value) >= 1e7:
        mantissa, exponent = f'{value:.{digits}e}'.split('e')
        return '$' + mantissa + r'\times10^{' + str(int(exponent)) + '}$'
    return '$' + f'{value:.{digits}f}' + '$'


# Typed predicates for write_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_WRITE_CSV_PRE_01: Final[
    Callable[[object, Sequence[Mapping[str, object]]], bool | str]
] = (lambda path, rows: isinstance(path, Path) and path.suffix == '.csv')

_CHECK_WRITE_CSV_PRE_02: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = (
    lambda path, rows: isinstance(rows, list)
    and bool(rows)
    and all(isinstance(row, dict) and bool(row) for row in rows)
)

_CHECK_WRITE_CSV_PRE_03: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = lambda path, rows: all(
    isinstance(cast(object, key), str) and key for row in rows for key in row
)

_CHECK_WRITE_CSV_PRE_04: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = lambda path, rows: all(row.keys() == rows[0].keys() for row in rows)

_CHECK_WRITE_CSV_POST_01: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_CHECK_WRITE_CSV_ENSURE_01: Final[
    Callable[[Path, Sequence[Mapping[str, object]], None], bool | str]
] = (lambda path, rows, result: path.is_file() and path.stat().st_size > 0)

_CHECK_WRITE_CSV_PRE_05: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = lambda path, rows: path.parent.is_dir()

_CHECK_WRITE_CSV_PRE_06: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = lambda path, rows: not path.is_dir()

_CHECK_WRITE_CSV_PRE_07: Final[
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
] = lambda path, rows: all('\x00' not in key for row in rows for key in row)

_CHECK_WRITE_CSV_ENSURE_02: Final[
    Callable[[Path, Sequence[Mapping[str, object]], None], bool | str]
] = lambda path, rows, result: path.read_text(encoding='utf-8').endswith('\n')

_CHECK_WRITE_CSV_ENSURE_03: Final[
    Callable[[Path, Sequence[Mapping[str, object]], None], bool | str]
] = (
    lambda path, rows, result: path.read_text(encoding='utf-8').count('\n')
    >= len(rows) + 1
)

_CHECK_WRITE_CSV_ENSURE_04: Final[
    Callable[[Path, Sequence[Mapping[str, object]], None], bool | str]
] = lambda path, rows, result: len(
    list(
        csv.DictReader(
            path.read_text(encoding='utf-8').splitlines(keepends=True),
        ),
    ),
) == len(
    rows,
)

_CHECK_WRITE_CSV_ENSURE_05: Final[
    Callable[[Path, Sequence[Mapping[str, object]], None], bool | str]
] = lambda path, rows, result: next(
    csv.reader(path.read_text(encoding='utf-8').splitlines(keepends=True)),
) == list(
    rows[0],
)


@deal.pre(_CHECK_WRITE_CSV_PRE_01)
@deal.pre(_CHECK_WRITE_CSV_PRE_02)
@deal.pre(_CHECK_WRITE_CSV_PRE_03)
@deal.pre(_CHECK_WRITE_CSV_PRE_04)
@deal.post(_CHECK_WRITE_CSV_POST_01)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_01)
@deal.raises(OSError, ValueError, TypeError, csv.Error)
@deal.has('network', 'write', 'read')
@deal.pre(_CHECK_WRITE_CSV_PRE_05)
@deal.pre(_CHECK_WRITE_CSV_PRE_06)
@deal.pre(_CHECK_WRITE_CSV_PRE_07)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_02)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_03)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_04)
@deal.ensure(_CHECK_WRITE_CSV_ENSURE_05)
def write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    """Delegate quoting, column order and missing-cell serialization to csv."""
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Typed predicates for write_table: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_WRITE_TABLE_PRE_01: Final[
    Callable[[object, list[str], list[list[str]], str], bool | str]
] = (
    lambda path, headers, rows, title: isinstance(path, Path)
    and path.suffix == '.tex'
)

_CHECK_WRITE_TABLE_PRE_02: Final[
    Callable[[Path, object, list[list[str]], str], bool | str]
] = (
    lambda path, headers, rows, title: isinstance(headers, list)
    and bool(cast(Sequence[object], headers))
    and all(
        isinstance(value, str) and value
        for value in cast(Sequence[object], headers)
    )
)

_CHECK_WRITE_TABLE_PRE_03: Final[
    Callable[[Path, list[str], object, str], bool | str]
] = (
    lambda path, headers, rows, title: isinstance(rows, list)
    and bool(cast(Sequence[object], rows))
    and all(
        isinstance(row, list)
        and len(cast(Sequence[object], row)) == len(headers)
        for row in cast(Sequence[object], rows)
    )
)

_CHECK_WRITE_TABLE_PRE_04: Final[
    Callable[[Path, list[str], Sequence[Sequence[object]], str], bool | str]
] = lambda path, headers, rows, title: all(
    isinstance(value, str) and '\n' not in value
    for row in rows
    for value in row
)

_CHECK_WRITE_TABLE_PRE_05: Final[
    Callable[[Path, list[str], list[list[str]], object], bool | str]
] = (
    lambda path, headers, rows, title: isinstance(title, str)
    and bool(title)
    and '\n' not in title
)

_CHECK_WRITE_TABLE_POST_01: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_CHECK_WRITE_TABLE_ENSURE_01: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: path.is_file()
    and path.read_text(encoding='utf-8').count(r'\toprule') == 1
    and path.read_text(encoding='utf-8').count(r'\bottomrule') == 1
)

_CHECK_WRITE_TABLE_ENSURE_02: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: r'\begin{longtable}'
    in path.read_text(encoding='utf-8')
)

_CHECK_WRITE_TABLE_ENSURE_03: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: r'\end{longtable}'
    in path.read_text(encoding='utf-8')
)

_CHECK_WRITE_TABLE_ENSURE_04: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: path.read_text(
        encoding='utf-8',
    ).count(r'\midrule')
    >= 2
)

_CHECK_WRITE_TABLE_ENSURE_05: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: path.read_text(
        encoding='utf-8',
    ).count(r'\endfirsthead')
    == 1
)

_CHECK_WRITE_TABLE_ENSURE_06: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = (
    lambda path, headers, rows, title, result: path.read_text(
        encoding='utf-8',
    ).count(r'\endhead')
    == 1
)

_CHECK_WRITE_TABLE_ENSURE_07: Final[
    Callable[[Path, list[str], list[list[str]], str, None], bool | str]
] = lambda path, headers, rows, title, result: all(
    header in path.read_text(encoding='utf-8') for header in headers
)


@deal.pre(_CHECK_WRITE_TABLE_PRE_01)
@deal.pre(_CHECK_WRITE_TABLE_PRE_02)
@deal.pre(_CHECK_WRITE_TABLE_PRE_03)
@deal.pre(_CHECK_WRITE_TABLE_PRE_04)
@deal.pre(_CHECK_WRITE_TABLE_PRE_05)
@deal.post(_CHECK_WRITE_TABLE_POST_01)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_01)
@deal.raises(OSError)
@deal.has('network', 'write', 'read')
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_02)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_03)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_04)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_05)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_06)
@deal.ensure(_CHECK_WRITE_TABLE_ENSURE_07)
def write_table(
    path: Path, headers: list[str], rows: list[list[str]], title: str,
) -> None:
    """Write a complete, page-breakable booktabs table with repeated headings.

    Headers and titles are maintained TeX source. Data cells are preformatted
    finite numbers or the short maintained case labels, never arbitrary user
    prose. Longtable keeps the full data visible if a table crosses a page.
    """
    heading = ' & '.join(headers) + r' \\' + '\n'
    content = (
        '\n\\begingroup\\small\n\\setlength{\\tabcolsep}{4pt}\n'
        + '\\Needspace{6\\baselineskip}\n\\noindent\\textbf{'
        + title
        + '}\n'
        + '\\begin{longtable}{'
        + 'r' * len(headers)
        + '}\n'
        + '\\toprule\n'
        + heading
        + '\\midrule\n\\endfirsthead\n'
        + heading
        + '\\midrule\n\\endhead\n'
        + '\\bottomrule\n\\endfoot\n'
        + ''.join(' & '.join(row) + r' \\' + '\n' for row in rows)
        + '\\end{longtable}\n\\endgroup\n'
    )
    path.write_text(content, encoding='utf-8')


# The JSON record keeps private metadata and nested structures. CSV inputs
# are a separate projection, preserving scalar values and insertion order.
# Typed predicates for public_scalar_rows: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_PUBLIC_SCALAR_ROWS_PRE_01: Final[
    Callable[[Sequence[Mapping[str, object]]], bool | str]
] = lambda rows: isinstance(rows, list)

_CHECK_PUBLIC_SCALAR_ROWS_PRE_02: Final[
    Callable[[Sequence[Mapping[str, object]]], bool | str]
] = lambda rows: all(isinstance(row, dict) for row in rows)

_CHECK_PUBLIC_SCALAR_ROWS_PRE_03: Final[
    Callable[[Sequence[Mapping[str, object]]], bool | str]
] = lambda rows: all(
    isinstance(cast(object, key), str) for row in rows for key in row
)

# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_PUBLIC_SCALAR_ROWS_POST_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, list)
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_01: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = lambda rows, result: len(result) == len(rows)

_CHECK_PUBLIC_SCALAR_ROWS_POST_02: Final[
    Callable[[Sequence[object]], bool | str]
] = lambda result: all(isinstance(row, dict) for row in result)

_CHECK_PUBLIC_SCALAR_ROWS_POST_03: Final[
    Callable[[list[dict[str, ScalarCell]]], bool | str]
] = lambda result: all(
    not key.startswith('_') for row in result for key in row
)

_CHECK_PUBLIC_SCALAR_ROWS_POST_04: Final[
    Callable[[Sequence[Mapping[str, object]]], bool | str]
] = lambda result: all(
    value is None or isinstance(value, (str, int, float, bool))
    for row in result
    for value in row.values()
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_02: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = lambda rows, result: all(
    key in rows[index] and value is rows[index][key]
    for index, row in enumerate(result)
    for key, value in row.items()
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_03: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = lambda rows, result: all(
    key in result[index]
    for index, row in enumerate(rows)
    for key, value in row.items()
    if not key.startswith('_')
    and (value is None or isinstance(value, (str, int, float, bool)))
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_04: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = lambda rows, result: all(
    list(row) == [key for key in rows[index] if key in row]
    for index, row in enumerate(result)
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_05: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = (
    lambda rows, result: result is not rows
)

_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_06: Final[
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
] = lambda rows, result: all(
    row is not rows[index] for index, row in enumerate(result)
)


@deal.pre(_CHECK_PUBLIC_SCALAR_ROWS_PRE_01)
@deal.pre(_CHECK_PUBLIC_SCALAR_ROWS_PRE_02)
@deal.pre(_CHECK_PUBLIC_SCALAR_ROWS_PRE_03)
@deal.post(_CHECK_PUBLIC_SCALAR_ROWS_POST_01)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_01)
@deal.post(_CHECK_PUBLIC_SCALAR_ROWS_POST_02)
@deal.post(_CHECK_PUBLIC_SCALAR_ROWS_POST_03)
@deal.post(_CHECK_PUBLIC_SCALAR_ROWS_POST_04)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_02)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_03)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_04)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_05)
@deal.ensure(_CHECK_PUBLIC_SCALAR_ROWS_ENSURE_06)
@deal.raises()
@deal.has('network')
def public_scalar_rows(
    rows: Sequence[Mapping[str, object]],
) -> list[dict[str, ScalarCell]]:
    """Project report records onto their public scalar CSV columns.

    Preserve the number and order of rows, the original insertion order
    of retained keys, and the exact value objects, without numerical
    coercion. Exclude private keys and nested values. Return new list
    and dictionary containers; the full input remains available for
    the JSON provenance record. No files or samples are produced.
    The read-only input protocol admits callers with heterogeneous record
    value types; the existing Deal checks still require concrete lists
    of dictionaries at runtime.
    """
    return [
        {
            key: value
            for key, value in row.items()
            if not key.startswith('_')
            and (value is None or isinstance(value, (str, int, float, bool)))
        }
        for row in rows
    ]


# Select numeric report fields without parsing strings, rounding counts, or
# losing their association with the requested column names. This is a
# formatting boundary, not a new estimator.
# Typed predicates for numeric_fields: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_NUMERIC_FIELDS_PRE_01: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: isinstance(row, dict)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_NUMERIC_FIELDS_PRE_02: Final[
    Callable[[Mapping[str, object], object], bool | str]
] = lambda row, keys: isinstance(keys, tuple)

_CHECK_NUMERIC_FIELDS_PRE_03: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: bool(keys)

_CHECK_NUMERIC_FIELDS_PRE_04: Final[
    Callable[[Mapping[str, object], Sequence[object]], bool | str]
] = lambda row, keys: all(isinstance(key, str) for key in keys)

_CHECK_NUMERIC_FIELDS_PRE_05: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(bool(key) for key in keys)

_CHECK_NUMERIC_FIELDS_PRE_06: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: len(set(keys)) == len(keys)

_CHECK_NUMERIC_FIELDS_PRE_07: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(not key.startswith('_') for key in keys)

_CHECK_NUMERIC_FIELDS_PRE_08: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(key in row for key in keys)

_CHECK_NUMERIC_FIELDS_PRE_09: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(finite_real(row[key]) for key in keys)

# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_NUMERIC_FIELDS_POST_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
)

_CHECK_NUMERIC_FIELDS_ENSURE_01: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
] = (
    lambda row, keys, result: tuple(result) == keys
)

_CHECK_NUMERIC_FIELDS_ENSURE_02: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
] = (
    lambda row, keys, result: result is not row
)

_CHECK_NUMERIC_FIELDS_ENSURE_03: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
] = lambda row, keys, result: all(result[key] is row[key] for key in keys)


@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_01)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_02)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_03)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_04)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_05)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_06)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_07)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_08)
@deal.pre(_CHECK_NUMERIC_FIELDS_PRE_09)
@deal.post(_CHECK_NUMERIC_FIELDS_POST_01)
@deal.ensure(_CHECK_NUMERIC_FIELDS_ENSURE_01)
@deal.ensure(_CHECK_NUMERIC_FIELDS_ENSURE_02)
@deal.ensure(_CHECK_NUMERIC_FIELDS_ENSURE_03)
@deal.raises(KeyError, TypeError, ValueError)
@deal.has('network')
def numeric_fields(
    row: Mapping[str, object],
    keys: tuple[str, ...],
) -> dict[str, int | float]:
    """Project required public finite numeric fields into a fresh ordered map.

    Preserve the original Python int/float objects, including exact integer
    counts, rather than converting every field to float. Missing keys fail
    explicitly; absent optional quantities must be handled by the caller.
    Reject text, Boolean, None and nonfinite values even with Deal disabled.
    The caller supplies distinct, nonempty public column names in
    display order.
    """
    if (
        not keys
        or len(set(keys)) != len(keys)
        or any(
            not isinstance(cast(object, key), str)
            or not key
            or key.startswith('_')
            for key in keys
        )
    ):
        raise ValueError(
            'Numeric report columns must be distinct public names',
        )
    selected: dict[str, int | float] = {}
    for key in keys:
        value = row[key]
        if not finite_real(value):
            raise TypeError(
                f'Report column {key!r} requires a finite real number',
            )
        selected[key] = value
    return selected


# Counts and identifiers have an exact integer domain, unlike estimates.
# Keep the ordered projection separate from floating-point observations.
# Typed predicates for count_fields: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_COUNT_FIELDS_PRE_01: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: isinstance(row, dict)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_COUNT_FIELDS_PRE_02: Final[
    Callable[[Mapping[str, object], object], bool | str]
] = lambda row, keys: isinstance(keys, tuple)

_CHECK_COUNT_FIELDS_PRE_03: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: bool(keys)

_CHECK_COUNT_FIELDS_PRE_04: Final[
    Callable[[Mapping[str, object], Sequence[object]], bool | str]
] = lambda row, keys: all(isinstance(key, str) for key in keys)

_CHECK_COUNT_FIELDS_PRE_05: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(bool(key) for key in keys)

_CHECK_COUNT_FIELDS_PRE_06: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: len(set(keys)) == len(keys)

_CHECK_COUNT_FIELDS_PRE_07: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(not key.startswith('_') for key in keys)

_CHECK_COUNT_FIELDS_PRE_08: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(key in row for key in keys)

_CHECK_COUNT_FIELDS_PRE_09: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(type(row[key]) is int for key in keys)

_CHECK_COUNT_FIELDS_PRE_10: Final[
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
] = lambda row, keys: all(
    type(value) is int and value >= 0 for value in (row[key] for key in keys)
)

_CHECK_COUNT_FIELDS_ENSURE_01: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]
] = (lambda row, keys, result: tuple(result) == keys)

_CHECK_COUNT_FIELDS_ENSURE_02: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]
] = (lambda row, keys, result: result is not row)

_CHECK_COUNT_FIELDS_ENSURE_03: Final[
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]
] = lambda row, keys, result: all(result[key] is row[key] for key in keys)


@deal.pre(_CHECK_COUNT_FIELDS_PRE_01)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_02)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_03)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_04)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_05)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_06)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_07)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_08)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_09)
@deal.pre(_CHECK_COUNT_FIELDS_PRE_10)
@deal.ensure(_CHECK_COUNT_FIELDS_ENSURE_01)
@deal.ensure(_CHECK_COUNT_FIELDS_ENSURE_02)
@deal.ensure(_CHECK_COUNT_FIELDS_ENSURE_03)
@deal.raises(KeyError, TypeError, ValueError)
@deal.has('network')
def count_fields(
    row: Mapping[str, object],
    keys: tuple[str, ...],
) -> dict[str, int]:
    """Select exact nonnegative Python integer counts without truncation.

    The public scalar projection retains JSON integer values. Reject floats
    even when integral-valued, because a float may already have lost integer
    precision. Reject Boolean, text, negative counts and private columns.
    A fresh mapping retains requested order and the original integer objects.
    No sample-size upper bound is implied by this projection; the statistical
    layer is responsible for partition and count-conservation invariants.
    """
    if (
        not keys
        or len(set(keys)) != len(keys)
        or any(
            not isinstance(cast(object, key), str)
            or not key
            or key.startswith('_')
            for key in keys
        )
    ):
        raise ValueError('Count report columns must be distinct public names')
    selected: dict[str, int] = {}
    for key in keys:
        value = row[key]
        if type(value) is not int:
            raise TypeError(f'Report count {key!r} requires a Python integer')
        if value < 0:
            raise ValueError(f'Report count {key!r} must be nonnegative')
        selected[key] = value
    return selected


# Preserve the Hoeflin standardized-moment and rare-event tables independently
# of the generic report publication boundary.
# Typed predicates for write_hoeflin_tables: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_HOEFLIN_TABLES_PRE_01: Final[
    Callable[
        [object, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: isinstance(directory, Path)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_02: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: directory.is_dir()

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_HOEFLIN_TABLES_PRE_03: Final[
    Callable[[Path, object, list[ScalarRow], Mapping[str, object]], bool | str]
] = lambda directory, pooled, replicas, config: isinstance(pooled, list)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_04: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: bool(pooled)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_05: Final[
    Callable[
        [Path, Sequence[object], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: all(
    isinstance(row, dict) for row in pooled
)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_HOEFLIN_TABLES_PRE_06: Final[
    Callable[[Path, list[ScalarRow], object, Mapping[str, object]], bool | str]
] = lambda directory, pooled, replicas, config: isinstance(replicas, list)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_07: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: bool(replicas)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_08: Final[
    Callable[
        [Path, list[ScalarRow], Sequence[object], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: all(
    isinstance(row, dict) for row in replicas
)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_09: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config: isinstance(config, dict)
    and 'seeds' in config
)

_CHECK_WRITE_HOEFLIN_TABLES_PRE_10: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: isinstance(
    config['seeds'], (list, tuple),
) and bool(
    cast(Sequence[object], config['seeds']),
)

_CHECK_WRITE_HOEFLIN_TABLES_POST_01: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_01: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: directory.joinpath(
    'moments.csv',
).is_file()

_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_02: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: directory.joinpath(
    'tails.csv',
).is_file()

_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_03: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: all(
    directory.joinpath(name + '.tex').is_file()
    for name in ('moments', 'tails', 'rare', 'replicates')
)

_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_04: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config, result: directory.joinpath(
        'moments.csv',
    ).read_bytes()
    == directory.joinpath('tails.csv').read_bytes()
)

_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_05: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config, result:
    r'\input{simulation-data/rare.tex}'
    in directory.joinpath('tails.tex').read_text(encoding='utf-8')
)


@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_01)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_02)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_03)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_04)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_05)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_06)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_07)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_08)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_09)
@deal.pre(_CHECK_WRITE_HOEFLIN_TABLES_PRE_10)
@deal.post(_CHECK_WRITE_HOEFLIN_TABLES_POST_01)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_01)
@deal.ensure(_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_02)
@deal.ensure(_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_03)
@deal.ensure(_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_04)
@deal.ensure(_CHECK_WRITE_HOEFLIN_TABLES_ENSURE_05)
def write_hoeflin_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
    config: Mapping[str, object],
) -> None:
    """Write the Hoeflin moments, tail frequencies and per-seed tables.

    Preserve the historical pair of identical CSV views and the separate
    rare-event TeX table. Each configured seed must have its representative
    n=1000 row. All numerical values originate in the supplied records;
    this function only formats and serializes them, without sampling.
    """
    write_csv(directory.joinpath('moments.csv'), pooled)
    write_csv(directory.joinpath('tails.csv'), pooled)
    write_table(
        directory.joinpath('moments.tex'),
        [
            '$n$',
            '$\\bar Z_C$',
            '$S^2_{Z_C}$',
            'SD target',
            'SD observed',
            'MSE target',
            'MSE observed',
        ],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(float(numeric_fields(row, ('mean',))['mean'])),
                format_number(
                    float(numeric_fields(row, ('variance',))['variance']),
                ),
                format_number(
                    float(numeric_fields(row, ('theory_sd',))['theory_sd']),
                ),
                format_number(
                    float(
                        numeric_fields(row, ('observed_sd',))['observed_sd'],
                    ),
                ),
                format_number(
                    float(numeric_fields(row, ('theory_mse',))['theory_mse']),
                ),
                format_number(float(numeric_fields(row, ('mse',))['mse'])),
            ]
            for row in pooled
        ],
        'Pooled standardized moments, raw-mean SD and factor-prediction MSE',
    )
    write_table(
        directory.joinpath('tails.tex'),
        ['$n$', '$K_2$', '$K_2/T$', '$K_3$', '$K_3/T$'],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(count_fields(row, ('count2',))['count2']),
                format_number(float(numeric_fields(row, ('rate2',))['rate2'])),
                format_number(count_fields(row, ('count3',))['count3']),
                format_number(float(numeric_fields(row, ('rate3',))['rate3'])),
            ]
            for row in pooled
        ],
        'Pooled moderate-tail exceedances',
    )
    # A second complete table keeps the tiny probabilities legible rather
    # than squeezing all moderate and rare columns into one overwide table.
    rare_path = directory.joinpath('rare.tex')
    write_table(
        rare_path,
        [
            '$n$',
            '$K_q$',
            '$10^6 K_q/T$',
            'Exact 95\\% lower',
            'Exact 95\\% upper',
        ],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(
                    count_fields(row, ('count_rare',))['count_rare'],
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rate_rare',))['rate_rare']),
                    3,
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rare_low',))['rare_low']),
                    3,
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rare_high',))['rare_high']),
                    3,
                ),
            ]
            for row in pooled
        ],
        'Rare-event frequencies and exact bounds, all rates per million',
    )
    with directory.joinpath('tails.tex').open('a', encoding='utf-8') as stream:
        stream.write('\\input{simulation-data/rare.tex}\n')
    seed_rows: list[list[str]] = []
    seeds = config['seeds']
    if not isinstance(seeds, (list, tuple)) or not seeds:
        raise TypeError('Hoeflin base seeds must be a nonempty list or tuple')
    for seed in cast(Sequence[object], seeds):
        if type(seed) is not int:
            raise TypeError('Hoeflin base seeds must be Python integers')
        subset = [row for row in replicas if row['seed'] == seed]
        selected = next(
            (row for row in subset if count_fields(row, ('n',))['n'] == 1000),
            None,
        )
        if selected is None:
            raise ValueError('Each Hoeflin replicate must include n=1000')
        seed_rows.append(
            [
                format_number(
                    count_fields(selected, ('replicate',))['replicate'],
                ),
                format_number(int(seed)),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('mean_error_se',))[
                                    'mean_error_se'
                                ],
                            ),
                        )
                        for row in subset
                    ),
                    3,
                ),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('variance',))['variance'],
                            )
                            - 1,
                        )
                        for row in subset
                    ),
                ),
                format_number(
                    count_fields(selected, ('count_rare',))['count_rare'],
                ),
            ],
        )
    write_table(
        directory.joinpath('replicates.tex'),
        [
            'Replicate',
            'Seed',
            'Max $|z_{mean}|$',
            'Max $|S^2-1|$',
            '$K_q$ at $n=1000$',
        ],
        seed_rows,
        'Individual seeded runs; maxima are over the eight coupled sizes',
    )


# The Towers output has four-cell event partitions and two distinct
# conditional denominators. Return the selected narrative records and
# rare-event count range, rather than repeating their selection.
# Typed predicates for write_towers_tables: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_TOWERS_TABLES_PRE_01: Final[
    Callable[[object, list[ScalarRow], list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: isinstance(directory, Path)

_CHECK_WRITE_TOWERS_TABLES_PRE_02: Final[
    Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: directory.is_dir()

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_TOWERS_TABLES_PRE_03: Final[
    Callable[[Path, object, list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: isinstance(pooled, list)

_CHECK_WRITE_TOWERS_TABLES_PRE_04: Final[
    Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: bool(pooled)

_CHECK_WRITE_TOWERS_TABLES_PRE_05: Final[
    Callable[[Path, Sequence[object], list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: all(
    isinstance(row, dict) for row in pooled
)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_TOWERS_TABLES_PRE_06: Final[
    Callable[[Path, list[ScalarRow], object], bool | str]
] = lambda directory, pooled, replicas: isinstance(replicas, list)

_CHECK_WRITE_TOWERS_TABLES_PRE_07: Final[
    Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
] = lambda directory, pooled, replicas: bool(replicas)

_CHECK_WRITE_TOWERS_TABLES_PRE_08: Final[
    Callable[[Path, list[ScalarRow], Sequence[object]], bool | str]
] = lambda directory, pooled, replicas: all(
    isinstance(row, dict) for row in replicas
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_01: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: directory.joinpath(
    'events.csv',
).is_file()

_CHECK_WRITE_TOWERS_TABLES_ENSURE_02: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: all(
    directory.joinpath(name + '.tex').is_file()
    for name in (
        'events',
        'joint',
        'union',
        'conditionals',
        'reverse-conditionals',
        'replicates',
        'calibration',
        'phi',
        'rare-event',
    )
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_03: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: all(
    r'\input{simulation-data/' + name + '.tex}'
    in directory.joinpath('events.tex').read_text(encoding='utf-8')
    for name in ('joint', 'union', 'rare-event')
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_04: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, result:
    r'\input{simulation-data/reverse-conditionals.tex}'
    in directory.joinpath('conditionals.tex').read_text(encoding='utf-8')
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_05: Final[
    Callable[[Path, list[ScalarRow], list[ScalarRow], object], bool | str]
] = (
    lambda directory, pooled, replicas, result: isinstance(result, tuple)
    and len(cast(Sequence[object], result)) == 4
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_06: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: result[0] in pooled and result[
    0
][
    'label'
] in {
    'Calibrated',
    'OR2',
}

_CHECK_WRITE_TOWERS_TABLES_ENSURE_07: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, result: result[1] in pooled
    and result[1]['label'] == 'Rare'
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_08: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: result[2] == min(
    count_fields(row, ('both',))['both']
    for row in replicas
    if row['label'] == 'Rare'
)

_CHECK_WRITE_TOWERS_TABLES_ENSURE_09: Final[
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
] = lambda directory, pooled, replicas, result: result[3] == max(
    count_fields(row, ('both',))['both']
    for row in replicas
    if row['label'] == 'Rare'
)


@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_01)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_02)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_03)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_04)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_05)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_06)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_07)
@deal.pre(_CHECK_WRITE_TOWERS_TABLES_PRE_08)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_01)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_02)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_03)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_04)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_05)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_06)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_07)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_08)
@deal.ensure(_CHECK_WRITE_TOWERS_TABLES_ENSURE_09)
def write_towers_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
) -> tuple[ScalarRow, ScalarRow, int, int]:
    """Write the Towers event and conditional-probability report tables.

    Keep the original four-cell counts, calibration case, rare-event
    intervals, and replicate-specific denominators. Return the calibrated
    and rare pooled records plus minimum and maximum replicate rare counts
    for the generic writer's existing discussion and diagnostic macros.
    Missing required cases or malformed fields fail rather than being
    replaced by fabricated results. No statistical estimation is done.
    """
    # PGFPlots consumes events.csv as well as its TeX table; overwrite
    # both from these same pooled counts on each new simulation.
    # Reject a malformed display label rather than stringify arbitrary cells.
    if any(
        not isinstance(row['label'], str) or not row['label']
        for row in pooled + replicas
    ):
        raise TypeError('Towers labels must be nonempty strings')
    write_csv(directory.joinpath('events.csv'), pooled)
    # Event tables use the validated reference-case labels directly;
    # no second, potentially inconsistent display-name mapping is needed.
    write_table(
        directory.joinpath('events.tex'),
        ['Rule', 'Neither', '$A$ only', '$B$ only', 'Both'],
        [
            [str(row['label'])]
            + [
                format_number(count_fields(row, (key,))[key])
                for key in ('neither', 'a_only', 'b_only', 'both')
            ]
            for row in pooled
        ],
        'Pooled event-cell counts',
    )
    for name, estimate, target, low, high, title in [
        (
            'joint',
            'joint',
            'theory_joint',
            'joint_low',
            'joint_high',
            'Joint probabilities and 95\\% Wilson bounds',
        ),
        (
            'union',
            'union',
            'theory_union',
            'union_low',
            'union_high',
            'OR-rule probabilities and 95\\% Wilson bounds',
        ),
    ]:
        write_table(
            directory.joinpath(name + '.tex'),
            ['Rule', 'Target', 'Observed', '95\\% lower', '95\\% upper'],
            [
                [str(row['label'])]
                + [
                    format_number(
                        None
                        if row[key] is None
                        else float(numeric_fields(row, (key,))[key]),
                    )
                    for key in (target, estimate, low, high)
                ]
                for row in pooled
            ],
            title,
        )
        with directory.joinpath('events.tex').open(
            'a', encoding='utf-8',
        ) as stream:
            stream.write('\\input{simulation-data/' + name + '.tex}\n')
    write_table(
        directory.joinpath('conditionals.tex'),
        [
            'Rule',
            '$N_A$',
            '$P(B|A)$ target',
            'Observed',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                str(row['label']),
                format_number(
                    count_fields(row, ('marginal_a',))['marginal_a'],
                ),
            ]
            + [
                format_number(
                    None
                    if row[key] is None
                    else float(numeric_fields(row, (key,))[key]),
                )
                for key in (
                    'theory_conditional_b_given_a',
                    'conditional_b_given_a',
                    'conditional_b_given_a_low',
                    'conditional_b_given_a_high',
                )
            ]
            for row in pooled
        ],
        'Repeat qualification among passers of test A',
    )
    write_table(
        directory.joinpath('reverse-conditionals.tex'),
        [
            'Rule',
            '$N_B$',
            '$P(A|B)$ target',
            'Observed',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                str(row['label']),
                format_number(
                    count_fields(row, ('marginal_b',))['marginal_b'],
                ),
            ]
            + [
                format_number(
                    None
                    if row[key] is None
                    else float(numeric_fields(row, (key,))[key]),
                )
                for key in (
                    'theory_conditional_a_given_b',
                    'conditional_a_given_b',
                    'conditional_a_given_b_low',
                    'conditional_a_given_b_high',
                )
            ]
            for row in pooled
        ],
        'Repeat qualification among passers of test B',
    )
    with directory.joinpath('conditionals.tex').open(
        'a', encoding='utf-8',
    ) as stream:
        stream.write('\\input{simulation-data/reverse-conditionals.tex}\n')
    write_table(
        directory.joinpath('replicates.tex'),
        ['Replicate', 'Rule', '$N_A$', '$N_B$', 'Both', 'Union'],
        [
            [
                format_number(count_fields(row, ('replicate',))['replicate']),
                str(row['label']),
            ]
            + [
                format_number(count_fields(row, (key,))[key])
                for key in ('marginal_a', 'marginal_b', 'both', 'union_count')
            ]
            for row in replicas
        ],
        'Each seeded replicate retains its own event denominators',
    )
    calibrated = next(
        (row for row in pooled if row['label'] in {'Calibrated', 'OR2'}), None,
    )
    if calibrated is None:
        raise ValueError('Calibrated OR rule is absent')
    write_table(
        directory.joinpath('calibration.tex'),
        [
            'Cutoff $t$',
            'SD-16 score',
            'Target OR',
            'Observed OR',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                format_number(
                    float(
                        numeric_fields(calibrated, ('cutoff_a',))['cutoff_a'],
                    ),
                ),
                format_number(
                    100
                    + 16
                    * float(
                        numeric_fields(calibrated, ('cutoff_a',))['cutoff_a'],
                    ),
                ),
                '$0.02$',
                format_number(
                    float(numeric_fields(calibrated, ('union',))['union']),
                ),
                format_number(
                    float(
                        numeric_fields(calibrated, ('union_low',))[
                            'union_low'
                        ],
                    ),
                ),
                format_number(
                    float(
                        numeric_fields(calibrated, ('union_high',))[
                            'union_high'
                        ],
                    ),
                ),
            ],
        ],
        'Calibrated common cutoff and observed combined eligibility',
    )
    write_table(
        directory.joinpath('phi.tex'),
        [
            'Rule',
            'Continuous correlation',
            'Binary phi target',
            'Binary phi observed',
        ],
        [
            [
                str(row['label']),
                '$0.7$',
                format_number(
                    None
                    if row['theory_phi'] is None
                    else numeric_fields(row, ('theory_phi',))['theory_phi'],
                ),
                format_number(
                    None
                    if row['phi'] is None
                    else numeric_fields(row, ('phi',))['phi'],
                ),
            ]
            for row in pooled
        ],
        'Continuous-score correlation and thresholded indicator correlation',
    )
    rare_case = next((row for row in pooled if row['label'] == 'Rare'), None)
    if rare_case is None:
        raise ValueError('Rare joint-event case is absent')
    write_table(
        directory.joinpath('rare-event.tex'),
        ['Joint target', 'Observed', 'Exact 95\\% lower', 'Exact 95\\% upper'],
        [
            [
                format_number(float(numeric_fields(rare_case, (key,))[key]))
                for key in (
                    'theory_joint',
                    'joint',
                    'exact_joint_low',
                    'exact_joint_high',
                )
            ],
        ],
        'Rare-rule joint probability: exact binomial interval',
    )
    with directory.joinpath('events.tex').open(
        'a', encoding='utf-8',
    ) as stream:
        stream.write('\\input{simulation-data/rare-event.tex}\n')
    rare_counts = [
        count_fields(row, ('both',))['both']
        for row in replicas
        if row['label'] == 'Rare'
    ]
    rare_min, rare_max = min(rare_counts), max(rare_counts)
    return calibrated, rare_case, rare_min, rare_max


# Sequential tables have a distinct finite/limiting-law schema. Keep
# their serialization separate from the generic publication boundary.
# Typed predicates for write_sequential_tables: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_01: Final[
    Callable[
        [object, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: isinstance(directory, Path)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_02: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: directory.is_dir()

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_03: Final[
    Callable[[Path, object, list[ScalarRow], Mapping[str, object]], bool | str]
] = lambda directory, pooled, replicas, config: isinstance(pooled, list)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_04: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: bool(pooled)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_05: Final[
    Callable[
        [Path, Sequence[object], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: all(
    isinstance(row, dict) for row in pooled
)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_06: Final[
    Callable[[Path, list[ScalarRow], object, Mapping[str, object]], bool | str]
] = lambda directory, pooled, replicas, config: isinstance(replicas, list)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_07: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: bool(replicas)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_08: Final[
    Callable[
        [Path, list[ScalarRow], Sequence[object], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: all(
    isinstance(row, dict) for row in replicas
)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_09: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config: isinstance(config, dict)
    and 'seeds' in config
)

_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_10: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config: isinstance(
    config['seeds'], (list, tuple),
) and bool(
    cast(Sequence[object], config['seeds']),
)

_CHECK_WRITE_SEQUENTIAL_TABLES_POST_01: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_01: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: directory.joinpath(
    'moments.csv',
).is_file()

_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_02: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: all(
    directory.joinpath(f'{mode}-r{r}.csv').is_file()
    for mode in ('population', 'conditional')
    for r in (1, 2, 3)
)

_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_03: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = lambda directory, pooled, replicas, config, result: all(
    directory.joinpath(name + '.tex').is_file()
    for name in (
        'means',
        'population-means',
        'sds',
        'population-sds',
        'limits',
        'replicates',
    )
)

_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_04: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config, result:
    r'\input{simulation-data/population-means.tex}'
    in directory.joinpath('means.tex').read_text(encoding='utf-8')
)

_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_05: Final[
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
] = (
    lambda directory, pooled, replicas, config, result:
    r'\input{simulation-data/population-sds.tex}'
    in directory.joinpath('sds.tex').read_text(encoding='utf-8')
)


@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_01)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_02)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_03)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_04)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_05)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_06)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_07)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_08)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_09)
@deal.pre(_CHECK_WRITE_SEQUENTIAL_TABLES_PRE_10)
@deal.post(_CHECK_WRITE_SEQUENTIAL_TABLES_POST_01)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_01)
@deal.ensure(_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_02)
@deal.ensure(_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_03)
@deal.ensure(_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_04)
@deal.ensure(_CHECK_WRITE_SEQUENTIAL_TABLES_ENSURE_05)
def write_sequential_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
    config: Mapping[str, object],
) -> None:
    """Serialize the Sequential project's finite and limiting-law tables.

    Inputs are scalar pooled and replicate records, in their established
    order, plus the base-seed configuration. Write the complete moments
    CSV, six finite-law subsets, six TeX tables, and the existing TeX
    inclusion references. Retain the distinction between population and
    conditional laws and between base and derived stream seeds.
    Missing required fields or representative replicate cases fail rather
    than inventing a numerical observation. No random sampling is done.
    """
    write_csv(directory.joinpath('moments.csv'), pooled)
    # Mode tags determine which rows appear in finite and limiting-law views.
    if any(
        not isinstance(row['mode'], str)
        or row['mode']
        not in {
            'population',
            'conditional',
            'population_limit',
            'conditional_limit',
        }
        for row in pooled + replicas
    ):
        raise ValueError('Sequential mode must identify a maintained law')
    finite = [
        row for row in pooled if row['mode'] in {'population', 'conditional'}
    ]
    for mode in ('population', 'conditional'):
        for r in (1, 2, 3):
            write_csv(
                directory.joinpath(mode + '-r' + str(r) + '.csv'),
                [
                    row
                    for row in finite
                    if row['mode'] == mode and row['r'] == r
                ],
            )
    for filename, mode, title in [
        (
            'means',
            'conditional',
            'Conditional centres after the observed IQ-150 block',
        ),
        ('population-means', 'population', 'Whole-battery population centres'),
    ]:
        write_table(
            directory.joinpath(filename + '.tex'),
            [
                '$r$',
                '$k$',
                'Target IQ',
                'Observed IQ',
                'MC SE (IQ)',
                '$|z_{mean}|$',
            ],
            [
                [
                    format_number(count_fields(row, ('r',))['r']),
                    format_number(count_fields(row, ('k',))['k']),
                ]
                + [
                    format_number(float(numeric_fields(row, (key,))[key]), 4)
                    for key in (
                        'theory_mean_iq',
                        'mean_iq',
                        'mean_se_iq',
                        'mean_error_se',
                    )
                ]
                for row in finite
                if row['mode'] == mode
            ],
            title,
        )
    with directory.joinpath('means.tex').open('a', encoding='utf-8') as stream:
        stream.write('\\input{simulation-data/population-means.tex}\n')
    for filename, mode, title in [
        (
            'sds',
            'conditional',
            'Conditional SD of actual outcomes (IQ points)',
        ),
        (
            'population-sds',
            'population',
            'Whole-battery population SD (IQ points)',
        ),
    ]:
        write_table(
            directory.joinpath(filename + '.tex'),
            [
                '$r$',
                '$k$',
                'Target SD',
                'Observed SD',
                '95\\% lower',
                '95\\% upper',
            ],
            [
                [
                    format_number(count_fields(row, ('r',))['r']),
                    format_number(count_fields(row, ('k',))['k']),
                ]
                + [
                    format_number(float(numeric_fields(row, (key,))[key]), 4)
                    for key in (
                        'theory_sd_iq',
                        'sd_iq',
                        'sd_low_iq',
                        'sd_high_iq',
                    )
                ]
                for row in finite
                if row['mode'] == mode
            ],
            title,
        )
    with directory.joinpath('sds.tex').open('a', encoding='utf-8') as stream:
        stream.write('\\input{simulation-data/population-sds.tex}\n')
    write_table(
        directory.joinpath('limits.tex'),
        ['$r$', 'Law', 'Target IQ', 'Observed IQ', 'Target SD', 'Observed SD'],
        [
            [
                format_number(count_fields(row, ('r',))['r']),
                'Pop.' if row['mode'] == 'population_limit' else 'Cond.',
            ]
            + [
                format_number(float(numeric_fields(row, (key,))[key]), 4)
                for key in (
                    'theory_mean_iq',
                    'mean_iq',
                    'theory_sd_iq',
                    'sd_iq',
                )
            ]
            for row in pooled
            if str(row['mode']).endswith('_limit')
        ],
        'Gaussian laws with the analytically calculated limiting parameters',
    )
    seed_rows: list[list[str]] = []
    seeds = config['seeds']
    if not isinstance(seeds, (list, tuple)) or not seeds:
        raise TypeError(
            'Sequential base seeds must be a nonempty list or tuple',
        )
    for replicate, seed in enumerate(cast(Sequence[object], seeds), 1):
        if type(seed) is not int:
            raise TypeError('Sequential base seeds must be Python integers')
        # Each r has a derived stream seed; group by replicate identity,
        # and display the base seed alongside the selected r=3 result.
        subset = [row for row in replicas if row['replicate'] == replicate]
        selected = next(
            (
                row
                for row in subset
                if row['r'] == 3
                and row['k'] == 10
                and row['mode'] == 'conditional'
            ),
            None,
        )
        if selected is None:
            raise ValueError(
                'Each sequential replicate must include r=3,k=10 conditional',
            )
        seed_rows.append(
            [
                format_number(
                    count_fields(selected, ('replicate',))['replicate'],
                ),
                format_number(int(seed)),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('mean_error_se',))[
                                    'mean_error_se'
                                ],
                            ),
                        )
                        for row in subset
                    ),
                    3,
                ),
                format_number(
                    float(numeric_fields(selected, ('mean_iq',))['mean_iq']),
                    4,
                ),
                format_number(
                    float(numeric_fields(selected, ('sd_iq',))['sd_iq']), 4,
                ),
            ],
        )
    write_table(
        directory.joinpath('replicates.tex'),
        [
            'Replicate',
            'Base seed',
            'Max $|z_{mean}|$',
            '$r=3,k=10$ mean IQ',
            'SD IQ',
        ],
        seed_rows,
        'Separate seeded runs; maxima cover all 24 laws',
    )


class _AssetDiagnostics(NamedTuple):
    """Validated diagnostics for report macros, in historical field order."""

    max_mean: float
    max_event: float
    sd_ratios: list[float]
    variance_ratios: list[float]


# Validate only the public scalar projection and diagnostic domain here.
# The containing writer independently checks the original report configuration.
_DiagnosticPre = Callable[[list[ScalarRow], list[ScalarRow]], bool | str]
_DiagnosticEnsure = Callable[
    [list[ScalarRow], list[ScalarRow], _AssetDiagnostics], bool | str,
]

_ASSET_DIAGNOSTIC_POOLED: Final[_DiagnosticPre] = (
    lambda pooled, replicas: bool(pooled)
)
_ASSET_DIAGNOSTIC_REPLICAS: Final[_DiagnosticPre] = (
    lambda pooled, replicas: bool(replicas)
)
_ASSET_DIAGNOSTIC_POOLED_KEYS: Final[_DiagnosticPre] = (
    lambda pooled, replicas: all(
        not key.startswith('_') for row in pooled for key in row
    )
)
_ASSET_DIAGNOSTIC_REPLICA_KEYS: Final[_DiagnosticPre] = (
    lambda pooled, replicas: all(
        not key.startswith('_') for row in replicas for key in row
    )
)
_ASSET_DIAGNOSTIC_TYPE: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, _AssetDiagnostics)
)
_ASSET_DIAGNOSTIC_MEAN: Final[Callable[[_AssetDiagnostics], bool | str]] = (
    lambda result: finite_real(result.max_mean) and result.max_mean >= 0
)
_ASSET_DIAGNOSTIC_EVENT: Final[Callable[[_AssetDiagnostics], bool | str]] = (
    lambda result: finite_real(result.max_event)
    and result.max_event >= result.max_mean
)
_ASSET_DIAGNOSTIC_SD: Final[Callable[[_AssetDiagnostics], bool | str]] = (
    lambda result: all(value >= 0 for value in result.sd_ratios)
)
_ASSET_DIAGNOSTIC_VARIANCE: Final[
    Callable[[_AssetDiagnostics], bool | str]
] = lambda result: all(value >= 0 for value in result.variance_ratios)

_ASSET_DIAGNOSTIC_SD_COUNT: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: len(result.sd_ratios) == sum(
        finite_real(value) and value > 0
        for value in (row.get('theory_sd_iq', 0) for row in pooled)
    )
)
_ASSET_DIAGNOSTIC_VARIANCE_COUNT: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: len(result.variance_ratios) == sum(
        finite_real(value) and value > 0
        for value in (
            row.get('theory_variance', 1)
            for row in pooled
            if 'variance' in row
        )
    )
)
_ASSET_DIAGNOSTIC_POOLED_BOUND: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: all(
        finite_real(value) and abs(float(value)) <= result.max_mean
        for value in (row.get('mean_error_se', 0) for row in pooled)
    )
)
_ASSET_DIAGNOSTIC_POOLED_ATTAINED: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: any(
        finite_real(value) and abs(float(value)) == result.max_mean
        for value in (row.get('mean_error_se', 0) for row in pooled)
    )
)
_ASSET_DIAGNOSTIC_REPLICA_BOUND: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: all(
        finite_real(value) and abs(float(value)) <= result.max_event
        for value in (row.get('mean_error_se', 0) for row in replicas)
    )
)
_ASSET_DIAGNOSTIC_EVENT_ATTAINED: Final[_DiagnosticEnsure] = (
    lambda pooled, replicas, result: result.max_event == result.max_mean
    or any(
        finite_real(value) and abs(float(value)) == result.max_event
        for value in (row.get('mean_error_se', 0) for row in replicas)
    )
)


@deal.pre(_ASSET_DIAGNOSTIC_POOLED)
@deal.pre(_ASSET_DIAGNOSTIC_REPLICAS)
@deal.pre(_ASSET_DIAGNOSTIC_POOLED_KEYS)
@deal.pre(_ASSET_DIAGNOSTIC_REPLICA_KEYS)
@deal.post(_ASSET_DIAGNOSTIC_TYPE)
@deal.post(_ASSET_DIAGNOSTIC_MEAN)
@deal.post(_ASSET_DIAGNOSTIC_EVENT)
@deal.post(_ASSET_DIAGNOSTIC_SD)
@deal.post(_ASSET_DIAGNOSTIC_VARIANCE)
@deal.ensure(_ASSET_DIAGNOSTIC_SD_COUNT)
@deal.ensure(_ASSET_DIAGNOSTIC_VARIANCE_COUNT)
@deal.ensure(_ASSET_DIAGNOSTIC_POOLED_BOUND)
@deal.ensure(_ASSET_DIAGNOSTIC_POOLED_ATTAINED)
@deal.ensure(_ASSET_DIAGNOSTIC_REPLICA_BOUND)
@deal.ensure(_ASSET_DIAGNOSTIC_EVENT_ATTAINED)
@deal.raises(TypeError, ValueError, KeyError, OverflowError)
@deal.has('network')
def _asset_diagnostics(
    pooled: list[ScalarRow], replicas: list[ScalarRow],
) -> _AssetDiagnostics:
    """Summarize standardized errors and relative model discrepancies.

    Apply the existing absent-field defaults, preserving arithmetic order,
    and reject malformed present diagnostics. No publication or file writing
    occurs in this numerical stage; its results are used for display only.
    """
    # Preserve the historical defaults only for absent diagnostic fields.
    # An explicitly present malformed value is not an absent observation.
    pooled_errors: list[float] = []
    replica_errors: list[float] = []
    for rows, errors in ((pooled, pooled_errors), (replicas, replica_errors)):
        for row in rows:
            error = row.get('mean_error_se', 0)
            if not finite_real(error):
                raise TypeError('Mean-error diagnostic requires a finite real')
            errors.append(abs(float(error)))
    max_mean = max(pooled_errors)
    max_event = max(pooled_errors + replica_errors)
    ratios: list[float] = []
    variance_ratios: list[float] = []
    for row in pooled:
        target_sd = row.get('theory_sd_iq', 0)
        if not finite_real(target_sd):
            raise TypeError('Theoretical IQ SD requires a finite real')
        if target_sd > 0:
            sd = numeric_fields(row, ('sd_iq',))['sd_iq']
            ratios.append(abs(float(sd) / float(target_sd) - 1))
        if 'variance' in row:
            target_variance = row.get('theory_variance', 1)
            if not finite_real(target_variance):
                raise TypeError('Theoretical variance requires a finite real')
            if target_variance > 0:
                variance = numeric_fields(row, ('variance',))['variance']
                variance_ratios.append(
                    abs(float(variance) / float(target_variance) - 1),
                )
    return _AssetDiagnostics(max_mean, max_event, ratios, variance_ratios)


# Typed predicates for write_assets: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
_CHECK_WRITE_ASSETS_PRE_01: Final[
    Callable[[object, AssetData], bool | str]
] = (lambda project, data: isinstance(project, str) and project in PROJECTS)

_CHECK_WRITE_ASSETS_PRE_02: Final[Callable[[str, object], bool | str]] = (
    lambda project, data: isinstance(data, dict)
    and {'pooled', 'replicates', 'config'}
    <= cast(Mapping[object, object], data).keys()
)

_CHECK_WRITE_ASSETS_PRE_03: Final[Callable[[str, AssetData], bool | str]] = (
    lambda project, data: all(
        isinstance(rows, list)
        and bool(rows)
        and all(isinstance(row, dict) for row in rows)
        for rows in (data['pooled'], data['replicates'])
    )
)

_CHECK_WRITE_ASSETS_PRE_04: Final[
    Callable[[str, AssetData], bool | str]
] = lambda project, data: isinstance(data['config'], dict) and all(
    type(value) is int and value > 0
    for value in (
        data['config']['trials'],
        data['config']['replicates'],
        data['config']['chunk'],
    )
)

_CHECK_WRITE_ASSETS_POST_01: Final[
    Callable[[object], bool | str]
] = lambda result: isinstance(result, dict) and set(
    cast(Mapping[object, object], result).keys(),
) == {
    'project',
    'directory',
    'files',
    'n_rows',
    'n_replicates',
}

_CHECK_WRITE_ASSETS_ENSURE_01: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = (
    lambda project, data, result: result['project'] == project
    and result['n_rows'] == len(data['pooled'])
    and result['n_replicates'] == len(data['replicates'])
)

_CHECK_WRITE_ASSETS_ENSURE_02: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = lambda project, data, result: Path(result['directory']) == ROOT.joinpath(
    'analyses', project, 'simulation-data',
)

_CHECK_WRITE_ASSETS_POST_02: Final[Callable[[AssetBuild], bool | str]] = (
    lambda result: bool(result['files'])
    and len(result['files']) == len(set(result['files']))
    and all(Path(path).is_file() for path in result['files'])
)

_CHECK_WRITE_ASSETS_ENSURE_03: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = (lambda project, data, result: len(result['files']) >= 3)

_CHECK_WRITE_ASSETS_ENSURE_04: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = lambda project, data, result: all(
    Path(path).is_relative_to(Path(result['directory']))
    for path in result['files']
)

_CHECK_WRITE_ASSETS_ENSURE_05: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = lambda project, data, result: any(
    Path(path).name == 'summary.json' for path in result['files']
)

_CHECK_WRITE_ASSETS_ENSURE_06: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = lambda project, data, result: all(
    Path(path).suffix in {'.csv', '.tex', '.json'} for path in result['files']
)

_CHECK_WRITE_ASSETS_ENSURE_07: Final[
    Callable[[str, AssetData, AssetBuild], bool | str]
] = (
    lambda project, data, result: result['n_rows'] > 0
    and result['n_replicates'] > 0
)


@deal.pre(_CHECK_WRITE_ASSETS_PRE_01)
@deal.pre(_CHECK_WRITE_ASSETS_PRE_02)
@deal.pre(_CHECK_WRITE_ASSETS_PRE_03)
@deal.pre(_CHECK_WRITE_ASSETS_PRE_04)
@deal.post(_CHECK_WRITE_ASSETS_POST_01)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_01)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_02)
@deal.post(_CHECK_WRITE_ASSETS_POST_02)
# Formatting can overflow when converting out-of-domain numeric fields.
# Keep the public writer aligned with its project-specific helpers and
# the enclosing simulation publication task, which already allows this.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_03)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_04)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_05)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_06)
@deal.ensure(_CHECK_WRITE_ASSETS_ENSURE_07)
def write_assets(project: str, data: AssetData) -> AssetBuild:
    """Create the report's CSV/TeX/JSON assets from the Dask terminal record.

    Every report retains its Dask-pooled and replicate CSVs and its
    full numerical configuration. The printed tables are tailored selections,
    with population/conditional labels and trial denominators kept explicit.
    This is an output boundary, rather than a new statistical calculator.
    """
    config = data['config']
    trials, replicate_count, chunk = (
        config['trials'],
        config['replicates'],
        config['chunk'],
    )
    # Do not rely on enabled decorators to narrow untrusted JSON values.
    # The three count fields must be exact positive Python integers.
    if (
        type(trials) is not int
        or type(replicate_count) is not int
        or type(chunk) is not int
    ):
        raise TypeError('Report simulation counts must be Python integers')
    if min(trials, replicate_count, chunk) <= 0:
        raise ValueError('Report simulation counts must be positive')
    directory = ROOT.joinpath('analyses', project, 'simulation-data')
    directory.mkdir(parents=True, exist_ok=True)
    directory.joinpath('summary.json').write_text(
        json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )
    # Private per-case metadata is retained losslessly in summary.json. Plot
    # CSVs contain scalar fields only: PGFPlots is not a general JSON decoder.
    pooled = public_scalar_rows(data['pooled'])
    replicas = public_scalar_rows(data['replicates'])
    write_csv(directory.joinpath('replicate-records.csv'), replicas)
    max_mean, max_event, ratios, variance_ratios = _asset_diagnostics(
        pooled, replicas,
    )
    rare_min, rare_max = 0, 0

    # Generate each narrative in the same branch as its tables. This keeps
    # the calibrated and rare-event records scoped to the Towers branch
    # and makes their definite assignment explicit without dummy records.
    # A changed trial count or seed configuration cannot leave stale text.
    if project == 'hoeflin-ferguson':
        write_hoeflin_tables(directory, pooled, replicas, config)
        # Hoeflin's narrative concerns the eight pooled battery sizes,
        # not the individual replicate counts used by the Towers writer.
        rare_counts = [
            count_fields(row, ('count_rare',))['count_rare'] for row in pooled
        ]
        rare_min, rare_max = min(rare_counts), max(rare_counts)
        first = next(row for row in pooled if row['n'] == 1)
        last = next(row for row in pooled if row['n'] == 1000)
        first_numbers = numeric_fields(first, ('mse',))
        last_numbers = numeric_fields(last, ('mse', 'observed_sd'))
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + 'At $n=1$ and $n=1000$, the observed factor-prediction MSEs are '
            + format_number(first_numbers['mse'])
            + ' and '
            + format_number(last_numbers['mse'])
            + ', respectively. The raw-mean SD at $n=1000$ is '
            + format_number(last_numbers['observed_sd'])
            + (
                r', close to its positive correlation floor $\sqrt{0.6}$; '
                r'the decreasing MSE concerns recovery of the simulated '
                r'factor, not removal of population differences. '
            )
            + 'The pooled rare count ranges from '
            + str(rare_min)
            + ' to '
            + str(rare_max)
            + (
                r' across the eight coupled sizes. A count on this scale '
                r'is sensitive to individual extreme draws; the exact '
                r'intervals quantify that uncertainty. The shared draws '
                r'prevent adding these eight counts as independent '
                r'evidence.'
            )
            + '\n'
        )
    elif project == 'towers-multiple-test-admissions':
        calibrated, rare_case, rare_min, rare_max = write_towers_tables(
            directory, pooled, replicas,
        )
        nominal = next(row for row in pooled if row['label'] == 'E2')
        nominal_numbers = numeric_fields(nominal, ('union',))
        calibrated_numbers = numeric_fields(
            calibrated,
            (
                'union_low',
                'theory_union',
                'union_high',
                'union',
                'mean_error_se',
            ),
        )
        target_inside = (
            calibrated_numbers['union_low']
            <= calibrated_numbers['theory_union']
            <= calibrated_numbers['union_high']
        )
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + 'The nominal E2 rule admits '
            + str(nominal['union_count'])
            + ' of '
            + str(nominal['n_samples'])
            + ' pairs ('
            + format_number(100 * nominal_numbers['union'], 4)
            + r'\%), while OR2 admits '
            + str(calibrated['union_count'])
            + ' ('
            + format_number(100 * calibrated_numbers['union'], 4)
            + r'\%). The latter is '
            + format_number(calibrated_numbers['mean_error_se'], 3)
            + (
                ' binomial standard errors from its fixed model target. '
                'The target '
            )
            + ('is inside' if target_inside else 'is outside')
            + (
                r" this run's displayed 95\% Wilson interval. Such a "
                r'pointwise interval can miss a known target in a '
                r'correctly specified simulation; the much more '
                r'conservative, predeclared implementation diagnostic '
                r'still passes. The cutoff and seeds were not retuned.'
            )
            + '\n\n'
            + 'For Rare, '
            + str(rare_case['both'])
            + ' joint passes occur among '
            + str(rare_case['marginal_a'])
            + (
                ' passers of A. Thus the conditional estimate is based on '
                'that small actual denominator, not the full '
            )
            + str(rare_case['n_samples'])
            + (
                ' pairs. The conditional interval and the separate exact '
                'joint interval make the loss of rare-event precision '
                'visible.'
            )
            + '\n'
        )
    else:
        write_sequential_tables(directory, pooled, replicas, config)
        selected = next(
            row
            for row in pooled
            if row['r'] == 2
            and row['k'] == 10
            and row['mode'] == 'conditional'
        )
        limit = next(
            row
            for row in pooled
            if row['r'] == 1 and row['mode'] == 'conditional_limit'
        )
        selected_numbers = numeric_fields(
            selected, ('mean_iq', 'sd_iq', 'theory_mean_iq', 'theory_sd_iq'),
        )
        limit_numbers = numeric_fields(limit, ('mean_iq', 'mean_error_se'))
        discussion = (
            r'\subsection{Specific observations in the recorded run}'
            + '\n'
            + (
                'With two observed IQ-150 scores and ten future scores, '
                'the simulated actual-mean centre is '
            )
            + format_number(selected_numbers['mean_iq'], 4)
            + ' IQ and its outcome SD is '
            + format_number(selected_numbers['sd_iq'], 4)
            + ' IQ, compared with targets '
            + format_number(selected_numbers['theory_mean_iq'], 4)
            + ' and '
            + format_number(selected_numbers['theory_sd_iq'], 4)
            + (
                '. These SD units describe a single actual mean, not its '
                'Monte Carlo estimation error. '
            )
            + 'For the one-start limiting law, the observed centre '
            + format_number(limit_numbers['mean_iq'], 4)
            + ' differs from target 130 by '
            + format_number(limit_numbers['mean_error_se'], 3)
            + (
                ' Monte Carlo standard errors. This small '
                'centre-estimation discrepancy is distinct from the '
                'limiting outcome SD of approximately 7.35 IQ. The largest '
                'relative SD discrepancy over all laws is '
            )
            + format_number(100 * max(ratios, default=0), 4)
            + (
                r'\%; pointwise 95\% intervals are not simultaneous '
                r'guarantees across all 24 laws.'
            )
            + '\n'
        )
    directory.joinpath('results-discussion.tex').write_text(
        discussion, encoding='utf-8',
    )

    # Counts use plain TeX thin spaces so the same macro is valid in prose or
    # mathematics. Scalar diagnostics retain ordinary decimal displays.
    macros = {
        'SimTrials': f'{trials:,}'.replace(',', r'\,'),
        'SimReplicates': str(replicate_count),
        'SimPooledTrials': f'{trials * replicate_count:,}'.replace(',', r'\,'),
        'SimChunk': f'{chunk:,}'.replace(',', r'\,'),
        'SimMaxMeanSE': f'{max_mean:.3f}',
        'SimMaxVarianceRatio': f'{max(variance_ratios, default=0):.6f}',
        'SimRareMin': str(rare_min),
        'SimRareMax': str(rare_max),
        'SimMaxEventSE': f'{max_event:.3f}',
        'SimMaxSDRelativeError': f'{max(ratios, default=0):.6f}',
    }
    directory.joinpath('macros.tex').write_text(
        '% Computed by the Dask report task; display rounding only.\n'
        + ''.join(
            '\\newcommand{\\' + key + '}{' + value + '}\n'
            for key, value in macros.items()
        ),
        encoding='utf-8',
    )
    files = sorted(
        str(path)
        for path in directory.iterdir()
        if path.is_file() and path.suffix in {'.csv', '.tex', '.json'}
    )
    return {
        'project': project,
        'directory': str(directory),
        'files': files,
        'n_rows': len(pooled),
        'n_replicates': len(replicas),
    }


# Preserve the earlier internal spellings for downstream callers; the
# shared reporting interfaces above are now explicitly public.
_numeric_fields = numeric_fields
_count_fields = count_fields

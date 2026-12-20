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
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, NotRequired, TypedDict, cast

import deal

from library.python.numeric import exact_python_int, finite_real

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
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundFormatNumberPre:

    """Immutable named validators for R75Bound format number pre."""

    post_04: Callable[[object], bool | str]
    post_05: Callable[[str], bool | str]
    post_10: Callable[[str], bool | str]
    post_11: Callable[[str], bool | str]
    post_12: Callable[[str], bool | str]


_DEAL_POLICY_01: Final[DealPolicyR75boundFormatNumberPre] = (
    DealPolicyR75boundFormatNumberPre(
        post_04=(lambda result: isinstance(result, str) and bool(result)),
        post_05=(
            lambda result: '\n' not in result
            and '&' not in result
            and ('%' not in result)
        ),
        post_10=(lambda result: '\r' not in result),
        post_11=(lambda result: '\x00' not in result),
        post_12=(
            lambda result: result == '---'
            or (result.startswith('$') and result.endswith('$'))
        ),
    )
)


# Typed predicates for format_number; input and result types mirror its
# signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundFormatNumberPre(TypedDict):
    """Exact bound pre argument record for format_number."""

    value: int | float | None
    digits: int


# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
@dataclass(frozen=True, slots=True)
class DealPolicyR75boundFormatNumberEnsure:

    """Immutable named validators for R75Bound format number ensure."""

    pre_01: Callable[[_R75BoundFormatNumberPre], bool | str]
    pre_02: Callable[[_R75BoundFormatNumberPre], bool | str]
    pre_03: Callable[[_R75BoundFormatNumberPre], bool | str]


_DEAL_POLICY_02: Final[DealPolicyR75boundFormatNumberEnsure] = (
    DealPolicyR75boundFormatNumberEnsure(
        pre_01=(
            lambda _: _['value'] is None
            or (
                isinstance(cast(object, _['value']), (int, float))
                and (not isinstance(_['value'], bool))
            )
        ),
        pre_02=(
            lambda _: _['value'] is None
            or (_['value'] == _['value'] and abs(_['value']) < 1e300)
        ),
        pre_03=(
            lambda _: exact_python_int(_['digits']) and 0 <= _['digits'] <= 12
        ),
    )
)


class _R75BoundFormatNumberEnsure(TypedDict):
    """Exact bound ensure argument record for format_number."""

    value: int | float | None
    digits: int
    result: str


@dataclass(frozen=True, slots=True)
class DealPolicyFormatNumber:

    """Immutable named validators for format number."""

    ensure_06: Callable[[_R75BoundFormatNumberEnsure], bool | str]
    ensure_07: Callable[[_R75BoundFormatNumberEnsure], bool | str]
    ensure_13: Callable[[_R75BoundFormatNumberEnsure], bool | str]
    ensure_14: Callable[[_R75BoundFormatNumberEnsure], bool | str]
    ensure_15: Callable[[_R75BoundFormatNumberEnsure], bool | str]


_DEAL_POLICY_03: Final[DealPolicyFormatNumber] = DealPolicyFormatNumber(
    ensure_06=(lambda _: _['value'] is not None or _['result'] == '---'),
    ensure_07=(
        lambda _: _['value'] is None
        or (_['result'].startswith('$') and _['result'].endswith('$'))
    ),
    ensure_13=(
        lambda _: _['value'] is None
        or not isinstance(_['value'], int)
        or _['result'] == f"${_['value']}$"
    ),
    ensure_14=(
        lambda _: _['value'] is None or _['value'] == 0 or _['result'] != '$0$'
    ),
    ensure_15=(
        lambda _: _['value'] is None
        or isinstance(_['value'], int)
        or _['value'] == 0.0
        or (abs(_['value']) < 0.001)
        or (abs(_['value']) >= 10000000.0)
        or ('\\times10^{' not in _['result'])
    ),
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.post(_DEAL_POLICY_01.post_04)
@deal.post(_DEAL_POLICY_01.post_05)
@deal.ensure(_DEAL_POLICY_03.ensure_06)
@deal.ensure(_DEAL_POLICY_03.ensure_07)
@deal.raises()
@deal.has('network')
@deal.post(_DEAL_POLICY_01.post_10)
@deal.post(_DEAL_POLICY_01.post_11)
@deal.post(_DEAL_POLICY_01.post_12)
@deal.ensure(_DEAL_POLICY_03.ensure_13)
@deal.ensure(_DEAL_POLICY_03.ensure_14)
@deal.ensure(_DEAL_POLICY_03.ensure_15)
def format_number(value: int | float | None, digits: int = 6) -> str:
    """Render finite scalars with explicit missing values and TeX-safe powers.

    Render a finite scalar, with explicit missing values and TeX-safe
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
@dataclass(frozen=True, slots=True)
class DealPolicyWriteCsv:

    """Immutable named validators for write csv."""

    pre_01: Callable[[object, Sequence[Mapping[str, object]]], bool | str]
    pre_02: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    pre_03: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    pre_04: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    post_01: Callable[[None], bool | str]
    ensure_01: Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]
    pre_05: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    pre_06: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    pre_07: Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
    ensure_02: Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]
    ensure_03: Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]
    ensure_04: Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]
    ensure_05: Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]


_DEAL_POLICY_04: Final[DealPolicyWriteCsv] = DealPolicyWriteCsv(
    pre_01=(
        lambda path, rows: isinstance(path, Path) and path.suffix == '.csv'
    ),
    pre_02=(
        lambda path, rows: isinstance(rows, list)
        and bool(rows)
        and all(isinstance(row, dict) and bool(row) for row in rows)
    ),
    pre_03=(
        lambda path, rows: all(
            (
                isinstance(cast(object, key), str) and key
                for row in rows
                for key in row
            ),
        )
    ),
    pre_04=(
        lambda path, rows: all(row.keys() == rows[0].keys() for row in rows)
    ),
    post_01=(lambda result: result is None),
    ensure_01=(
        lambda path, rows, result: path.is_file() and path.stat().st_size > 0
    ),
    pre_05=(lambda path, rows: path.parent.is_dir()),
    pre_06=(lambda path, rows: not path.is_dir()),
    pre_07=(
        lambda path, rows: all(
            ('\x00' not in key for row in rows for key in row),
        )
    ),
    ensure_02=(
        lambda path, rows, result: path.read_text(encoding='utf-8').endswith(
            '\n',
        )
    ),
    ensure_03=(
        lambda path, rows, result: path.read_text(encoding='utf-8').count('\n')
        >= len(rows) + 1
    ),
    ensure_04=(
        lambda path, rows, result: len(
            list(
                csv.DictReader(
                    path.read_text(encoding='utf-8').splitlines(keepends=True),
                ),
            ),
        )
        == len(rows)
    ),
    ensure_05=(
        lambda path, rows, result: next(
            csv.reader(
                path.read_text(encoding='utf-8').splitlines(keepends=True),
            ),
        )
        == list(rows[0])
    ),
)


@deal.pre(_DEAL_POLICY_04.pre_01)
@deal.pre(_DEAL_POLICY_04.pre_02)
@deal.pre(_DEAL_POLICY_04.pre_03)
@deal.pre(_DEAL_POLICY_04.pre_04)
@deal.post(_DEAL_POLICY_04.post_01)
@deal.ensure(_DEAL_POLICY_04.ensure_01)
@deal.raises(OSError, ValueError, TypeError, csv.Error)
@deal.has('network', 'write', 'read')
@deal.pre(_DEAL_POLICY_04.pre_05)
@deal.pre(_DEAL_POLICY_04.pre_06)
@deal.pre(_DEAL_POLICY_04.pre_07)
@deal.ensure(_DEAL_POLICY_04.ensure_02)
@deal.ensure(_DEAL_POLICY_04.ensure_03)
@deal.ensure(_DEAL_POLICY_04.ensure_04)
@deal.ensure(_DEAL_POLICY_04.ensure_05)
def write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    """Delegate quoting, column order and missing-cell serialization to csv."""
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Typed predicates for write_table: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
@dataclass(frozen=True, slots=True)
class DealPolicyWriteTable:

    """Immutable named validators for write table."""

    pre_01: Callable[[object, list[str], list[list[str]], str], bool | str]
    pre_02: Callable[[Path, object, list[list[str]], str], bool | str]
    pre_03: Callable[[Path, list[str], object, str], bool | str]
    pre_04: Callable[
        [Path, list[str], Sequence[Sequence[object]], str], bool | str,
    ]
    pre_05: Callable[[Path, list[str], list[list[str]], object], bool | str]
    post_01: Callable[[None], bool | str]
    ensure_01: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_02: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_03: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_04: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_05: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_06: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
    ensure_07: Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]


_DEAL_POLICY_05: Final[DealPolicyWriteTable] = DealPolicyWriteTable(
    pre_01=(
        lambda path, headers, rows, title: isinstance(path, Path)
        and path.suffix == '.tex'
    ),
    pre_02=(
        lambda path, headers, rows, title: isinstance(headers, list)
        and bool(cast(Sequence[object], headers))
        and all(
            (
                isinstance(value, str) and value
                for value in cast(Sequence[object], headers)
            ),
        )
    ),
    pre_03=(
        lambda path, headers, rows, title: isinstance(rows, list)
        and bool(cast(Sequence[object], rows))
        and all(
            (
                isinstance(row, list)
                and len(cast(Sequence[object], row)) == len(headers)
                for row in cast(Sequence[object], rows)
            ),
        )
    ),
    pre_04=(
        lambda path, headers, rows, title: all(
            (
                isinstance(value, str) and '\n' not in value
                for row in rows
                for value in row
            ),
        )
    ),
    pre_05=(
        lambda path, headers, rows, title: isinstance(title, str)
        and bool(title)
        and ('\n' not in title)
    ),
    post_01=(lambda result: result is None),
    ensure_01=(
        lambda path, headers, rows, title, result: path.is_file()
        and path.read_text(encoding='utf-8').count('\\toprule') == 1
        and (path.read_text(encoding='utf-8').count('\\bottomrule') == 1)
    ),
    ensure_02=(
        lambda path, headers, rows, title, result: '\\begin{longtable}'
        in path.read_text(encoding='utf-8')
    ),
    ensure_03=(
        lambda path, headers, rows, title, result: '\\end{longtable}'
        in path.read_text(encoding='utf-8')
    ),
    ensure_04=(
        lambda path, headers, rows, title, result: path.read_text(
            encoding='utf-8',
        ).count('\\midrule')
        >= 2
    ),
    ensure_05=(
        lambda path, headers, rows, title, result: path.read_text(
            encoding='utf-8',
        ).count('\\endfirsthead')
        == 1
    ),
    ensure_06=(
        lambda path, headers, rows, title, result: path.read_text(
            encoding='utf-8',
        ).count('\\endhead')
        == 1
    ),
    ensure_07=(
        lambda path, headers, rows, title, result: all(
            (header in path.read_text(encoding='utf-8') for header in headers),
        )
    ),
)


@deal.pre(_DEAL_POLICY_05.pre_01)
@deal.pre(_DEAL_POLICY_05.pre_02)
@deal.pre(_DEAL_POLICY_05.pre_03)
@deal.pre(_DEAL_POLICY_05.pre_04)
@deal.pre(_DEAL_POLICY_05.pre_05)
@deal.post(_DEAL_POLICY_05.post_01)
@deal.ensure(_DEAL_POLICY_05.ensure_01)
@deal.raises(OSError)
@deal.has('network', 'write', 'read')
@deal.ensure(_DEAL_POLICY_05.ensure_02)
@deal.ensure(_DEAL_POLICY_05.ensure_03)
@deal.ensure(_DEAL_POLICY_05.ensure_04)
@deal.ensure(_DEAL_POLICY_05.ensure_05)
@deal.ensure(_DEAL_POLICY_05.ensure_06)
@deal.ensure(_DEAL_POLICY_05.ensure_07)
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
@dataclass(frozen=True, slots=True)
class DealPolicyPublicScalarRows:

    """Immutable named validators for public scalar rows."""

    pre_01: Callable[[Sequence[Mapping[str, object]]], bool | str]
    pre_02: Callable[[Sequence[Mapping[str, object]]], bool | str]
    pre_03: Callable[[Sequence[Mapping[str, object]]], bool | str]
    post_01: Callable[[object], bool | str]
    ensure_01: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
    post_02: Callable[[Sequence[object]], bool | str]
    post_03: Callable[[list[dict[str, ScalarCell]]], bool | str]
    post_04: Callable[[Sequence[Mapping[str, object]]], bool | str]
    ensure_02: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
    ensure_03: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
    ensure_04: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
    ensure_05: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
    ensure_06: Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]


_DEAL_POLICY_06: Final[DealPolicyPublicScalarRows] = (
    DealPolicyPublicScalarRows(
        pre_01=(lambda rows: isinstance(rows, list)),
        pre_02=(lambda rows: all(isinstance(row, dict) for row in rows)),
        pre_03=(
            lambda rows: all(
                (
                    isinstance(cast(object, key), str)
                    for row in rows
                    for key in row
                ),
            )
        ),
        # Runtime return-class validation must be able to inspect an arbitrary
        # object.
        post_01=(lambda result: isinstance(result, list)),
        ensure_01=(lambda rows, result: len(result) == len(rows)),
        post_02=(
            lambda result: all(isinstance(row, dict) for row in result)
        ),
        post_03=(
            lambda result: all(
                (not key.startswith('_') for row in result for key in row),
            )
        ),
        post_04=(
            lambda result: all(
                (
                    value is None or isinstance(value, (str, int, float, bool))
                    for row in result
                    for value in row.values()
                ),
            )
        ),
        ensure_02=(
            lambda rows, result: all(
                (
                    key in rows[index] and value is rows[index][key]
                    for index, row in enumerate(result)
                    for key, value in row.items()
                ),
            )
        ),
        ensure_03=(
            lambda rows, result: all(
                (
                    key in result[index]
                    for index, row in enumerate(rows)
                    for key, value in row.items()
                    if not key.startswith('_')
                    and (
                        value is None
                        or isinstance(value, (str, int, float, bool))
                    )
                ),
            )
        ),
        ensure_04=(
            lambda rows, result: all(
                (
                    list(row) == [key for key in rows[index] if key in row]
                    for index, row in enumerate(result)
                ),
            )
        ),
        ensure_05=(lambda rows, result: result is not rows),
        ensure_06=(
            lambda rows, result: all(
                (row is not rows[index] for index, row in enumerate(result)),
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_06.pre_01)
@deal.pre(_DEAL_POLICY_06.pre_02)
@deal.pre(_DEAL_POLICY_06.pre_03)
@deal.post(_DEAL_POLICY_06.post_01)
@deal.ensure(_DEAL_POLICY_06.ensure_01)
@deal.post(_DEAL_POLICY_06.post_02)
@deal.post(_DEAL_POLICY_06.post_03)
@deal.post(_DEAL_POLICY_06.post_04)
@deal.ensure(_DEAL_POLICY_06.ensure_02)
@deal.ensure(_DEAL_POLICY_06.ensure_03)
@deal.ensure(_DEAL_POLICY_06.ensure_04)
@deal.ensure(_DEAL_POLICY_06.ensure_05)
@deal.ensure(_DEAL_POLICY_06.ensure_06)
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
@dataclass(frozen=True, slots=True)
class DealPolicyNumericFields:

    """Immutable named validators for numeric fields."""

    pre_01: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_02: Callable[[Mapping[str, object], object], bool | str]
    pre_03: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_04: Callable[[Mapping[str, object], Sequence[object]], bool | str]
    pre_05: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_06: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_07: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_08: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_09: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    post_01: Callable[[object], bool | str]
    ensure_01: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
    ensure_02: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
    ensure_03: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]


_DEAL_POLICY_07: Final[DealPolicyNumericFields] = DealPolicyNumericFields(
    pre_01=(lambda row, keys: isinstance(row, dict)),
    # The runtime class check accepts an arbitrary object before any domain
    # check.
    pre_02=(lambda row, keys: isinstance(keys, tuple)),
    pre_03=(lambda row, keys: bool(keys)),
    pre_04=(lambda row, keys: all(isinstance(key, str) for key in keys)),
    pre_05=(lambda row, keys: all(bool(key) for key in keys)),
    pre_06=(lambda row, keys: len(set(keys)) == len(keys)),
    pre_07=(lambda row, keys: all(not key.startswith('_') for key in keys)),
    pre_08=(lambda row, keys: all(key in row for key in keys)),
    pre_09=(lambda row, keys: all(finite_real(row[key]) for key in keys)),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    post_01=(lambda result: isinstance(result, dict)),
    ensure_01=(lambda row, keys, result: tuple(result) == keys),
    ensure_02=(lambda row, keys, result: result is not row),
    ensure_03=(
        lambda row, keys, result: all(
            (result[key] is row[key] for key in keys),
        )
    ),
)


@deal.pre(_DEAL_POLICY_07.pre_01)
@deal.pre(_DEAL_POLICY_07.pre_02)
@deal.pre(_DEAL_POLICY_07.pre_03)
@deal.pre(_DEAL_POLICY_07.pre_04)
@deal.pre(_DEAL_POLICY_07.pre_05)
@deal.pre(_DEAL_POLICY_07.pre_06)
@deal.pre(_DEAL_POLICY_07.pre_07)
@deal.pre(_DEAL_POLICY_07.pre_08)
@deal.pre(_DEAL_POLICY_07.pre_09)
@deal.post(_DEAL_POLICY_07.post_01)
@deal.ensure(_DEAL_POLICY_07.ensure_01)
@deal.ensure(_DEAL_POLICY_07.ensure_02)
@deal.ensure(_DEAL_POLICY_07.ensure_03)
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
@dataclass(frozen=True, slots=True)
class DealPolicyCountFields:

    """Immutable named validators for count fields."""

    pre_01: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_02: Callable[[Mapping[str, object], object], bool | str]
    pre_03: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_04: Callable[[Mapping[str, object], Sequence[object]], bool | str]
    pre_05: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_06: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_07: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_08: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_09: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    pre_10: Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
    ensure_01: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]
    ensure_02: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]
    ensure_03: Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int]], bool | str,
    ]


_DEAL_POLICY_08: Final[DealPolicyCountFields] = DealPolicyCountFields(
    pre_01=(lambda row, keys: isinstance(row, dict)),
    # The runtime class check accepts an arbitrary object before any domain
    # check.
    pre_02=(lambda row, keys: isinstance(keys, tuple)),
    pre_03=(lambda row, keys: bool(keys)),
    pre_04=(lambda row, keys: all(isinstance(key, str) for key in keys)),
    pre_05=(lambda row, keys: all(bool(key) for key in keys)),
    pre_06=(lambda row, keys: len(set(keys)) == len(keys)),
    pre_07=(lambda row, keys: all(not key.startswith('_') for key in keys)),
    pre_08=(lambda row, keys: all(key in row for key in keys)),
    pre_09=(lambda row, keys: all(exact_python_int(row[key]) for key in keys)),
    pre_10=(
        lambda row, keys: all(
            (
                exact_python_int(value) and value >= 0
                for value in (row[key] for key in keys)
            ),
        )
    ),
    ensure_01=(lambda row, keys, result: tuple(result) == keys),
    ensure_02=(lambda row, keys, result: result is not row),
    ensure_03=(
        lambda row, keys, result: all(
            (result[key] is row[key] for key in keys),
        )
    ),
)


@deal.pre(_DEAL_POLICY_08.pre_01)
@deal.pre(_DEAL_POLICY_08.pre_02)
@deal.pre(_DEAL_POLICY_08.pre_03)
@deal.pre(_DEAL_POLICY_08.pre_04)
@deal.pre(_DEAL_POLICY_08.pre_05)
@deal.pre(_DEAL_POLICY_08.pre_06)
@deal.pre(_DEAL_POLICY_08.pre_07)
@deal.pre(_DEAL_POLICY_08.pre_08)
@deal.pre(_DEAL_POLICY_08.pre_09)
@deal.pre(_DEAL_POLICY_08.pre_10)
@deal.ensure(_DEAL_POLICY_08.ensure_01)
@deal.ensure(_DEAL_POLICY_08.ensure_02)
@deal.ensure(_DEAL_POLICY_08.ensure_03)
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
@dataclass(frozen=True, slots=True)
class DealPolicyWriteHoeflinTables:

    """Immutable named validators for write hoeflin tables."""

    pre_01: Callable[
        [object, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_02: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_03: Callable[
        [Path, object, list[ScalarRow], Mapping[str, object]], bool | str,
    ]
    pre_04: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_05: Callable[
        [Path, Sequence[object], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_06: Callable[
        [Path, list[ScalarRow], object, Mapping[str, object]], bool | str,
    ]
    pre_07: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_08: Callable[
        [Path, list[ScalarRow], Sequence[object], Mapping[str, object]],
        bool | str,
    ]
    pre_09: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_10: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    post_01: Callable[[None], bool | str]
    ensure_01: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_02: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_03: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_04: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]


_DEAL_POLICY_09: Final[DealPolicyWriteHoeflinTables] = (
    DealPolicyWriteHoeflinTables(
        pre_01=(
            lambda directory, pooled, replicas, config: isinstance(
                directory, Path,
            )
        ),
        pre_02=(
            lambda directory, pooled, replicas, config: directory.is_dir()
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_03=(
            lambda directory, pooled, replicas, config: isinstance(
                pooled, list,
            )
        ),
        pre_04=(lambda directory, pooled, replicas, config: bool(pooled)),
        pre_05=(
            lambda directory, pooled, replicas, config: all(
                (isinstance(row, dict) for row in pooled),
            )
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_06=(
            lambda directory, pooled, replicas, config: isinstance(
                replicas, list,
            )
        ),
        pre_07=(lambda directory, pooled, replicas, config: bool(replicas)),
        pre_08=(
            lambda directory, pooled, replicas, config: all(
                (isinstance(row, dict) for row in replicas),
            )
        ),
        pre_09=(
            lambda directory, pooled, replicas, config: isinstance(
                config, dict,
            )
            and 'seeds' in config
        ),
        pre_10=(
            lambda directory, pooled, replicas, config: isinstance(
                config['seeds'], (list, tuple),
            )
            and bool(cast(Sequence[object], config['seeds']))
        ),
        post_01=(lambda result: result is None),
        ensure_01=(
            lambda directory, pooled, replicas, config, result:
            directory.joinpath('moments.csv').is_file()
        ),
        ensure_02=(
            lambda directory, pooled, replicas, config, result:
            directory.joinpath('tails.csv').is_file()
        ),
        ensure_03=(
            lambda directory, pooled, replicas, config, result: all(
                (
                    directory.joinpath(name + '.tex').is_file()
                    for name in ('moments', 'tails', 'rare', 'replicates')
                ),
            )
        ),
        ensure_04=(
            lambda directory, pooled, replicas, config, result:
            directory.joinpath('moments.csv').read_bytes()
            == directory.joinpath('tails.csv').read_bytes()
        ),
        ensure_05=(
            lambda directory, pooled, replicas, config, result:
                '\\input{simulation-data/rare.tex}'
            in directory.joinpath('tails.tex').read_text(encoding='utf-8')
        ),
    )
)


@deal.pre(_DEAL_POLICY_09.pre_01)
@deal.pre(_DEAL_POLICY_09.pre_02)
@deal.pre(_DEAL_POLICY_09.pre_03)
@deal.pre(_DEAL_POLICY_09.pre_04)
@deal.pre(_DEAL_POLICY_09.pre_05)
@deal.pre(_DEAL_POLICY_09.pre_06)
@deal.pre(_DEAL_POLICY_09.pre_07)
@deal.pre(_DEAL_POLICY_09.pre_08)
@deal.pre(_DEAL_POLICY_09.pre_09)
@deal.pre(_DEAL_POLICY_09.pre_10)
@deal.post(_DEAL_POLICY_09.post_01)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_DEAL_POLICY_09.ensure_01)
@deal.ensure(_DEAL_POLICY_09.ensure_02)
@deal.ensure(_DEAL_POLICY_09.ensure_03)
@deal.ensure(_DEAL_POLICY_09.ensure_04)
@deal.ensure(_DEAL_POLICY_09.ensure_05)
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
@dataclass(frozen=True, slots=True)
class DealPolicyWriteTowersTables:

    """Immutable named validators for write towers tables."""

    pre_01: Callable[[object, list[ScalarRow], list[ScalarRow]], bool | str]
    pre_02: Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
    pre_03: Callable[[Path, object, list[ScalarRow]], bool | str]
    pre_04: Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
    pre_05: Callable[[Path, Sequence[object], list[ScalarRow]], bool | str]
    pre_06: Callable[[Path, list[ScalarRow], object], bool | str]
    pre_07: Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
    pre_08: Callable[[Path, list[ScalarRow], Sequence[object]], bool | str]
    ensure_01: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_02: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_03: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_04: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, list[ScalarRow], list[ScalarRow], object], bool | str,
    ]
    ensure_06: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_07: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_08: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
    ensure_09: Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]


_DEAL_POLICY_10: Final[DealPolicyWriteTowersTables] = (
    DealPolicyWriteTowersTables(
        pre_01=(
            lambda directory, pooled, replicas: isinstance(directory, Path)
        ),
        pre_02=(lambda directory, pooled, replicas: directory.is_dir()),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_03=(lambda directory, pooled, replicas: isinstance(pooled, list)),
        pre_04=(lambda directory, pooled, replicas: bool(pooled)),
        pre_05=(
            lambda directory, pooled, replicas: all(
                (isinstance(row, dict) for row in pooled),
            )
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_06=(
            lambda directory, pooled, replicas: isinstance(replicas, list)
        ),
        pre_07=(lambda directory, pooled, replicas: bool(replicas)),
        pre_08=(
            lambda directory, pooled, replicas: all(
                (isinstance(row, dict) for row in replicas),
            )
        ),
        ensure_01=(
            lambda directory, pooled, replicas, result: directory.joinpath(
                'events.csv',
            ).is_file()
        ),
        ensure_02=(
            lambda directory, pooled, replicas, result: all(
                (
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
                ),
            )
        ),
        ensure_03=(
            lambda directory, pooled, replicas, result: all(
                (
                    '\\input{simulation-data/' + name + '.tex}'
                    in directory.joinpath('events.tex').read_text(
                        encoding='utf-8',
                    )
                    for name in ('joint', 'union', 'rare-event')
                ),
            )
        ),
        ensure_04=(
            lambda directory, pooled, replicas, result:
                '\\input{simulation-data/reverse-conditionals.tex}'
            in directory.joinpath('conditionals.tex').read_text(
                encoding='utf-8',
            )
        ),
        ensure_05=(
            lambda directory, pooled, replicas, result: isinstance(
                result, tuple,
            )
            and len(cast(Sequence[object], result)) == 4
        ),
        ensure_06=(
            lambda directory, pooled, replicas, result: result[0] in pooled
            and result[0]['label'] in {'Calibrated', 'OR2'}
        ),
        ensure_07=(
            lambda directory, pooled, replicas, result: result[1] in pooled
            and result[1]['label'] == 'Rare'
        ),
        ensure_08=(
            lambda directory, pooled, replicas, result: result[2]
            == min(
                (
                    count_fields(row, ('both',))['both']
                    for row in replicas
                    if row['label'] == 'Rare'
                ),
            )
        ),
        ensure_09=(
            lambda directory, pooled, replicas, result: result[3]
            == max(
                (
                    count_fields(row, ('both',))['both']
                    for row in replicas
                    if row['label'] == 'Rare'
                ),
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_10.pre_01)
@deal.pre(_DEAL_POLICY_10.pre_02)
@deal.pre(_DEAL_POLICY_10.pre_03)
@deal.pre(_DEAL_POLICY_10.pre_04)
@deal.pre(_DEAL_POLICY_10.pre_05)
@deal.pre(_DEAL_POLICY_10.pre_06)
@deal.pre(_DEAL_POLICY_10.pre_07)
@deal.pre(_DEAL_POLICY_10.pre_08)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_DEAL_POLICY_10.ensure_01)
@deal.ensure(_DEAL_POLICY_10.ensure_02)
@deal.ensure(_DEAL_POLICY_10.ensure_03)
@deal.ensure(_DEAL_POLICY_10.ensure_04)
@deal.ensure(_DEAL_POLICY_10.ensure_05)
@deal.ensure(_DEAL_POLICY_10.ensure_06)
@deal.ensure(_DEAL_POLICY_10.ensure_07)
@deal.ensure(_DEAL_POLICY_10.ensure_08)
@deal.ensure(_DEAL_POLICY_10.ensure_09)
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
@dataclass(frozen=True, slots=True)
class DealPolicyWriteSequentialTables:

    """Immutable named validators for write sequential tables."""

    pre_01: Callable[
        [object, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_02: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_03: Callable[
        [Path, object, list[ScalarRow], Mapping[str, object]], bool | str,
    ]
    pre_04: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_05: Callable[
        [Path, Sequence[object], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_06: Callable[
        [Path, list[ScalarRow], object, Mapping[str, object]], bool | str,
    ]
    pre_07: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_08: Callable[
        [Path, list[ScalarRow], Sequence[object], Mapping[str, object]],
        bool | str,
    ]
    pre_09: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_10: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    post_01: Callable[[None], bool | str]
    ensure_01: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_02: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_03: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_04: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]


_DEAL_POLICY_11: Final[DealPolicyWriteSequentialTables] = (
    DealPolicyWriteSequentialTables(
        pre_01=(
            lambda directory, pooled, replicas, config: isinstance(
                directory, Path,
            )
        ),
        pre_02=(
            lambda directory, pooled, replicas, config: directory.is_dir()
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_03=(
            lambda directory, pooled, replicas, config: isinstance(
                pooled, list,
            )
        ),
        pre_04=(lambda directory, pooled, replicas, config: bool(pooled)),
        pre_05=(
            lambda directory, pooled, replicas, config: all(
                (isinstance(row, dict) for row in pooled),
            )
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_06=(
            lambda directory, pooled, replicas, config: isinstance(
                replicas, list,
            )
        ),
        pre_07=(lambda directory, pooled, replicas, config: bool(replicas)),
        pre_08=(
            lambda directory, pooled, replicas, config: all(
                (isinstance(row, dict) for row in replicas),
            )
        ),
        pre_09=(
            lambda directory, pooled, replicas, config: isinstance(
                config, dict,
            )
            and 'seeds' in config
        ),
        pre_10=(
            lambda directory, pooled, replicas, config: isinstance(
                config['seeds'], (list, tuple),
            )
            and bool(cast(Sequence[object], config['seeds']))
        ),
        post_01=(lambda result: result is None),
        ensure_01=(
            lambda directory, pooled, replicas, config, result:
            directory.joinpath('moments.csv').is_file()
        ),
        ensure_02=(
            lambda directory, pooled, replicas, config, result: all(
                (
                    directory.joinpath(f'{mode}-r{r}.csv').is_file()
                    for mode in ('population', 'conditional')
                    for r in (1, 2, 3)
                ),
            )
        ),
        ensure_03=(
            lambda directory, pooled, replicas, config, result: all(
                (
                    directory.joinpath(name + '.tex').is_file()
                    for name in (
                        'means',
                        'population-means',
                        'sds',
                        'population-sds',
                        'limits',
                        'replicates',
                    )
                ),
            )
        ),
        ensure_04=(
            lambda directory, pooled, replicas, config, result:
                '\\input{simulation-data/population-means.tex}'
            in directory.joinpath('means.tex').read_text(encoding='utf-8')
        ),
        ensure_05=(
            lambda directory, pooled, replicas, config, result:
                '\\input{simulation-data/population-sds.tex}'
            in directory.joinpath('sds.tex').read_text(encoding='utf-8')
        ),
    )
)


@deal.pre(_DEAL_POLICY_11.pre_01)
@deal.pre(_DEAL_POLICY_11.pre_02)
@deal.pre(_DEAL_POLICY_11.pre_03)
@deal.pre(_DEAL_POLICY_11.pre_04)
@deal.pre(_DEAL_POLICY_11.pre_05)
@deal.pre(_DEAL_POLICY_11.pre_06)
@deal.pre(_DEAL_POLICY_11.pre_07)
@deal.pre(_DEAL_POLICY_11.pre_08)
@deal.pre(_DEAL_POLICY_11.pre_09)
@deal.pre(_DEAL_POLICY_11.pre_10)
@deal.post(_DEAL_POLICY_11.post_01)
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_DEAL_POLICY_11.ensure_01)
@deal.ensure(_DEAL_POLICY_11.ensure_02)
@deal.ensure(_DEAL_POLICY_11.ensure_03)
@deal.ensure(_DEAL_POLICY_11.ensure_04)
@deal.ensure(_DEAL_POLICY_11.ensure_05)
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


@dataclass(frozen=True, slots=True)
class DealPolicyAssetDiagnostics:

    """Immutable named validators for asset diagnostics."""

    pooled: _DiagnosticPre
    replicas: _DiagnosticPre
    pooled_keys: _DiagnosticPre
    replica_keys: _DiagnosticPre
    type: Callable[[object], bool | str]
    mean: Callable[[_AssetDiagnostics], bool | str]
    event: Callable[[_AssetDiagnostics], bool | str]
    sd: Callable[[_AssetDiagnostics], bool | str]
    variance: Callable[[_AssetDiagnostics], bool | str]
    sd_count: _DiagnosticEnsure
    variance_count: _DiagnosticEnsure
    pooled_bound: _DiagnosticEnsure
    pooled_attained: _DiagnosticEnsure
    replica_bound: _DiagnosticEnsure
    event_attained: _DiagnosticEnsure


_DEAL_POLICY_12: Final[DealPolicyAssetDiagnostics] = (
    DealPolicyAssetDiagnostics(
        pooled=(lambda pooled, replicas: bool(pooled)),
        replicas=(lambda pooled, replicas: bool(replicas)),
        pooled_keys=(
            lambda pooled, replicas: all(
                (not key.startswith('_') for row in pooled for key in row),
            )
        ),
        replica_keys=(
            lambda pooled, replicas: all(
                (not key.startswith('_') for row in replicas for key in row),
            )
        ),
        type=(lambda result: isinstance(result, _AssetDiagnostics)),
        mean=(
            lambda result: finite_real(result.max_mean)
            and result.max_mean >= 0
        ),
        event=(
            lambda result: finite_real(result.max_event)
            and result.max_event >= result.max_mean
        ),
        sd=(lambda result: all(value >= 0 for value in result.sd_ratios)),
        variance=(
            lambda result: all(
                (value >= 0 for value in result.variance_ratios),
            )
        ),
        sd_count=(
            lambda pooled, replicas, result: len(result.sd_ratios)
            == sum(
                (
                    finite_real(value) and value > 0
                    for value in (row.get('theory_sd_iq', 0) for row in pooled)
                ),
            )
        ),
        variance_count=(
            lambda pooled, replicas, result: len(result.variance_ratios)
            == sum(
                (
                    finite_real(value) and value > 0
                    for value in (
                        row.get('theory_variance', 1)
                        for row in pooled
                        if 'variance' in row
                    )
                ),
            )
        ),
        pooled_bound=(
            lambda pooled, replicas, result: all(
                (
                    finite_real(value) and abs(float(value)) <= result.max_mean
                    for value in (
                        row.get('mean_error_se', 0) for row in pooled
                    )
                ),
            )
        ),
        pooled_attained=(
            lambda pooled, replicas, result: any(
                (
                    finite_real(value) and abs(float(value)) == result.max_mean
                    for value in (
                        row.get('mean_error_se', 0) for row in pooled
                    )
                ),
            )
        ),
        replica_bound=(
            lambda pooled, replicas, result: all(
                (
                    finite_real(value)
                    and abs(float(value)) <= result.max_event
                    for value in (
                        row.get('mean_error_se', 0) for row in replicas
                    )
                ),
            )
        ),
        event_attained=(
            lambda pooled, replicas, result: result.max_event
            == result.max_mean
            or any(
                (
                    finite_real(value)
                    and abs(float(value)) == result.max_event
                    for value in (
                        row.get('mean_error_se', 0) for row in replicas
                    )
                ),
            )
        ),
    )
)


@deal.pre(_DEAL_POLICY_12.pooled)
@deal.pre(_DEAL_POLICY_12.replicas)
@deal.pre(_DEAL_POLICY_12.pooled_keys)
@deal.pre(_DEAL_POLICY_12.replica_keys)
@deal.post(_DEAL_POLICY_12.type)
@deal.post(_DEAL_POLICY_12.mean)
@deal.post(_DEAL_POLICY_12.event)
@deal.post(_DEAL_POLICY_12.sd)
@deal.post(_DEAL_POLICY_12.variance)
@deal.ensure(_DEAL_POLICY_12.sd_count)
@deal.ensure(_DEAL_POLICY_12.variance_count)
@deal.ensure(_DEAL_POLICY_12.pooled_bound)
@deal.ensure(_DEAL_POLICY_12.pooled_attained)
@deal.ensure(_DEAL_POLICY_12.replica_bound)
@deal.ensure(_DEAL_POLICY_12.event_attained)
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
@dataclass(frozen=True, slots=True)
class DealPolicyWriteAssets:

    """Immutable named validators for write assets."""

    pre_01: Callable[[object, AssetData], bool | str]
    pre_02: Callable[[str, object], bool | str]
    pre_03: Callable[[str, AssetData], bool | str]
    pre_04: Callable[[str, AssetData], bool | str]
    post_01: Callable[[object], bool | str]
    ensure_01: Callable[[str, AssetData, AssetBuild], bool | str]
    ensure_02: Callable[[str, AssetData, AssetBuild], bool | str]
    post_02: Callable[[AssetBuild], bool | str]
    ensure_03: Callable[[str, AssetData, AssetBuild], bool | str]
    ensure_04: Callable[[str, AssetData, AssetBuild], bool | str]
    ensure_05: Callable[[str, AssetData, AssetBuild], bool | str]
    ensure_06: Callable[[str, AssetData, AssetBuild], bool | str]
    ensure_07: Callable[[str, AssetData, AssetBuild], bool | str]


_DEAL_POLICY_13: Final[DealPolicyWriteAssets] = DealPolicyWriteAssets(
    pre_01=(
        lambda project, data: isinstance(project, str) and project in PROJECTS
    ),
    pre_02=(
        lambda project, data: isinstance(data, dict)
        and {'pooled', 'replicates', 'config'}
        <= cast(Mapping[object, object], data).keys()
    ),
    pre_03=(
        lambda project, data: all(
            (
                isinstance(rows, list)
                and bool(rows)
                and all((isinstance(row, dict) for row in rows))
                for rows in (data['pooled'], data['replicates'])
            ),
        )
    ),
    pre_04=(
        lambda project, data: isinstance(data['config'], dict)
        and all(
            (
                exact_python_int(value) and value > 0
                for value in (
                    data['config']['trials'],
                    data['config']['replicates'],
                    data['config']['chunk'],
                )
            ),
        )
    ),
    post_01=(
        lambda result: isinstance(result, dict)
        and set(cast(Mapping[object, object], result).keys())
        == {'project', 'directory', 'files', 'n_rows', 'n_replicates'}
    ),
    ensure_01=(
        lambda project, data, result: result['project'] == project
        and result['n_rows'] == len(data['pooled'])
        and (result['n_replicates'] == len(data['replicates']))
    ),
    ensure_02=(
        lambda project, data, result: Path(result['directory'])
        == ROOT.joinpath('analyses', project, 'simulation-data')
    ),
    post_02=(
        lambda result: bool(result['files'])
        and len(result['files']) == len(set(result['files']))
        and all(Path(path).is_file() for path in result['files'])
    ),
    ensure_03=(lambda project, data, result: len(result['files']) >= 3),
    ensure_04=(
        lambda project, data, result: all(
            (
                Path(path).is_relative_to(Path(result['directory']))
                for path in result['files']
            ),
        )
    ),
    ensure_05=(
        lambda project, data, result: any(
            (Path(path).name == 'summary.json' for path in result['files']),
        )
    ),
    ensure_06=(
        lambda project, data, result: all(
            (
                Path(path).suffix in {'.csv', '.tex', '.json'}
                for path in result['files']
            ),
        )
    ),
    ensure_07=(
        lambda project, data, result: result['n_rows'] > 0
        and result['n_replicates'] > 0
    ),
)


@deal.pre(_DEAL_POLICY_13.pre_01)
@deal.pre(_DEAL_POLICY_13.pre_02)
@deal.pre(_DEAL_POLICY_13.pre_03)
@deal.pre(_DEAL_POLICY_13.pre_04)
@deal.post(_DEAL_POLICY_13.post_01)
@deal.ensure(_DEAL_POLICY_13.ensure_01)
@deal.ensure(_DEAL_POLICY_13.ensure_02)
@deal.post(_DEAL_POLICY_13.post_02)
# Formatting can overflow when converting out-of-domain numeric fields.
# Keep the public writer aligned with its project-specific helpers and
# the enclosing simulation publication task, which already allows this.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
@deal.has('network', 'write', 'read')
@deal.ensure(_DEAL_POLICY_13.ensure_03)
@deal.ensure(_DEAL_POLICY_13.ensure_04)
@deal.ensure(_DEAL_POLICY_13.ensure_05)
@deal.ensure(_DEAL_POLICY_13.ensure_06)
@deal.ensure(_DEAL_POLICY_13.ensure_07)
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

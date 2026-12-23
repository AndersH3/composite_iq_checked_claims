"""Canonical scalar formatting and exact CSV/TeX table writers.

Preserve every numerical value and the original output schemas and
publication boundaries. No simulation or nested Dask compute occurs here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, NotRequired, TypedDict, cast

import deal

from library.python.numeric import exact_python_int, finite_real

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


class _R75BoundFormatNumberEnsure(TypedDict):
    """Exact bound ensure argument record for format_number."""

    value: int | float | None
    digits: int
    result: str


type _FormatNumberValidator1 = Callable[[str], bool | str]
type _FormatNumberValidator2 = Callable[[_R75BoundFormatNumberPre], bool | str]
type _FormatNumberValidator3 = Callable[
    [_R75BoundFormatNumberEnsure],
    bool | str,
]


class DealPolicyFormatNumber(NamedTuple):
    """Check numeric formatting domains and exact TeX representation."""

    nonempty_text: Callable[[object], bool | str] = lambda result: (
        isinstance(result, str) and bool(result)
    )
    no_tex_separators: _FormatNumberValidator1 = lambda result: (
        '\n' not in result and '&' not in result and ('%' not in result)
    )
    no_carriage_return: _FormatNumberValidator1 = lambda result: (
        '\r' not in result
    )
    no_nul: _FormatNumberValidator1 = lambda result: '\x00' not in result
    sentinel_or_math: _FormatNumberValidator1 = lambda result: (
        result == '---' or (result.startswith('$') and result.endswith('$'))
    )
    numeric_value: _FormatNumberValidator2 = lambda _: (
        _['value'] is None
        or (
            isinstance(cast(object, _['value']), (int, float))
            and (not isinstance(_['value'], bool))
        )
    )
    bounded_finite_value: _FormatNumberValidator2 = lambda _: (
        _['value'] is None
        or (_['value'] == _['value'] and abs(_['value']) < 1e300)
    )
    digit_budget: _FormatNumberValidator2 = lambda _: (
        exact_python_int(_['digits']) and 0 <= _['digits'] <= 12
    )
    missing_sentinel: _FormatNumberValidator3 = lambda _: (
        _['value'] is not None or _['result'] == '---'
    )
    math_delimiters: _FormatNumberValidator3 = lambda _: (
        _['value'] is None
        or (_['result'].startswith('$') and _['result'].endswith('$'))
    )
    exact_integer: _FormatNumberValidator3 = lambda _: (
        _['value'] is None
        or not isinstance(_['value'], int)
        or _['result'] == f"${_['value']}$"
    )
    nonzero_display: _FormatNumberValidator3 = lambda _: (
        _['value'] is None or _['value'] == 0 or _['result'] != '$0$'
    )
    ordinary_decimal: _FormatNumberValidator3 = lambda _: (
        _['value'] is None
        or isinstance(_['value'], int)
        or _['value'] == 0.0
        or (abs(_['value']) < 0.001)
        or (abs(_['value']) >= 10000000.0)
        or ('\\times10^{' not in _['result'])
    )


_DEAL_POLICY_03: Final[DealPolicyFormatNumber] = DealPolicyFormatNumber()


# Contract: Before call: if bound args['value'] is not identical to None, then
#   (bound args['value'] is an instance of (int, float); and bound
#   args['value'] is not an instance of bool).
@deal.pre(_DEAL_POLICY_03.numeric_value)
# Contract: Before call: if bound args['value'] is not identical to None, then
#   (bound args['value'] equals bound args['value']; and the absolute value of
#   bound args['value'] is less than 1e+300).
@deal.pre(_DEAL_POLICY_03.bounded_finite_value)
# Contract: Before call: (bound args['digits'] has the exact built-in integer
#   type; and bound args['digits'] lies in [0, 12]).
@deal.pre(_DEAL_POLICY_03.digit_budget)
# Contract: On return: (result is an instance of str; and result is truthy
#   (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_03.nonempty_text)
# Contract: On return: ('\n' does not belong to result; and '&' does not belong
#   to result; and '%' does not belong to result).
@deal.post(_DEAL_POLICY_03.no_tex_separators)
# Contract: Input/output relation: if bound args['value'] is identical to None,
#   then bound args['result'] equals '---'.
@deal.ensure(_DEAL_POLICY_03.missing_sentinel)
# Contract: Input/output relation: if bound args['value'] is not identical to
#   None, then (bound args['result'] starts with '$'; and bound args['result']
#   ends with '$').
@deal.ensure(_DEAL_POLICY_03.math_delimiters)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: On return: '\r' does not belong to result.
@deal.post(_DEAL_POLICY_03.no_carriage_return)
# Contract: On return: '\x00' does not belong to result.
@deal.post(_DEAL_POLICY_03.no_nul)
# Contract: On return: if result differs from '---', then (result starts with
#   '$'; and result ends with '$').
@deal.post(_DEAL_POLICY_03.sentinel_or_math)
# Contract: Input/output relation: if bound args['value'] is not identical to
#   None, then bound args['value'] is not an instance of int or bound
#   args['result'] equals f"${bound args['value']}$".
@deal.ensure(_DEAL_POLICY_03.exact_integer)
# Contract: Input/output relation: if bound args['value'] is not identical to
#   None, then bound args['value'] equals 0 or bound args['result'] differs
#   from '$0$'.
@deal.ensure(_DEAL_POLICY_03.nonzero_display)
# Contract: Input/output relation: if bound args['value'] is not identical to
#   None, then bound args['value'] is an instance of int or bound args['value']
#   equals 0.0 or the absolute value of bound args['value'] is less than 0.001
#   or the absolute value of bound args['value'] is at least 10000000.0 or
#   '\\times10^{' does not belong to bound args['result'].
@deal.ensure(_DEAL_POLICY_03.ordinary_decimal)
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = (
    Callable[[Path, Sequence[Mapping[str, object]]], bool | str]
)
type _PolicyValidator2 = (
    Callable[
        [Path, Sequence[Mapping[str, object]], None], bool | str,
    ]
)


# Typed predicates for write_csv: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyWriteCsv(NamedTuple):
    """Immutable named validators for write csv."""

    pre_01: Callable[[object, Sequence[Mapping[str, object]]], bool | str] = (
        lambda path, rows: isinstance(path, Path) and path.suffix == '.csv'
    )
    post_01: Callable[[None], bool | str] = lambda result: result is None
    ensure_01: _PolicyValidator2 = lambda path, rows, result: (
        path.is_file() and path.stat().st_size > 0
    )
    pre_05: _PolicyValidator1 = lambda path, rows: path.parent.is_dir()
    pre_06: _PolicyValidator1 = lambda path, rows: not path.is_dir()
    ensure_02: _PolicyValidator2 = lambda path, rows, result: path.read_text(
        encoding='utf-8',
    ).endswith(
        '\n',
    )
    ensure_03: _PolicyValidator2 = lambda path, rows, result: (
        path.read_text(encoding='utf-8').count('\n') >= len(rows) + 1
    )
    ensure_04: _PolicyValidator2 = lambda path, rows, result: (
        len(
            list(
                csv.DictReader(
                    path.read_text(encoding='utf-8').splitlines(keepends=True),
                ),
            ),
        )
        == len(rows)
    )
    ensure_05: _PolicyValidator2 = lambda path, rows, result: (
        next(
            csv.reader(
                path.read_text(encoding='utf-8').splitlines(keepends=True),
            ),
        )
        == list(rows[0])
    )


_DEAL_POLICY_04: Final[DealPolicyWriteCsv] = DealPolicyWriteCsv()


@dataclass(frozen=True, slots=True)
class DealPolicyWriteCsvCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_02: _PolicyValidator1
    pre_03: _PolicyValidator1
    pre_04: _PolicyValidator1
    pre_07: _PolicyValidator1


_DEAL_POLICY_04_COLLECTION: Final[DealPolicyWriteCsvCollectionChecks] = (
    DealPolicyWriteCsvCollectionChecks(
        pre_02=(
            lambda path, rows: (
                isinstance(rows, list)
                and bool(rows)
                and all(isinstance(row, dict) and bool(row) for row in rows)
            )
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
            lambda path, rows: all(
                row.keys() == rows[0].keys() for row in rows
            )
        ),
        pre_07=(
            lambda path, rows: all(
                ('\x00' not in key for row in rows for key in row),
            )
        ),
    )
)


# Contract: Before call: (path is an instance of Path; and path.suffix equals
#   '.csv').
@deal.pre(_DEAL_POLICY_04.pre_01)
# Contract: Before call: (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero); and for every row in rows, (row is an instance of
#   dict; and row is truthy (nonempty or nonzero))).
@deal.pre(_DEAL_POLICY_04_COLLECTION.pre_02)
# Contract: Before call: for every row in rows, then key in row, (key is an
#   instance of str; and key is truthy).
@deal.pre(_DEAL_POLICY_04_COLLECTION.pre_03)
# Contract: Before call: for every row in rows, the keys of row equals the keys
#   of rows[0].
@deal.pre(_DEAL_POLICY_04_COLLECTION.pre_04)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_04.post_01)
# Contract: Input/output relation: (path is an existing file; and
#   path.stat().st_size is greater than 0).
@deal.ensure(_DEAL_POLICY_04.ensure_01)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, csv.Error.
@deal.raises(OSError, ValueError, TypeError, csv.Error)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Before call: path.parent is an existing directory.
@deal.pre(_DEAL_POLICY_04.pre_05)
# Contract: Before call: it is not the case that path is an existing directory.
@deal.pre(_DEAL_POLICY_04.pre_06)
# Contract: Before call: for every row in rows, then key in row, '\x00' does
#   not belong to key.
@deal.pre(_DEAL_POLICY_04_COLLECTION.pre_07)
# Contract: Input/output relation: path.read_text(encoding='utf-8') ends with
#   '\n'.
@deal.ensure(_DEAL_POLICY_04.ensure_02)
# Contract: Input/output relation: path.read_text(encoding='utf-8').count('\n')
#   is at least len(rows) + 1.
@deal.ensure(_DEAL_POLICY_04.ensure_03)
# Contract: Input/output relation: the number of items in list(csv.DictReader(p
#   ath.read_text(encoding='utf-8').splitlines(keepends=True))) equals the
#   number of items in rows.
@deal.ensure(_DEAL_POLICY_04.ensure_04)
# Contract: Input/output relation: next(csv.reader(path.read_text(encoding='utf
#   -8').splitlines(keepends=True))) equals list(rows[0]).
@deal.ensure(_DEAL_POLICY_04.ensure_05)
def write_csv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    """Delegate quoting, column order and missing-cell serialization to csv."""
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator3 = (
    Callable[
        [Path, list[str], list[list[str]], str, None], bool | str,
    ]
)


# Typed predicates for write_table: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyWriteTable(NamedTuple):
    """Immutable named validators for write table."""

    pre_01: Callable[[object, list[str], list[list[str]], str], bool | str] = (
        lambda path, headers, rows, title: (
            isinstance(path, Path) and path.suffix == '.tex'
        )
    )
    pre_05: Callable[
        [Path, list[str], list[list[str]], object], bool | str,
    ] = lambda path, headers, rows, title: (
        isinstance(title, str) and bool(title) and ('\n' not in title)
    )
    ensure_01: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        path.is_file()
        and path.read_text(encoding='utf-8').count('\\toprule') == 1
        and (path.read_text(encoding='utf-8').count('\\bottomrule') == 1)
    )
    ensure_02: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        '\\begin{longtable}' in path.read_text(encoding='utf-8')
    )
    ensure_03: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        '\\end{longtable}' in path.read_text(encoding='utf-8')
    )
    ensure_04: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        path.read_text(
            encoding='utf-8',
        ).count('\\midrule')
        >= 2
    )
    ensure_05: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        path.read_text(
            encoding='utf-8',
        ).count('\\endfirsthead')
        == 1
    )
    ensure_06: _PolicyValidator3 = lambda path, headers, rows, title, result: (
        path.read_text(
            encoding='utf-8',
        ).count('\\endhead')
        == 1
    )


_DEAL_POLICY_05: Final[DealPolicyWriteTable] = DealPolicyWriteTable()


@dataclass(frozen=True, slots=True)
class DealPolicyWriteTableCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_02: Callable[[Path, object, list[list[str]], str], bool | str]
    pre_03: Callable[[Path, list[str], object, str], bool | str]
    pre_04: Callable[
        [Path, list[str], Sequence[Sequence[object]], str],
        bool | str,
    ]
    ensure_07: _PolicyValidator3


_DEAL_POLICY_05_COLLECTION: Final[DealPolicyWriteTableCollectionChecks] = (
    DealPolicyWriteTableCollectionChecks(
        pre_02=(
            lambda path, headers, rows, title: (
                isinstance(headers, list)
                and bool(cast(Sequence[object], headers))
                and all(
                    (
                        isinstance(value, str) and value
                        for value in cast(Sequence[object], headers)
                    ),
                )
            )
        ),
        pre_03=(
            lambda path, headers, rows, title: (
                isinstance(rows, list)
                and bool(cast(Sequence[object], rows))
                and all(
                    (
                        isinstance(row, list)
                        and len(cast(Sequence[object], row)) == len(headers)
                        for row in cast(Sequence[object], rows)
                    ),
                )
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
        ensure_07=(
            lambda path, headers, rows, title, result: all(
                (
                    header in path.read_text(encoding='utf-8')
                    for header in headers
                ),
            )
        ),
    )
)


# Contract: Before call: (path is an instance of Path; and path.suffix equals
#   '.tex').
@deal.pre(_DEAL_POLICY_05.pre_01)
# Contract: Before call: (headers is an instance of list; and headers is truthy
#   (nonempty or nonzero); and for every value in headers, (value is an
#   instance of str; and value is truthy)).
@deal.pre(_DEAL_POLICY_05_COLLECTION.pre_02)
# Contract: Before call: (rows is an instance of list; and rows is truthy
#   (nonempty or nonzero); and for every row in rows, (row is an instance of
#   list; and the number of items in row equals the number of items in
#   headers)).
@deal.pre(_DEAL_POLICY_05_COLLECTION.pre_03)
# Contract: Before call: for every row in rows, then value in row, (value is an
#   instance of str; and '\n' does not belong to value).
@deal.pre(_DEAL_POLICY_05_COLLECTION.pre_04)
# Contract: Before call: (title is an instance of str; and title is truthy
#   (nonempty or nonzero); and '\n' does not belong to title).
@deal.pre(_DEAL_POLICY_05.pre_05)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_04.post_01)
# Contract: Input/output relation: (path is an existing file; and
#   path.read_text(encoding='utf-8').count('\\toprule') equals 1; and
#   path.read_text(encoding='utf-8').count('\\bottomrule') equals 1).
@deal.ensure(_DEAL_POLICY_05.ensure_01)
# Contract: Permit only these exception types to escape: OSError.
@deal.raises(OSError)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Input/output relation: '\\begin{longtable}' belongs to
#   path.read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_05.ensure_02)
# Contract: Input/output relation: '\\end{longtable}' belongs to
#   path.read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_05.ensure_03)
# Contract: Input/output relation:
#   path.read_text(encoding='utf-8').count('\\midrule') is at least 2.
@deal.ensure(_DEAL_POLICY_05.ensure_04)
# Contract: Input/output relation:
#   path.read_text(encoding='utf-8').count('\\endfirsthead') equals 1.
@deal.ensure(_DEAL_POLICY_05.ensure_05)
# Contract: Input/output relation:
#   path.read_text(encoding='utf-8').count('\\endhead') equals 1.
@deal.ensure(_DEAL_POLICY_05.ensure_06)
# Contract: Input/output relation: for every header in headers, header belongs
#   to path.read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_05_COLLECTION.ensure_07)
def write_table(
    path: Path, headers: list[str], rows: list[list[str]], title: str,
) -> None:
    """Write a complete, page-breakable booktabs table with repeated headings.

    Headers and titles are maintained TeX source. Data cells are preformatted
    finite numbers or the short maintained case labels, never arbitrary user
    prose. Longtable keeps the full data visible if a table crosses a page.
    Explicit endline comments terminate standalone head/foot controls.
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
        + '\\midrule\n\\endfirsthead%\n'
        + heading
        + '\\midrule\n\\endhead%\n'
        + '\\bottomrule\n\\endfoot%\n'
        + ''.join(' & '.join(row) + r' \\' + '\n' for row in rows)
        + '\\end{longtable}\n\\endgroup\n'
    )
    path.write_text(content, encoding='utf-8')


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator4 = Callable[[Sequence[Mapping[str, object]]], bool | str]
type ObjectValidator = Callable[[object], bool | str]
type _PolicyValidator6 = (
    Callable[
        [Sequence[Mapping[str, object]], list[dict[str, ScalarCell]]],
        bool | str,
    ]
)


# The JSON record keeps private metadata and nested structures. CSV inputs
# are a separate projection, preserving scalar values and insertion order.
# Typed predicates for public_scalar_rows: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyPublicScalarRows(NamedTuple):
    """Immutable named validators for public scalar rows."""

    pre_01: _PolicyValidator4 = lambda rows: isinstance(rows, list)
    # Runtime return-class validation must be able to inspect an arbitrary

    # object.
    post_01: ObjectValidator = lambda result: isinstance(result, list)
    ensure_01: _PolicyValidator6 = lambda rows, result: (
        len(result) == len(rows)
    )
    ensure_05: _PolicyValidator6 = lambda rows, result: result is not rows


_DEAL_POLICY_06: Final[DealPolicyPublicScalarRows] = (
    DealPolicyPublicScalarRows()
)


@dataclass(frozen=True, slots=True)
class DealPolicyPublicScalarRowsContainerAndCellDomain:
    """Typed container and cell domain predicates."""

    pre_02: _PolicyValidator4
    pre_03: _PolicyValidator4
    post_02: Callable[[Sequence[object]], bool | str]
    post_03: Callable[[list[dict[str, ScalarCell]]], bool | str]
    post_04: _PolicyValidator4


_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN: Final[
    DealPolicyPublicScalarRowsContainerAndCellDomain
] = DealPolicyPublicScalarRowsContainerAndCellDomain(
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
    post_02=(lambda result: all(isinstance(row, dict) for row in result)),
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
)


@dataclass(frozen=True, slots=True)
class DealPolicyPublicScalarRowsProjectionAndFrame:
    """Typed projection and frame predicates."""

    ensure_02: _PolicyValidator6
    ensure_03: _PolicyValidator6
    ensure_04: _PolicyValidator6
    ensure_06: _PolicyValidator6


_DEAL_POLICY_06_PROJECTION_AND_FRAME: Final[
    DealPolicyPublicScalarRowsProjectionAndFrame
] = DealPolicyPublicScalarRowsProjectionAndFrame(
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
                    value is None or isinstance(value, (str, int, float, bool))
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
    ensure_06=(
        lambda rows, result: all(
            (row is not rows[index] for index, row in enumerate(result)),
        )
    ),
)


# Contract: Before call: rows is an instance of list.
@deal.pre(_DEAL_POLICY_06.pre_01)
# Contract: Before call: for every row in rows, row is an instance of dict.
@deal.pre(_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN.pre_02)
# Contract: Before call: for every row in rows, then key in row, key is an
#   instance of str.
@deal.pre(_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN.pre_03)
# Contract: On return: result is an instance of list.
@deal.post(_DEAL_POLICY_06.post_01)
# Contract: Input/output relation: the number of items in result equals the
#   number of items in rows.
@deal.ensure(_DEAL_POLICY_06.ensure_01)
# Contract: On return: for every row in result, row is an instance of dict.
@deal.post(_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN.post_02)
# Contract: On return: for every row in result, then key in row, it is not the
#   case that key starts with '_'.
@deal.post(_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN.post_03)
# Contract: On return: for every row in result, then value in the values of
#   row, if value is not identical to None, then value is an instance of (str,
#   int, float, bool).
@deal.post(_DEAL_POLICY_06_CONTAINER_AND_CELL_DOMAIN.post_04)
# Contract: Input/output relation: for every (index, row) in enumerate(result),
#   then (key, value) in the key/value pairs of row, (key belongs to
#   rows[index]; and value is identical to rows[index][key]).
@deal.ensure(_DEAL_POLICY_06_PROJECTION_AND_FRAME.ensure_02)
# Contract: Input/output relation: for every (index, row) in enumerate(rows),
#   then (key, value) in the key/value pairs of row satisfying (it is not the
#   case that key starts with '_'; and if value is not identical to None, then
#   value is an instance of (str, int, float, bool)), key belongs to
#   result[index].
@deal.ensure(_DEAL_POLICY_06_PROJECTION_AND_FRAME.ensure_03)
# Contract: Input/output relation: for every (index, row) in enumerate(result),
#   list(row) equals [key for key in rows[index] if key in row].
@deal.ensure(_DEAL_POLICY_06_PROJECTION_AND_FRAME.ensure_04)
# Contract: Input/output relation: result is not identical to rows.
@deal.ensure(_DEAL_POLICY_06.ensure_05)
# Contract: Input/output relation: for every (index, row) in enumerate(result),
#   row is not identical to rows[index].
@deal.ensure(_DEAL_POLICY_06_PROJECTION_AND_FRAME.ensure_06)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Allow only these declared Deal effects: network.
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


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = (
    Callable[[Mapping[str, object], tuple[str, ...]], bool | str]
)
type _PolicyValidator8 = (
    Callable[
        [Mapping[str, object], tuple[str, ...], dict[str, int | float]],
        bool | str,
    ]
)


# Select numeric report fields without parsing strings, rounding counts, or
# losing their association with the requested column names. This is a
# formatting boundary, not a new estimator.
# Typed predicates for numeric_fields: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyNumericFields(NamedTuple):
    """Immutable named validators for numeric fields."""

    pre_01: _PolicyValidator7 = lambda row, keys: isinstance(row, dict)
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_02: Callable[[Mapping[str, object], object], bool | str] = (
        lambda row, keys: isinstance(keys, tuple)
    )
    pre_03: _PolicyValidator7 = lambda row, keys: bool(keys)
    pre_06: _PolicyValidator7 = lambda row, keys: len(set(keys)) == len(keys)
    # Runtime return-class validation must be able to inspect an arbitrary

    # object.
    post_01: ObjectValidator = lambda result: isinstance(result, dict)
    ensure_01: _PolicyValidator8 = lambda row, keys, result: (
        tuple(result) == keys
    )
    ensure_02: _PolicyValidator8 = lambda row, keys, result: result is not row


_DEAL_POLICY_07: Final[DealPolicyNumericFields] = DealPolicyNumericFields()


@dataclass(frozen=True, slots=True)
class DealPolicyNumericFieldsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_04: Callable[[Mapping[str, object], Sequence[object]], bool | str]
    pre_05: _PolicyValidator7
    pre_07: _PolicyValidator7
    pre_08: _PolicyValidator7
    pre_09: _PolicyValidator7
    ensure_03: _PolicyValidator8


_DEAL_POLICY_07_COLLECTION: Final[DealPolicyNumericFieldsCollectionChecks] = (
    DealPolicyNumericFieldsCollectionChecks(
        pre_04=(lambda row, keys: all(isinstance(key, str) for key in keys)),
        pre_05=(lambda row, keys: all(bool(key) for key in keys)),
        pre_07=(
            lambda row, keys: all(not key.startswith('_') for key in keys)
        ),
        pre_08=(lambda row, keys: all(key in row for key in keys)),
        pre_09=(lambda row, keys: all(finite_real(row[key]) for key in keys)),
        ensure_03=(
            lambda row, keys, result: all(
                (result[key] is row[key] for key in keys),
            )
        ),
    )
)


# Contract: Before call: row is an instance of dict.
@deal.pre(_DEAL_POLICY_07.pre_01)
# Contract: Before call: keys is an instance of tuple.
@deal.pre(_DEAL_POLICY_07.pre_02)
# Contract: Before call: keys is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_07.pre_03)
# Contract: Before call: for every key in keys, key is an instance of str.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_04)
# Contract: Before call: for every key in keys, key is truthy (nonempty or
#   nonzero).
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_05)
# Contract: Before call: the number of items in the set of keys equals the
#   number of items in keys.
@deal.pre(_DEAL_POLICY_07.pre_06)
# Contract: Before call: for every key in keys, it is not the case that key
#   starts with '_'.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_07)
# Contract: Before call: for every key in keys, key belongs to row.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_08)
# Contract: Before call: for every key in keys, row[key] is finite and
#   real-valued.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_09)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_07.post_01)
# Contract: Input/output relation: tuple(result) equals keys.
@deal.ensure(_DEAL_POLICY_07.ensure_01)
# Contract: Input/output relation: result is not identical to row.
@deal.ensure(_DEAL_POLICY_07.ensure_02)
# Contract: Input/output relation: for every key in keys, result[key] is
#   identical to row[key].
@deal.ensure(_DEAL_POLICY_07_COLLECTION.ensure_03)
# Contract: Permit only these exception types to escape: KeyError, TypeError,
#   ValueError.
@deal.raises(KeyError, TypeError, ValueError)
# Contract: Allow only these declared Deal effects: network.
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

    pre_02: Callable[[Mapping[str, object], object], bool | str]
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
    # The runtime class check accepts an arbitrary object before any domain
    # check.
    pre_02=(lambda row, keys: isinstance(keys, tuple)),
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


# Contract: Before call: row is an instance of dict.
@deal.pre(_DEAL_POLICY_07.pre_01)
# Contract: Before call: keys is an instance of tuple.
@deal.pre(_DEAL_POLICY_08.pre_02)
# Contract: Before call: keys is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_07.pre_03)
# Contract: Before call: for every key in keys, key is an instance of str.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_04)
# Contract: Before call: for every key in keys, key is truthy (nonempty or
#   nonzero).
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_05)
# Contract: Before call: the number of items in the set of keys equals the
#   number of items in keys.
@deal.pre(_DEAL_POLICY_07.pre_06)
# Contract: Before call: for every key in keys, it is not the case that key
#   starts with '_'.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_07)
# Contract: Before call: for every key in keys, key belongs to row.
@deal.pre(_DEAL_POLICY_07_COLLECTION.pre_08)
# Contract: Before call: for every key in keys, row[key] has the exact built-in
#   integer type.
@deal.pre(_DEAL_POLICY_08.pre_09)
# Contract: Before call: for every value in (row[key] for key in keys), (value
#   has the exact built-in integer type; and value is at least 0).
@deal.pre(_DEAL_POLICY_08.pre_10)
# Contract: Input/output relation: tuple(result) equals keys.
@deal.ensure(_DEAL_POLICY_08.ensure_01)
# Contract: Input/output relation: result is not identical to row.
@deal.ensure(_DEAL_POLICY_08.ensure_02)
# Contract: Input/output relation: for every key in keys, result[key] is
#   identical to row[key].
@deal.ensure(_DEAL_POLICY_08.ensure_03)
# Contract: Permit only these exception types to escape: KeyError, TypeError,
#   ValueError.
@deal.raises(KeyError, TypeError, ValueError)
# Contract: Allow only these declared Deal effects: network.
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
        if not exact_python_int(value):
            raise TypeError(f'Report count {key!r} requires a Python integer')
        if value < 0:
            raise ValueError(f'Report count {key!r} must be nonnegative')
        selected[key] = value
    return selected

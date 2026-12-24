"""Canonical admission and BASIC grid row schema validation.

Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypeGuard, cast

import deal

from library.python.numeric import finite_real

# Explicit module interface for shared, immutable policy and fixture owners.
__all__ = [
    'DealPolicyValidFieldsRows',
    'DealPolicyValidFieldsRowsScalarValues',
    'DealPolicyValidFieldsRowsSchema',
    '_DEAL_POLICY_05',
    'valid_fields_rows',
]

# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator7 = Callable[[object, object, bool], bool | str]


# Typed predicates for valid_fields_rows; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyValidFieldsRows(NamedTuple):
    """Immutable named validators for valid fields rows."""

    post_01: Callable[[object], bool | str] = lambda result: isinstance(
        result, bool,
    )
    ensure_06: _PolicyValidator7 = lambda rows, fields, result: (
        not result or isinstance(fields, (list, tuple))
    )
    ensure_07: _PolicyValidator7 = lambda rows, fields, result: (
        not result or bool(fields)
    )
    ensure_08: _PolicyValidator7 = lambda rows, fields, result: (
        not result or isinstance(rows, (list, tuple))
    )


_DEAL_POLICY_05: Final[DealPolicyValidFieldsRows] = DealPolicyValidFieldsRows()


@dataclass(frozen=True, slots=True)
class DealPolicyValidFieldsRowsSchema:
    """Typed schema predicates."""

    ensure_04: _PolicyValidator7
    ensure_05: _PolicyValidator7
    ensure_11: _PolicyValidator7
    ensure_12: _PolicyValidator7
    ensure_13: _PolicyValidator7
    ensure_14: _PolicyValidator7


_DEAL_POLICY_05_SCHEMA: Final[DealPolicyValidFieldsRowsSchema] = (
    DealPolicyValidFieldsRowsSchema(
        # After each concrete class guard, inspect only the read-only object
        # sequence/mapping interface. Individual cell types still require
        # checks.
        ensure_04=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and all(
                        (
                            isinstance(field, str) and field
                            for field in cast(Sequence[object], fields)
                        ),
                    )
                    and (
                        len(cast(Sequence[object], fields))
                        == len(set(cast(Sequence[object], fields)))
                    )
                )
            )
        ),
        ensure_05=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and set(cast(Mapping[object, object], row))
                            == set(cast(Sequence[object], fields))
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_11=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and len(cast(Mapping[object, object], row))
                            == len(cast(Sequence[object], fields))
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_12=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    field in cast(Mapping[object, object], row)
                                    for field in cast(Sequence[object], fields)
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_13=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(fields, (list, tuple))
                    and isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    field in cast(Sequence[object], fields)
                                    for field in cast(
                                        Mapping[object, object], row,
                                    )
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_14=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    type(key) is str
                                    for key in cast(
                                        Mapping[object, object], row,
                                    )
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidFieldsRowsScalarValues:
    """Typed scalar values predicates."""

    ensure_09: _PolicyValidator7
    ensure_10: _PolicyValidator7
    ensure_15: _PolicyValidator7


_DEAL_POLICY_05_SCALAR_VALUES: Final[DealPolicyValidFieldsRowsScalarValues] = (
    DealPolicyValidFieldsRowsScalarValues(
        ensure_09=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    isinstance(value, str)
                                    or finite_real(value)
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_10=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    value is not None
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
        ensure_15=(
            lambda rows, fields, result: (
                not result
                or (
                    isinstance(rows, (list, tuple))
                    and all(
                        (
                            isinstance(row, dict)
                            and all(
                                (
                                    not isinstance(value, bool)
                                    for value in cast(
                                        Mapping[object, object],
                                        row,
                                    ).values()
                                ),
                            )
                            for row in cast(Sequence[object], rows)
                        ),
                    )
                )
            )
        ),
    )
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_05.post_01)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: No exception may escape this callable.
@deal.raises()
# The reusable boundary narrows rows only after checking the header, row
# shape, exact string keys and finite scalar cell domain. Each postcondition
# independently guards the objects it inspects.
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and for every field in fields, (field is an
#   instance of str; and field is truthy); and the number of items in fields
#   equals the number of items in the set of fields).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_04)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and the set of row
#   equals the set of fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_05)
# Contract: Input/output relation: if result is truthy, then fields is an
#   instance of (list, tuple).
@deal.ensure(_DEAL_POLICY_05.ensure_06)
# Contract: Input/output relation: if result is truthy, then fields is truthy
#   (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_05.ensure_07)
# Contract: Input/output relation: if result is truthy, then rows is an
#   instance of (list, tuple).
@deal.ensure(_DEAL_POLICY_05.ensure_08)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, (value is an instance of
#   str; or value is finite and real-valued))).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_09)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, value is not identical
#   to None)).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_10)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and the number of items
#   in row equals the number of items in fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_11)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and for every field in
#   fields, field belongs to row)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_12)
# Contract: Input/output relation: if result is truthy, then (fields is an
#   instance of (list, tuple); and rows is an instance of (list, tuple); and
#   for every row in rows, (row is an instance of dict; and for every field in
#   row, field belongs to fields)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_13)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every key in row, the exact runtime type of key is
#   identical to str)).
@deal.ensure(_DEAL_POLICY_05_SCHEMA.ensure_14)
# Contract: Input/output relation: if result is truthy, then (rows is an
#   instance of (list, tuple); and for every row in rows, (row is an instance
#   of dict; and for every value in the values of row, value is not an instance
#   of bool)).
@deal.ensure(_DEAL_POLICY_05_SCALAR_VALUES.ensure_15)
def valid_fields_rows(
    rows: object,
    fields: object,
) -> TypeGuard[Sequence[Mapping[str, str | int | float]]]:
    """Validate a complete CSV schema and narrow its read-only scalar rows.

    The rows argument is first so TypeGuard can narrow that argument for
    every caller. A successful result guarantees list/tuple storage,
    dictionaries with exactly the supplied keys, and finite scalar cells.
    An empty row sequence is valid for a nonempty schema. The predicate
    does not claim that every cell is numeric; model-specific checks still
    validate numerical fields before using them in probability identities.
    """
    if not isinstance(fields, (tuple, list)) or not fields:
        return False
    # These projections follow concrete class checks and claim no
    # particular element type until the corresponding loop validates it.
    column_names = cast(Sequence[object], fields)
    if (
        not all(isinstance(field, str) and field for field in column_names)
        or len(set(column_names)) != len(column_names)
        or not isinstance(rows, (list, tuple))
    ):
        return False
    for row in cast(Sequence[object], rows):
        if not isinstance(row, dict):
            return False
        cells = cast(Mapping[object, object], row)
        if (
            set(cells) != set(column_names)
            or not all(type(key) is str for key in cells)
            or not all(
                isinstance(value, str) or finite_real(value)
                for value in cells.values()
            )
        ):
            return False
    return True

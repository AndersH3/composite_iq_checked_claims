"""Select finite numerical and exact count fields for publication tables.

Validation does not coerce or round any selected cell. Researcher/requester:
Anders Hellström. AI-assisted refactoring.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import exact_python_int, finite_real
from library.python.statistics_schema import ObjectValidator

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

"""Shared statistical schemas and exact sample identifiers.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import json
import numbers
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypedDict, cast

import deal

from library.python.numeric import exact_python_int

HOEFLIN = 'hoeflin-ferguson'
TOWERS = 'towers-multiple-test-admissions'
SEQUENTIAL = 'sequential-conditional-means'
PROJECTS = (HOEFLIN, TOWERS, SEQUENTIAL)
COMMON = {'project', 'n_samples', 'replicate', 'seed'}
MOMENT_META = COMMON | {'theory_mean', 'theory_variance'}
# The ordered reference projection drives graph construction; the same
# fields form the required event metadata schema, independent of order.
EVENT_CASE_FIELDS: Final[tuple[str, ...]] = (
    'case_index',
    'label',
    'p_a',
    'p_b',
    'theory_joint',
    'cutoff_a',
    'cutoff_b',
)
EVENT_META = COMMON | set(EVENT_CASE_FIELDS)


class AdmissionRow(TypedDict):
    """Analytic Gaussian admission probabilities and cutoffs for one case.

    The case label is textual; all other fields are real-valued model
    quantities. Declaration order matches ADMISSION_FIELDS for CSV output.
    """

    case: str
    rho: float
    cutoff_a_z: float
    cutoff_b_z: float
    p_a: float
    p_b: float
    joint: float
    union: float
    conditional_b_given_a: float
    conditional_a_given_b: float
    phi: float


class GridRow(TypedDict):
    """Historical BASIC grid comparison at one integer IQ cutoff.

    Continuous and discretized probabilities retain distinct field names.
    The schema mirrors GRID_FIELDS without changing the stored values.
    """

    cutoff_iq: int
    marginal_continuous: float
    joint_continuous: float
    conditional_continuous: float
    grid_joint: float
    grid_marginal: float
    grid_conditional: float
    published_rounded_denominator: float
    grid_div_rounded: float
    published_joint: float
    grid_minus_published: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[Mapping[str, object]], bool | str]
type ObjectValidator = Callable[[object], bool | str]
type _PolicyValidator3 = Callable[[tuple[int, int, int]], bool | str]
type _PolicyValidator4 = Callable[
    [Mapping[str, object], tuple[int, int, int]],
    bool | str,
]


# Validate and normalize stream identifiers at the statistical boundary.
# NumPy Integral values are accepted here and converted to exact Python
# integers; the downstream JSON report projection is deliberately stricter.
# Typed predicates for sample_identifiers: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySampleIdentifiers(NamedTuple):
    """Immutable named validators for sample identifiers."""

    pre_01: _PolicyValidator1 = lambda meta: isinstance(meta, dict)
    pre_02: _PolicyValidator1 = lambda meta: 'n_samples' in meta
    pre_03: _PolicyValidator1 = lambda meta: 'replicate' in meta
    pre_04: _PolicyValidator1 = lambda meta: 'seed' in meta
    post_01: ObjectValidator = lambda result: (
        isinstance(result, tuple) and len(cast(Sequence[object], result)) == 3
    )
    post_02: _PolicyValidator3 = lambda result: exact_python_int(result[0])
    post_03: _PolicyValidator3 = lambda result: exact_python_int(result[1])
    post_04: _PolicyValidator3 = lambda result: exact_python_int(result[2])
    post_05: _PolicyValidator3 = lambda result: result[0] >= 2
    post_06: _PolicyValidator3 = lambda result: result[1] >= 0
    post_07: _PolicyValidator3 = lambda result: result[2] >= 0
    ensure_01: _PolicyValidator4 = lambda meta, result: (
        result[0] == meta['n_samples']
    )
    ensure_02: _PolicyValidator4 = lambda meta, result: (
        result[1] == meta['replicate']
    )
    ensure_03: _PolicyValidator4 = lambda meta, result: (
        result[2] == meta['seed']
    )


_DEAL_POLICY_01: Final[DealPolicySampleIdentifiers] = (
    DealPolicySampleIdentifiers()
)


# Contract: Before call: meta is an instance of dict.
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: 'n_samples' belongs to meta.
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: 'replicate' belongs to meta.
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: 'seed' belongs to meta.
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: On return: (result is an instance of tuple; and the number of items
#   in result equals 3).
@deal.post(_DEAL_POLICY_01.post_01)
# Contract: On return: result[0] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_01.post_02)
# Contract: On return: result[1] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_01.post_03)
# Contract: On return: result[2] has the exact built-in integer type.
@deal.post(_DEAL_POLICY_01.post_04)
# Contract: On return: result[0] is at least 2.
@deal.post(_DEAL_POLICY_01.post_05)
# Contract: On return: result[1] is at least 0.
@deal.post(_DEAL_POLICY_01.post_06)
# Contract: On return: result[2] is at least 0.
@deal.post(_DEAL_POLICY_01.post_07)
# Contract: Input/output relation: result[0] equals meta['n_samples'].
@deal.ensure(_DEAL_POLICY_01.ensure_01)
# Contract: Input/output relation: result[1] equals meta['replicate'].
@deal.ensure(_DEAL_POLICY_01.ensure_02)
# Contract: Input/output relation: result[2] equals meta['seed'].
@deal.ensure(_DEAL_POLICY_01.ensure_03)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def sample_identifiers(meta: Mapping[str, object]) -> tuple[int, int, int]:
    """Return the exact sample size, replicate index and stream seed.

    The minimum size of two is required for the unbiased sample variance
    and is also the established event-summary domain. Both identifiers
    are nonnegative. Reject bool before Integral membership and normalize
    NumPy integer scalars without passing them through binary64.
    Missing metadata is a domain error, not a lookup exception: the
    runtime preconditions require all three keys, and the body rejects
    absent values even if contracts are disabled. No identifier is invented
    or reassigned. The exception set agrees with both summary constructors.
    """
    values: list[int] = []
    for field in ('n_samples', 'replicate', 'seed'):
        # None is outside the identifier domain, whether absent or explicit.
        # Using get avoids introducing a KeyError into either constructor.
        value = meta.get(field)
        if isinstance(value, bool) or not isinstance(value, numbers.Integral):
            raise ValueError(f'{field} must be an integer')
        exact = int(value)
        if exact < (2 if field == 'n_samples' else 0):
            raise ValueError(f'{field} is outside its domain')
        values.append(exact)
    return values[0], values[1], values[2]


# One shared metadata normalization boundary for both summary families.
# A mapping can contain additional JSON-compatible metadata; do not impose
# a closed schema or coerce values outside the historical Real branches.
type _MetadataInvariant = Callable[
    [Mapping[str, object], dict[str, object]], bool,
]


@dataclass(frozen=True, slots=True)
class DealPolicyMetadataStructure:
    """Protect the detached ordered dictionary and its JSON encoding."""

    pre_mapping: Callable[[object], bool]
    post_dictionary: Callable[[object], bool]
    post_key_strings: Callable[[dict[str, object]], bool]
    ensure_detached: _MetadataInvariant
    ensure_size: _MetadataInvariant
    ensure_keys: _MetadataInvariant
    ensure_json: _MetadataInvariant


_DEAL_POLICY_METADATA_STRUCTURE: Final[DealPolicyMetadataStructure] = (
    DealPolicyMetadataStructure(
        pre_mapping=lambda meta: isinstance(meta, Mapping),
        post_dictionary=lambda result: isinstance(result, dict),
        post_key_strings=lambda result: all(
            isinstance(cast(object, key), str) for key in result
        ),
        ensure_detached=lambda meta, result: result is not meta,
        ensure_size=lambda meta, result: len(result) == len(meta),
        ensure_keys=lambda meta, result: tuple(result) == tuple(meta),
        ensure_json=lambda meta, result: bool(
            json.dumps(result, allow_nan=False),
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyMetadataScalars:
    """Protect each distinct native scalar conversion and unchanged values."""

    ensure_integrals: _MetadataInvariant
    ensure_integral_values: _MetadataInvariant
    ensure_reals: _MetadataInvariant
    ensure_real_values: _MetadataInvariant
    ensure_boolean_values: _MetadataInvariant
    ensure_other_identity: _MetadataInvariant


_DEAL_POLICY_METADATA_SCALARS: Final[DealPolicyMetadataScalars] = (
    DealPolicyMetadataScalars(
        ensure_integrals=lambda meta, result: all(
            exact_python_int(result[key])
            for key, value in meta.items()
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
        ),
        ensure_integral_values=lambda meta, result: all(
            result[key] == int(value)
            for key, value in meta.items()
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
        ),
        ensure_reals=lambda meta, result: all(
            isinstance(result[key], float)
            for key, value in meta.items()
            if isinstance(value, bool)
            or (
                isinstance(value, numbers.Real)
                and not isinstance(value, numbers.Integral)
            )
        ),
        ensure_real_values=lambda meta, result: all(
            result[key] == float(value)
            for key, value in meta.items()
            if isinstance(value, numbers.Real)
            and not isinstance(value, numbers.Integral)
        ),
        ensure_boolean_values=lambda meta, result: all(
            result[key] == (1.0 if value else 0.0)
            for key, value in meta.items()
            if isinstance(value, bool)
        ),
        ensure_other_identity=lambda meta, result: all(
            result[key] is value
            for key, value in meta.items()
            if not isinstance(value, numbers.Real)
        ),
    )
)


# Contract: Before call: meta is an instance of Mapping.
@deal.pre(_DEAL_POLICY_METADATA_STRUCTURE.pre_mapping)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_METADATA_STRUCTURE.post_dictionary)
# Contract: On return: for every key in result, key is an instance of str.
@deal.post(_DEAL_POLICY_METADATA_STRUCTURE.post_key_strings)
# Contract: Input/output relation: result is not identical to meta.
@deal.ensure(_DEAL_POLICY_METADATA_STRUCTURE.ensure_detached)
# Contract: Input/output relation: the number of items in result equals the
#   number of items in meta.
@deal.ensure(_DEAL_POLICY_METADATA_STRUCTURE.ensure_size)
# Contract: Input/output relation: tuple(result) equals tuple(meta).
@deal.ensure(_DEAL_POLICY_METADATA_STRUCTURE.ensure_keys)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying (value is not an instance of bool; and value is an
#   instance of numbers.Integral), result[key] has the exact built-in integer
#   type.
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_integrals)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying (value is not an instance of bool; and value is an
#   instance of numbers.Integral), result[key] equals int(value).
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_integral_values)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying (value is an instance of bool; or (value is an
#   instance of numbers.Real; and value is not an instance of
#   numbers.Integral)), result[key] is an instance of float.
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_reals)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying (value is an instance of numbers.Real; and value
#   is not an instance of numbers.Integral), result[key] equals float(value).
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_real_values)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying value is an instance of bool, result[key] equals
#   1.0 if value else 0.0.
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_boolean_values)
# Contract: Input/output relation: for every (key, value) in the key/value
#   pairs of meta satisfying value is not an instance of numbers.Real,
#   result[key] is identical to value.
@deal.ensure(_DEAL_POLICY_METADATA_SCALARS.ensure_other_identity)
# Contract: Input/output relation: json.dumps(result, allow_nan=False) is
#   truthy (nonempty or nonzero).
@deal.ensure(_DEAL_POLICY_METADATA_STRUCTURE.ensure_json)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def metadata_projection(meta: Mapping[str, object]) -> dict[str, object]:
    """Copy ordered metadata and normalize numbers to JSON-compatible scalars.

    Keep the original integer/real conversion, including the historical
    conversion of bool to binary64, and preserve non-real values by identity.
    JSON encoding validates the resulting row without modifying the mapping.
    Both event and moment builders merge estimates after this projection.
    """
    row: dict[str, object] = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value)
            if isinstance(value, numbers.Real)
            else value
        )
        for key, value in meta.items()
    }
    json.dumps(row, allow_nan=False)
    return row


# The moment constructor and replicate pool must accept the same identity
# domain, including NumPy integral scalars but not Boolean or float values.
type _SequentialKey = tuple[int, int, str]
type _SequentialKeyPost = Callable[[_SequentialKey], bool]
type _SequentialKeyRelation = Callable[
    [Mapping[str, object], str, _SequentialKey], bool,
]


class DealPolicySequentialCaseKey(NamedTuple):
    """Validate normalized case identity without changing failure messages."""

    message: Callable[[Mapping[str, object], str], bool] = (
        lambda meta, message: bool(message)
    )
    tuple_result: Callable[[object], bool] = (
        lambda result: isinstance(result, tuple)
    )
    three_cells: _SequentialKeyPost = lambda result: len(result) == 3
    exact_r: _SequentialKeyPost = lambda result: exact_python_int(result[0])
    exact_k: _SequentialKeyPost = lambda result: exact_python_int(result[1])
    positive_r: _SequentialKeyPost = lambda result: result[0] >= 1
    nonnegative_k: _SequentialKeyPost = lambda result: result[1] >= 0
    text_mode: _SequentialKeyPost = (
        lambda result: isinstance(cast(object, result[2]), str)
    )
    nonempty_mode: _SequentialKeyPost = lambda result: bool(result[2])
    input_r: _SequentialKeyRelation = (
        lambda meta, message, result: (
            isinstance(meta.get('r'), numbers.Integral)
            and not isinstance(meta.get('r'), bool)
        )
    )
    input_k: _SequentialKeyRelation = (
        lambda meta, message, result: (
            isinstance(meta.get('k'), numbers.Integral)
            and not isinstance(meta.get('k'), bool)
        )
    )
    r_value: _SequentialKeyRelation = (
        lambda meta, message, result: result[0] == meta.get('r')
    )
    k_value: _SequentialKeyRelation = (
        lambda meta, message, result: result[1] == meta.get('k')
    )
    mode_identity: _SequentialKeyRelation = (
        lambda meta, message, result: result[2] is meta.get('mode')
    )


_DEAL_POLICY_SEQUENTIAL_KEY: Final[DealPolicySequentialCaseKey] = (
    DealPolicySequentialCaseKey()
)


# Contract: Require a nonempty boundary-specific validation error message.
@deal.pre(_DEAL_POLICY_SEQUENTIAL_KEY.message)
# Contract: Return an immutable tuple of normalized case coordinates.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.tuple_result)
# Contract: Preserve all three coordinates of a sequential case.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.three_cells)
# Contract: Starting block uses an exact Python integer.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.exact_r)
# Contract: Additional count uses an exact Python integer.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.exact_k)
# Contract: Starting block must be strictly positive.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.positive_r)
# Contract: Additional count must be nonnegative.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.nonnegative_k)
# Contract: The mode coordinate is a string.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.text_mode)
# Contract: The mode coordinate cannot be empty.
@deal.post(_DEAL_POLICY_SEQUENTIAL_KEY.nonempty_mode)
# Contract: Successful starting-block inputs are non-Boolean integral values.
@deal.ensure(_DEAL_POLICY_SEQUENTIAL_KEY.input_r)
# Contract: Successful additional-count inputs are non-Boolean integral values.
@deal.ensure(_DEAL_POLICY_SEQUENTIAL_KEY.input_k)
# Contract: The normalized starting block preserves its numeric value.
@deal.ensure(_DEAL_POLICY_SEQUENTIAL_KEY.r_value)
# Contract: The normalized additional count preserves its numeric value.
@deal.ensure(_DEAL_POLICY_SEQUENTIAL_KEY.k_value)
# Contract: Preserve the exact original mode string object.
@deal.ensure(_DEAL_POLICY_SEQUENTIAL_KEY.mode_identity)
# Contract: Invalid metadata raises the established boundary exception.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Permit Dask transport without performing external I/O.
@deal.has('network')
def sequential_case_key(
    meta: Mapping[str, object], message: str,
) -> _SequentialKey:
    """Validate sequential metadata and normalize the pooling identity.

    Do not coerce text, floating-point values, or Booleans into counts.
    The caller supplies its existing exception text; the moment and
    pooling boundaries retain their respective observable error messages.
    """
    r, k, mode = meta.get('r'), meta.get('k'), meta.get('mode')
    if (
        isinstance(r, bool)
        or not isinstance(r, numbers.Integral)
        or isinstance(k, bool)
        or not isinstance(k, numbers.Integral)
    ):
        raise ValueError(message)
    normalized_r = int(r)
    if normalized_r < 1:
        raise ValueError(message)
    normalized_k = int(k)
    if normalized_k < 0 or not isinstance(mode, str) or not mode:
        raise ValueError(message)
    return normalized_r, normalized_k, mode

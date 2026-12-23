"""Shared finite-real validation and reproducible simulation seed inputs.

This canonical predicate deliberately rejects booleans (Python subclasses
bool from int), nonnumeric objects, NaN, infinities, and unrepresentably
large integers. It never coerces a string to a real number. The contract
conditions document the precise rejection boundary; source ownership is
central so specialized scripts cannot silently diverge.
"""

# A Dask worker's async communication thread shares this process; explicit
# transport permission avoids Deal's process-wide socket monkeypatch.
import hashlib
import math
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, TypeGuard, cast

import deal

# Exact integers are required for sample counts, graph indices, and seeds.
# Unlike Integral or isinstance(value, int), the persisted schema excludes
# bool, NumPy integer scalars, and subclasses with overridden arithmetic.
# Positive and negative domains are recorded separately; no float conversion
# or value attribute access is needed to identify the actual runtime class.
_ExactIntegerContract = Callable[[object, bool], bool | str]


@dataclass(frozen=True, slots=True)
class DealPolicyExactIntegerAcceptance:
    """Protect the exact class and all three integer sign domains."""

    result_type: Callable[[object], bool | str]
    accepted_class: _ExactIntegerContract
    negative: _ExactIntegerContract
    zero: _ExactIntegerContract
    positive: _ExactIntegerContract


_DEAL_POLICY_INTEGER_ACCEPT: Final[DealPolicyExactIntegerAcceptance] = (
    DealPolicyExactIntegerAcceptance(
        result_type=lambda result: isinstance(result, bool),
        accepted_class=lambda value, result: not result or type(value) is int,
        negative=lambda value, result: (
            type(value) is not int or value >= 0 or result
        ),
        zero=lambda value, result: (
            type(value) is not int or value != 0 or result
        ),
        positive=lambda value, result: (
            type(value) is not int or value <= 0 or result
        ),
    )
)


class DealPolicyExactIntegerRejection(NamedTuple):
    """Reject scalar and container families without invoking coercion."""

    boolean: _ExactIntegerContract = lambda value, result: (
        not isinstance(value, bool) or not result
    )
    int_subclass: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), int)
        or type(value) is int
        or isinstance(value, bool)
        or not result
    )
    floating: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), float) or not result
    )
    complex_scalar: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), complex) or not result
    )
    text: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), str) or not result
    )
    binary: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), (bytes, bytearray)) or not result
    )
    container: _ExactIntegerContract = lambda value, result: (
        not issubclass(type(value), (tuple, list, dict, set, frozenset))
        or not result
    )
    missing: _ExactIntegerContract = lambda value, result: (
        value is not None or not result
    )


_DEAL_POLICY_INTEGER_REJECT: Final[DealPolicyExactIntegerRejection] = (
    DealPolicyExactIntegerRejection()
)


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_INTEGER_ACCEPT.result_type)
# Contract: Input/output relation: if result is truthy, then the exact runtime
#   type of value is identical to int.
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.accepted_class)
# Contract: Input/output relation: if the exact runtime type of value is
#   identical to int, then value is at least 0 or result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.negative)
# Contract: Input/output relation: if the exact runtime type of value is
#   identical to int, then value differs from 0 or result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.zero)
# Contract: Input/output relation: if the exact runtime type of value is
#   identical to int, then value is at most 0 or result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.positive)
# Contract: Input/output relation: if value is an instance of bool, then it is
#   not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.boolean)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of int, then the exact runtime type of value is identical to int
#   or value is an instance of bool or it is not the case that result is
#   truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.int_subclass)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of float, then it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.floating)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of complex, then it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.complex_scalar)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of str, then it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.text)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of (bytes, bytearray), then it is not the case that result is
#   truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.binary)
# Contract: Input/output relation: if the exact runtime type of value is a
#   subclass of (tuple, list, dict, set, frozenset), then it is not the case
#   that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.container)
# Contract: Input/output relation: if value is identical to None, then it is
#   not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.missing)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
def exact_python_int(value: object) -> TypeGuard[int]:
    """Recognize exactly Python's built-in integer type without coercion.

    Accept any magnitude and sign. A true result narrows to int; a false
    result does not exclude int subclasses, so TypeGuard is intentional.
    Check the real class rather than a possibly spoofed __class__ attribute.
    The numerical-domain policies use this predicate inside their Deal
    callbacks, where nested contract scopes are disabled. Worker bodies
    retain direct guards to avoid introducing extra socket patching.
    """
    return type(value) is int


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object, bool], bool | str]


# Typed predicates for finite_real; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
class DealPolicyFiniteReal(NamedTuple):
    """Immutable named validators for finite real."""

    ensure_04: _PolicyValidator1 = lambda value, result: (
        not result
        or (isinstance(value, (int, float)) and (not isinstance(value, bool)))
    )
    ensure_05: _PolicyValidator1 = lambda value, result: (
        not result
        or (isinstance(value, (int, float)) and -math.inf < value < math.inf)
    )
    ensure_06: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, bool) or result is False
    )
    ensure_07: _PolicyValidator1 = lambda value, result: (
        isinstance(value, (int, float)) or result is False
    )
    ensure_08: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, float)
        or not math.isnan(value)
        or result is False
    )
    ensure_09: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, float) or value != math.inf or result is False
    )
    ensure_10: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, float) or value != -math.inf or result is False
    )
    ensure_11: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, float) or result is math.isfinite(value)
    )
    ensure_12: _PolicyValidator1 = lambda value, result: (
        not (
            isinstance(value, int)
            and (not isinstance(value, bool))
            and (value.bit_length() <= 1023)
        )
        or result is True
    )
    ensure_13: _PolicyValidator1 = lambda value, result: (
        not (
            isinstance(value, int)
            and (not isinstance(value, bool))
            and (value.bit_length() >= 1026)
        )
        or result is False
    )
    ensure_14: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, complex) or result is False
    )
    ensure_15: _PolicyValidator1 = lambda value, result: (
        not isinstance(value, (str, bytes, bytearray)) or result is False
    )


_DEAL_POLICY_01: Final[DealPolicyFiniteReal] = DealPolicyFiniteReal()


# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_INTEGER_ACCEPT.result_type)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Input/output relation: if result is truthy, then (value is an
#   instance of (int, float); and value is not an instance of bool).
@deal.ensure(_DEAL_POLICY_01.ensure_04)
# A successful result implies a numeric input; check this locally rather
# than depending on another decorator to narrow an arbitrary object.
# Contract: Input/output relation: if result is truthy, then (value is an
#   instance of (int, float); and value lies in (-math.inf, math.inf)).
@deal.ensure(_DEAL_POLICY_01.ensure_05)
# Explicitly guard each non-finite input category, including the Boolean
# subclass of int, without strengthening finite numeric input preconditions.
# Contract: Input/output relation: if value is an instance of bool, then result
#   is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_06)
# Contract: Input/output relation: (value is an instance of (int, float); or
#   result is identical to False).
@deal.ensure(_DEAL_POLICY_01.ensure_07)
# Contract: Input/output relation: if value is an instance of float, then it is
#   not the case that math.isnan(value) succeeds (returns a truthy value) or
#   result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_08)
# Contract: Input/output relation: if value is an instance of float, then value
#   differs from math.inf or result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_09)
# Contract: Input/output relation: if value is an instance of float, then value
#   differs from -math.inf or result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_10)
# A finite float is accepted exactly; numeric integer boundaries are
# independently specified so Python's float-conversion overflow cannot
# silently turn a large integer into a valid report observation.
# Contract: Input/output relation: if value is an instance of float, then
#   result is identical to math.isfinite(value).
@deal.ensure(_DEAL_POLICY_01.ensure_11)
# Contract: Input/output relation: if (value is an instance of int; and value
#   is not an instance of bool; and value.bit_length() is at most 1023), then
#   result is identical to True.
@deal.ensure(_DEAL_POLICY_01.ensure_12)
# Contract: Input/output relation: if (value is an instance of int; and value
#   is not an instance of bool; and value.bit_length() is at least 1026), then
#   result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_13)
# Distinct unsupported input families must never be coerced into a real.
# Contract: Input/output relation: if value is an instance of complex, then
#   result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_14)
# Contract: Input/output relation: if value is an instance of (str, bytes,
#   bytearray), then result is identical to False.
@deal.ensure(_DEAL_POLICY_01.ensure_15)
def finite_real(value: object) -> TypeGuard[int | float]:
    """Recognize finite Python reals in the numerical working range.

    Recognize only finite Python real numbers within the numerical
    working range.

    Reject booleans despite their integer subclass, strings, NaN, and
    both infinities.
    Handle integer-to-float overflow without coercing untrusted values
    into valid evidence.
    The object annotation is deliberate: validation accepts arbitrary inputs
    and narrows their type only after inspecting the runtime value.
    TypeGuard exposes the successful narrowing to static analyzers; a false
    result does not imply that the input is nonnumeric (NaN and infinity are
    examples). The runtime domain and all Deal conditions are unchanged.
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


# A seed may be shifted by a model-specific substream offset before it
# crosses the worker's unsigned 32-bit input boundary. Keep the predicate
# independent of Dask, so graph construction and worker validation can
# share the same numeric rule without importing scheduler machinery.
# Typed predicates for valid_seed_values; input and result types mirror
# its signature.
# Preserve the complete original lambda and its runtime argument names.


# Typed predicates for valid_seed_values; input and result types mirror
# its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75BoundValidSeedValuesPre(TypedDict):
    """Exact bound pre argument record for valid_seed_values."""

    seeds: Collection[object]
    offset: int


class _R75BoundValidSeedValuesEnsure(TypedDict):
    """Exact bound ensure argument record for valid_seed_values."""

    seeds: Collection[object]
    offset: int
    result: bool


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator2 = Callable[[_R75BoundValidSeedValuesEnsure], bool | str]


type _ValidSeedValuesValidator1 = Callable[
    [_R75BoundValidSeedValuesPre],
    bool | str,
]


class DealPolicyValidSeedValues(NamedTuple):
    """Check seed inputs and the exact acceptance and rejection families."""

    seed_collection: Callable[[Mapping[str, object]], bool | str] = lambda _: (
        isinstance(_['seeds'], Collection)
    )
    integer_offset: _ValidSeedValuesValidator1 = lambda _: exact_python_int(
        _['offset'],
    )
    offset_range: _ValidSeedValuesValidator1 = lambda _: (
        0 <= _['offset'] < 2**32
    )
    boolean_result: Callable[[bool], bool | str] = lambda result: isinstance(
        cast(object, result), bool,
    )
    empty_accepted: _PolicyValidator2 = lambda _: (
        len(_['seeds']) != 0 or _['result'] is True
    )


_DEAL_POLICY_03: Final[DealPolicyValidSeedValues] = DealPolicyValidSeedValues()


@dataclass(frozen=True, slots=True)
class DealPolicyValidSeedValuesAcceptanceAndRange:
    """Typed acceptance and range predicates."""

    valid_family_accepted: _PolicyValidator2
    negative_rejected: _PolicyValidator2
    overflow_rejected: _PolicyValidator2


_DEAL_POLICY_03_ACCEPTANCE_AND_RANGE: Final[
    DealPolicyValidSeedValuesAcceptanceAndRange
] = DealPolicyValidSeedValuesAcceptanceAndRange(
    valid_family_accepted=(
        lambda _: (
            len(_['seeds']) == 0
            or not all(
                (
                    exact_python_int(seed) and 0 <= seed < 2**32 - _['offset']
                    for seed in _['seeds']
                ),
            )
            or _['result'] is True
        )
    ),
    negative_rejected=(
        lambda _: (
            not any(
                (exact_python_int(seed) and seed < 0 for seed in _['seeds']),
            )
            or _['result'] is False
        )
    ),
    overflow_rejected=(
        lambda _: (
            not any(
                (
                    exact_python_int(seed) and seed >= 2**32 - _['offset']
                    for seed in _['seeds']
                ),
            )
            or _['result'] is False
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyValidSeedValuesRejectedClasses:
    """Typed rejected classes predicates."""

    bool_rejected: _PolicyValidator2
    float_rejected: _PolicyValidator2
    subclass_rejected: _PolicyValidator2
    text_rejected: _PolicyValidator2
    other_rejected: _PolicyValidator2


_DEAL_POLICY_03_REJECTED_CLASSES: Final[
    DealPolicyValidSeedValuesRejectedClasses
] = DealPolicyValidSeedValuesRejectedClasses(
    bool_rejected=(
        lambda _: (
            not any(isinstance(seed, bool) for seed in _['seeds'])
            or _['result'] is False
        )
    ),
    float_rejected=(
        lambda _: (
            not any(isinstance(seed, float) for seed in _['seeds'])
            or _['result'] is False
        )
    ),
    subclass_rejected=(
        lambda _: (
            not any(
                (
                    isinstance(seed, int) and type(seed) not in (int, bool)
                    for seed in _['seeds']
                ),
            )
            or _['result'] is False
        )
    ),
    text_rejected=(
        lambda _: (
            not any(
                (
                    isinstance(seed, (str, bytes, bytearray))
                    for seed in _['seeds']
                ),
            )
            or _['result'] is False
        )
    ),
    other_rejected=(
        lambda _: (
            not any(
                (
                    not isinstance(seed, (int, float, str, bytes, bytearray))
                    for seed in _['seeds']
                ),
            )
            or _['result'] is False
        )
    ),
)


# Contract: Before call: bound args['seeds'] is an instance of Collection.
@deal.pre(_DEAL_POLICY_03.seed_collection)
# Contract: Before call: bound args['offset'] has the exact built-in integer
#   type.
@deal.pre(_DEAL_POLICY_03.integer_offset)
# Contract: Before call: bound args['offset'] lies in [0, 2 ** 32).
@deal.pre(_DEAL_POLICY_03.offset_range)
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_03.boolean_result)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Deal supplies result by keyword; the required keyword-only parameter
# retains omitted, positional and keyword offset call styles.
# Acceptance and rejection domains are checked independently; empty
# collections are vacuously valid here (replicate count is a graph rule).
# Contract: Input/output relation: if the number of items in bound
#   args['seeds'] equals 0, then bound args['result'] is identical to True.
@deal.ensure(_DEAL_POLICY_03.empty_accepted)
# Contract: Input/output relation: if the number of items in bound
#   args['seeds'] differs from 0, then it is not the case that for every seed
#   in bound args['seeds'], (seed has the exact built-in integer type; and seed
#   lies in [0, 2 ** 32 - bound args['offset'])) or bound args['result'] is
#   identical to True.
@deal.ensure(_DEAL_POLICY_03_ACCEPTANCE_AND_RANGE.valid_family_accepted)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], seed is an instance of bool, then bound args['result'] is
#   identical to False.
@deal.ensure(_DEAL_POLICY_03_REJECTED_CLASSES.bool_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], seed is an instance of float, then bound args['result'] is
#   identical to False.
@deal.ensure(_DEAL_POLICY_03_REJECTED_CLASSES.float_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], (seed is an instance of int; and the exact runtime type of
#   seed does not belong to (int, bool)), then bound args['result'] is
#   identical to False.
@deal.ensure(_DEAL_POLICY_03_REJECTED_CLASSES.subclass_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], seed is an instance of (str, bytes, bytearray), then bound
#   args['result'] is identical to False.
@deal.ensure(_DEAL_POLICY_03_REJECTED_CLASSES.text_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], seed is not an instance of (int, float, str, bytes,
#   bytearray), then bound args['result'] is identical to False.
@deal.ensure(_DEAL_POLICY_03_REJECTED_CLASSES.other_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], (seed has the exact built-in integer type; and seed is less
#   than 0), then bound args['result'] is identical to False.
@deal.ensure(_DEAL_POLICY_03_ACCEPTANCE_AND_RANGE.negative_rejected)
# Contract: Input/output relation: if for at least one seed in bound
#   args['seeds'], (seed has the exact built-in integer type; and seed is at
#   least 2 ** 32 - bound args['offset']), then bound args['result'] is
#   identical to False.
@deal.ensure(_DEAL_POLICY_03_ACCEPTANCE_AND_RANGE.overflow_rejected)
def valid_seed_values(seeds: Collection[object], offset: int = 0) -> bool:
    """Check whether all base and shifted seeds fit the worker's uint32 domain.

    Require a sized, reiterable collection and a nonnegative integer offset.
    Only exact Python integers are accepted as seeds; bool and noninteger
    values are rejected without coercion. The largest admissible base seed
    is 2**32 - 1 - offset. No random draws or I/O are performed.
    Collection[object] documents that invalid elements are inspected rather
    than excluded by a misleading integer-only input annotation.
    Empty collections are accepted here; uniqueness and replicate count
    remain separate graph-level preconditions.
    """
    return all(
        exact_python_int(seed) and 0 <= seed < 2**32 - offset for seed in seeds
    )


# One repository-owned entropy catalog is shared by both simulation CLIs.
# Resolve against the source location, not the launch working directory.
RANDOM_SEED_PATH: Final[Path] = (
    Path(__file__).resolve().parents[2] / 'random_seeds.txt'
)
RANDOM_SEED_HEADER: Final[str] = 'Random seeds from random.org'
RANDOM_SEED_COUNT: Final[int] = 100
# Sequential replication has the largest existing generator offset.
_MAX_SEED_OFFSET: Final[int] = 2300


class RandomSeedCatalog(NamedTuple):
    """Ordered immutable roots and SHA-256 of the exact supplied file bytes."""

    seeds: tuple[int, ...]
    sha256: str


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator3 = Callable[[object], bool]
type _PolicyValidator4 = Callable[[RandomSeedCatalog], bool]
type _PolicyValidator5 = Callable[[bytes, RandomSeedCatalog], bool]


# Inspect the raw input and the concrete result independently. The header
# identifies the supplied source; no claim about cryptographic randomness
# or statistical independence follows from the file or its digest.
class DealPolicyParseRandomSeeds(NamedTuple):
    """Immutable named validators for parse random seeds."""

    input: _PolicyValidator3 = lambda raw: isinstance(raw, bytes)
    record: _PolicyValidator3 = lambda result: isinstance(
        result, RandomSeedCatalog,
    )
    seed_count: _PolicyValidator4 = lambda result: (
        len(result.seeds) == RANDOM_SEED_COUNT
    )
    unique: _PolicyValidator4 = lambda result: (
        len(set(result.seeds)) == len(result.seeds)
    )
    hash_width: _PolicyValidator4 = lambda result: len(result.sha256) == 64
    ascii: _PolicyValidator5 = lambda raw, result: raw.isascii()
    header: _PolicyValidator5 = lambda raw, result: (
        raw.decode('ascii').splitlines()[0] == RANDOM_SEED_HEADER
    )
    content_hash: _PolicyValidator5 = lambda raw, result: (
        result.sha256 == hashlib.sha256(raw).hexdigest()
    )


_DEAL_POLICY_04: Final[DealPolicyParseRandomSeeds] = (
    DealPolicyParseRandomSeeds()
)


@dataclass(frozen=True, slots=True)
class DealPolicyParseRandomSeedsCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    integer: _PolicyValidator4
    lower: _PolicyValidator4
    upper: _PolicyValidator4
    hash_digits: _PolicyValidator4
    order: _PolicyValidator5


_DEAL_POLICY_04_COLLECTION: Final[
    DealPolicyParseRandomSeedsCollectionChecks
] = DealPolicyParseRandomSeedsCollectionChecks(
    integer=(
        lambda result: all(exact_python_int(seed) for seed in result.seeds)
    ),
    lower=(lambda result: all(seed >= 0 for seed in result.seeds)),
    upper=(
        lambda result: all(
            (seed < 2**32 - _MAX_SEED_OFFSET for seed in result.seeds),
        )
    ),
    hash_digits=(
        lambda result: all(
            (digit in '0123456789abcdef' for digit in result.sha256),
        )
    ),
    order=(
        lambda raw, result: (
            result.seeds
            == tuple(
                (
                    int(token)
                    for token in ' '.join(
                        raw.decode('ascii').splitlines()[1:],
                    ).split()
                ),
            )
        )
    ),
)


# Contract: Before call: raw is an instance of bytes.
@deal.pre(_DEAL_POLICY_04.input)
# Contract: On return: result is an instance of RandomSeedCatalog.
@deal.post(_DEAL_POLICY_04.record)
# Contract: On return: the number of items in result.seeds equals
#   RANDOM_SEED_COUNT.
@deal.post(_DEAL_POLICY_04.seed_count)
# Contract: On return: for every seed in result.seeds, seed has the exact
#   built-in integer type.
@deal.post(_DEAL_POLICY_04_COLLECTION.integer)
# Contract: On return: the number of items in the set of result.seeds equals
#   the number of items in result.seeds.
@deal.post(_DEAL_POLICY_04.unique)
# Contract: On return: for every seed in result.seeds, seed is at least 0.
@deal.post(_DEAL_POLICY_04_COLLECTION.lower)
# Contract: On return: for every seed in result.seeds, seed is less than 2 **
#   32 - _MAX_SEED_OFFSET.
@deal.post(_DEAL_POLICY_04_COLLECTION.upper)
# Contract: On return: the number of items in result.sha256 equals 64.
@deal.post(_DEAL_POLICY_04.hash_width)
# Contract: On return: for every digit in result.sha256, digit belongs to
#   '0123456789abcdef'.
@deal.post(_DEAL_POLICY_04_COLLECTION.hash_digits)
# Contract: Input/output relation: raw contains only ASCII characters.
@deal.ensure(_DEAL_POLICY_04.ascii)
# Contract: Input/output relation: raw.decode('ascii').splitlines()[0] equals
#   RANDOM_SEED_HEADER.
@deal.ensure(_DEAL_POLICY_04.header)
# Contract: Input/output relation: result.seeds equals tuple((int(token) for
#   token in ' '.join(raw.decode('ascii').splitlines()[1:]).split())).
@deal.ensure(_DEAL_POLICY_04_COLLECTION.order)
# Contract: Input/output relation: result.sha256 equals
#   hashlib.sha256(raw).hexdigest().
@deal.ensure(_DEAL_POLICY_04.content_hash)
# Contract: Permit only these exception types to escape: ValueError.
@deal.raises(ValueError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def parse_random_seeds(raw: bytes) -> RandomSeedCatalog:
    """Validate the supplied random.org text and preserve its ordered seeds.

    Decode strict ASCII, require the explicit source header, and accept
    whitespace-separated unsigned decimal integers in the supplied
    uint32 domain with room for the largest model offset. Reject missing
    or repeated roots and malformed
    values before constructing any Dask task; do not fetch or reroll seeds.
    The 100 roots and the digest come from the same byte snapshot, so
    formatting changes are reflected in provenance even if values agree.
    The function performs no I/O or random generation.
    """
    if not raw.isascii():
        raise ValueError('Random seed catalog must be ASCII')
    lines = raw.decode('ascii').splitlines()
    if not lines or lines[0] != RANDOM_SEED_HEADER:
        raise ValueError('Missing random.org seed catalog header')
    tokens = ' '.join(lines[1:]).split()
    if len(tokens) != RANDOM_SEED_COUNT or not all(
        token.isdecimal() for token in tokens
    ):
        raise ValueError('Expected 100 unsigned decimal random.org seeds')
    seeds = tuple(int(token) for token in tokens)
    if len(set(seeds)) != RANDOM_SEED_COUNT or not all(
        0 <= seed < 2**32 - _MAX_SEED_OFFSET for seed in seeds
    ):
        raise ValueError(
            'Random.org seeds must be distinct and fit uint32 after model '
            'offsets',
        )
    return RandomSeedCatalog(seeds, hashlib.sha256(raw).hexdigest())

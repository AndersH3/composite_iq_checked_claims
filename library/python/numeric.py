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

    boolean: _ExactIntegerContract
    int_subclass: _ExactIntegerContract
    floating: _ExactIntegerContract
    complex_scalar: _ExactIntegerContract
    text: _ExactIntegerContract
    binary: _ExactIntegerContract
    container: _ExactIntegerContract
    missing: _ExactIntegerContract


_DEAL_ARGS_INTEGER_REJECT: Final[
    tuple[
        _ExactIntegerContract, _ExactIntegerContract, _ExactIntegerContract,
        _ExactIntegerContract, _ExactIntegerContract, _ExactIntegerContract,
        _ExactIntegerContract, _ExactIntegerContract,
    ]
] = (
    # boolean
    lambda value, result: (
        not isinstance(value, bool) or not result
    ),
    # int_subclass
    lambda value, result: (
        not issubclass(type(value), int)
        or type(value) is int or isinstance(value, bool) or not result
    ),
    # floating
    lambda value, result: (
        not issubclass(type(value), float) or not result
    ),
    # complex_scalar
    lambda value, result: (
        not issubclass(type(value), complex) or not result
    ),
    # text
    lambda value, result: (
        not issubclass(type(value), str) or not result
    ),
    # binary
    lambda value, result: (
        not issubclass(type(value), (bytes, bytearray)) or not result
    ),
    # container
    lambda value, result: (
        not issubclass(type(value), (tuple, list, dict, set, frozenset))
        or not result
    ),
    # missing
    lambda value, result: value is not None or not result,
)


_DEAL_POLICY_INTEGER_REJECT: Final[DealPolicyExactIntegerRejection] = (
    DealPolicyExactIntegerRejection(*_DEAL_ARGS_INTEGER_REJECT)
)


@deal.post(_DEAL_POLICY_INTEGER_ACCEPT.result_type)
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.accepted_class)
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.negative)
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.zero)
@deal.ensure(_DEAL_POLICY_INTEGER_ACCEPT.positive)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.boolean)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.int_subclass)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.floating)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.complex_scalar)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.text)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.binary)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.container)
@deal.ensure(_DEAL_POLICY_INTEGER_REJECT.missing)
@deal.raises()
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

    ensure_04: _PolicyValidator1
    ensure_05: _PolicyValidator1
    ensure_06: _PolicyValidator1
    ensure_07: _PolicyValidator1
    ensure_08: _PolicyValidator1
    ensure_09: _PolicyValidator1
    ensure_10: _PolicyValidator1
    ensure_11: _PolicyValidator1
    ensure_12: _PolicyValidator1
    ensure_13: _PolicyValidator1
    ensure_14: _PolicyValidator1
    ensure_15: _PolicyValidator1


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
    ]
] = (
    # ensure_04
    (
        lambda value, result: not result
        or (isinstance(value, (int, float)) and (not isinstance(value, bool)))
    ),
    # ensure_05
    (
        lambda value, result: not result
        or (isinstance(value, (int, float)) and -math.inf < value < math.inf)
    ),
    # ensure_06
    (
        lambda value, result: not isinstance(value, bool) or result is False
    ),
    # ensure_07
    (
        lambda value, result: isinstance(value, (int, float))
        or result is False
    ),
    # ensure_08
    (
        lambda value, result: not isinstance(value, float)
        or not math.isnan(value)
        or result is False
    ),
    # ensure_09
    (
        lambda value, result: not isinstance(value, float)
        or value != math.inf
        or result is False
    ),
    # ensure_10
    (
        lambda value, result: not isinstance(value, float)
        or value != -math.inf
        or result is False
    ),
    # ensure_11
    (
        lambda value, result: not isinstance(value, float)
        or result is math.isfinite(value)
    ),
    # ensure_12
    (
        lambda value, result: not (
            isinstance(value, int)
            and (not isinstance(value, bool))
            and (value.bit_length() <= 1023)
        )
        or result is True
    ),
    # ensure_13
    (
        lambda value, result: not (
            isinstance(value, int)
            and (not isinstance(value, bool))
            and (value.bit_length() >= 1026)
        )
        or result is False
    ),
    # ensure_14
    (
        lambda value, result: not isinstance(value, complex) or result is False
    ),
    # ensure_15
    (
        lambda value, result: not isinstance(value, (str, bytes, bytearray))
        or result is False
    ),
)


_DEAL_POLICY_01: Final[DealPolicyFiniteReal] = (
    DealPolicyFiniteReal(*_DEAL_ARGS_01)
)


@deal.post(_DEAL_POLICY_INTEGER_ACCEPT.result_type)
@deal.has()
@deal.raises()
@deal.ensure(_DEAL_POLICY_01.ensure_04)
# A successful result implies a numeric input; check this locally rather
# than depending on another decorator to narrow an arbitrary object.
@deal.ensure(_DEAL_POLICY_01.ensure_05)
# Explicitly guard each non-finite input category, including the Boolean
# subclass of int, without strengthening finite numeric input preconditions.
@deal.ensure(_DEAL_POLICY_01.ensure_06)
@deal.ensure(_DEAL_POLICY_01.ensure_07)
@deal.ensure(_DEAL_POLICY_01.ensure_08)
@deal.ensure(_DEAL_POLICY_01.ensure_09)
@deal.ensure(_DEAL_POLICY_01.ensure_10)
# A finite float is accepted exactly; numeric integer boundaries are
# independently specified so Python's float-conversion overflow cannot
# silently turn a large integer into a valid report observation.
@deal.ensure(_DEAL_POLICY_01.ensure_11)
@deal.ensure(_DEAL_POLICY_01.ensure_12)
@deal.ensure(_DEAL_POLICY_01.ensure_13)
# Distinct unsupported input families must never be coerced into a real.
@deal.ensure(_DEAL_POLICY_01.ensure_14)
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

    seed_collection: Callable[[Mapping[str, object]], bool | str]
    integer_offset: _ValidSeedValuesValidator1
    offset_range: _ValidSeedValuesValidator1
    boolean_result: Callable[[bool], bool | str]
    empty_accepted: _PolicyValidator2
    valid_family_accepted: _PolicyValidator2
    bool_rejected: _PolicyValidator2
    float_rejected: _PolicyValidator2
    subclass_rejected: _PolicyValidator2
    text_rejected: _PolicyValidator2
    other_rejected: _PolicyValidator2
    negative_rejected: _PolicyValidator2
    overflow_rejected: _PolicyValidator2


_DEAL_ARGS_03: Final[
    tuple[
        Callable[[Mapping[str, object]], bool | str],
        _ValidSeedValuesValidator1, _ValidSeedValuesValidator1,
        Callable[[bool], bool | str], _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2,
    ]
] = (
    # seed_collection
    lambda _: isinstance(_['seeds'], Collection),
    # integer_offset
    lambda _: exact_python_int(_['offset']),
    # offset_range
    lambda _: 0 <= _['offset'] < 2**32,
    # boolean_result
    lambda result: isinstance(cast(object, result), bool),
    # empty_accepted
    lambda _: len(_['seeds']) != 0 or _['result'] is True,
    # valid_family_accepted
    (
        lambda _: len(_['seeds']) == 0
        or not all(
            (
                exact_python_int(seed) and 0 <= seed < 2**32 - _['offset']
                for seed in _['seeds']
            ),
        )
        or _['result'] is True
    ),
    # bool_rejected
    (
        lambda _: not any(isinstance(seed, bool) for seed in _['seeds'])
        or _['result'] is False
    ),
    # float_rejected
    (
        lambda _: not any(isinstance(seed, float) for seed in _['seeds'])
        or _['result'] is False
    ),
    # subclass_rejected
    (
        lambda _: not any(
            (
                isinstance(seed, int) and type(seed) not in (int, bool)
                for seed in _['seeds']
            ),
        )
        or _['result'] is False
    ),
    # text_rejected
    (
        lambda _: not any(
            (isinstance(seed, (str, bytes, bytearray)) for seed in _['seeds']),
        )
        or _['result'] is False
    ),
    # other_rejected
    (
        lambda _: not any(
            (
                not isinstance(seed, (int, float, str, bytes, bytearray))
                for seed in _['seeds']
            ),
        )
        or _['result'] is False
    ),
    # negative_rejected
    (
        lambda _: not any(
            (exact_python_int(seed) and seed < 0 for seed in _['seeds']),
        )
        or _['result'] is False
    ),
    # overflow_rejected
    (
        lambda _: not any(
            (
                exact_python_int(seed) and seed >= 2**32 - _['offset']
                for seed in _['seeds']
            ),
        )
        or _['result'] is False
    ),
)


_DEAL_POLICY_03: Final[DealPolicyValidSeedValues] = (
    DealPolicyValidSeedValues(*_DEAL_ARGS_03)
)


@deal.pre(_DEAL_POLICY_03.seed_collection)
@deal.pre(_DEAL_POLICY_03.integer_offset)
@deal.pre(_DEAL_POLICY_03.offset_range)
@deal.post(_DEAL_POLICY_03.boolean_result)
@deal.raises()
@deal.has()
# Deal supplies result by keyword; the required keyword-only parameter
# retains omitted, positional and keyword offset call styles.
# Acceptance and rejection domains are checked independently; empty
# collections are vacuously valid here (replicate count is a graph rule).
@deal.ensure(_DEAL_POLICY_03.empty_accepted)
@deal.ensure(_DEAL_POLICY_03.valid_family_accepted)
@deal.ensure(_DEAL_POLICY_03.bool_rejected)
@deal.ensure(_DEAL_POLICY_03.float_rejected)
@deal.ensure(_DEAL_POLICY_03.subclass_rejected)
@deal.ensure(_DEAL_POLICY_03.text_rejected)
@deal.ensure(_DEAL_POLICY_03.other_rejected)
@deal.ensure(_DEAL_POLICY_03.negative_rejected)
@deal.ensure(_DEAL_POLICY_03.overflow_rejected)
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

    input: _PolicyValidator3
    record: _PolicyValidator3
    seed_count: _PolicyValidator4
    integer: _PolicyValidator4
    unique: _PolicyValidator4
    lower: _PolicyValidator4
    upper: _PolicyValidator4
    hash_width: _PolicyValidator4
    hash_digits: _PolicyValidator4
    ascii: _PolicyValidator5
    header: _PolicyValidator5
    order: _PolicyValidator5
    content_hash: _PolicyValidator5


_DEAL_ARGS_04: Final[
    tuple[
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator5,
        _PolicyValidator5,
    ]
] = (
    # input
    (lambda raw: isinstance(raw, bytes)),
    # record
    (lambda result: isinstance(result, RandomSeedCatalog)),
    # seed_count
    (lambda result: len(result.seeds) == RANDOM_SEED_COUNT),
    # integer
    (
        lambda result: all(exact_python_int(seed) for seed in result.seeds)
    ),
    # unique
    (lambda result: len(set(result.seeds)) == len(result.seeds)),
    # lower
    (lambda result: all(seed >= 0 for seed in result.seeds)),
    # upper
    (
        lambda result: all(
            (seed < 2**32 - _MAX_SEED_OFFSET for seed in result.seeds),
        )
    ),
    # hash_width
    (lambda result: len(result.sha256) == 64),
    # hash_digits
    (
        lambda result: all(
            (digit in '0123456789abcdef' for digit in result.sha256),
        )
    ),
    # ascii
    (lambda raw, result: raw.isascii()),
    # header
    (
        lambda raw, result: raw.decode('ascii').splitlines()[0]
        == RANDOM_SEED_HEADER
    ),
    # order
    (
        lambda raw, result: result.seeds
        == tuple(
            (
                int(token)
                for token in ' '.join(
                    raw.decode('ascii').splitlines()[1:],
                ).split()
            ),
        )
    ),
    # content_hash
    (
        lambda raw, result: result.sha256
        == hashlib.sha256(raw).hexdigest()
    ),
)


_DEAL_POLICY_04: Final[DealPolicyParseRandomSeeds] = (
    DealPolicyParseRandomSeeds(*_DEAL_ARGS_04)
)


@deal.pre(_DEAL_POLICY_04.input)
@deal.post(_DEAL_POLICY_04.record)
@deal.post(_DEAL_POLICY_04.seed_count)
@deal.post(_DEAL_POLICY_04.integer)
@deal.post(_DEAL_POLICY_04.unique)
@deal.post(_DEAL_POLICY_04.lower)
@deal.post(_DEAL_POLICY_04.upper)
@deal.post(_DEAL_POLICY_04.hash_width)
@deal.post(_DEAL_POLICY_04.hash_digits)
@deal.ensure(_DEAL_POLICY_04.ascii)
@deal.ensure(_DEAL_POLICY_04.header)
@deal.ensure(_DEAL_POLICY_04.order)
@deal.ensure(_DEAL_POLICY_04.content_hash)
@deal.raises(ValueError)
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

"""Shared finite-real validation and reproducible simulation seed inputs.

This canonical predicate deliberately rejects booleans (Python subclasses
bool from int), nonnumeric objects, NaN, infinities, and unrepresentably
large integers. It never coerces a string to a real number. The contract
conditions document the precise rejection boundary; source ownership is
central so specialized scripts cannot silently diverge.
"""

# A Dask worker's async communication thread shares this process; explicit
# transport permission avoids Deal's process-wide socket monkeypatch.
from typing import TypedDict
from collections.abc import Callable
from typing import Final
import hashlib
import math
from pathlib import Path
from collections.abc import Collection, Mapping
from typing import NamedTuple, TypeGuard

import deal


# Typed predicates for finite_real; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
_R72_CHECK_FINITE_REAL_POST_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, bool)
)

_R72_CHECK_FINITE_REAL_ENSURE_04: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not result
    or isinstance(value, (int, float))
    and not isinstance(value, bool)
)

_R72_CHECK_FINITE_REAL_ENSURE_05: Final[
    Callable[[object, bool], bool | str]
] = lambda value, result: not result or (
    isinstance(value, (int, float)) and -math.inf < value < math.inf
)

_R72_CHECK_FINITE_REAL_ENSURE_06: Final[
    Callable[[object, bool], bool | str]
] = (lambda value, result: not isinstance(value, bool) or result is False)

_R72_CHECK_FINITE_REAL_ENSURE_07: Final[
    Callable[[object, bool], bool | str]
] = (lambda value, result: isinstance(value, (int, float)) or result is False)

_R72_CHECK_FINITE_REAL_ENSURE_08: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not isinstance(value, float)
    or not math.isnan(value)
    or result is False
)

_R72_CHECK_FINITE_REAL_ENSURE_09: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not isinstance(value, float)
    or value != math.inf
    or result is False
)

_R72_CHECK_FINITE_REAL_ENSURE_10: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not isinstance(value, float)
    or value != -math.inf
    or result is False
)

_R72_CHECK_FINITE_REAL_ENSURE_11: Final[
    Callable[[object, bool], bool | str]
] = lambda value, result: not isinstance(
    value, float,
) or result is math.isfinite(
    value,
)

_R72_CHECK_FINITE_REAL_ENSURE_12: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value.bit_length() <= 1023
    )
    or result is True
)

_R72_CHECK_FINITE_REAL_ENSURE_13: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value.bit_length() >= 1026
    )
    or result is False
)

_R72_CHECK_FINITE_REAL_ENSURE_14: Final[
    Callable[[object, bool], bool | str]
] = (lambda value, result: not isinstance(value, complex) or result is False)

_R72_CHECK_FINITE_REAL_ENSURE_15: Final[
    Callable[[object, bool], bool | str]
] = (
    lambda value, result: not isinstance(value, (str, bytes, bytearray))
    or result is False
)


@deal.post(_R72_CHECK_FINITE_REAL_POST_01)
@deal.has()
@deal.raises()
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_04)
# A successful result implies a numeric input; check this locally rather
# than depending on another decorator to narrow an arbitrary object.
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_05)
# Explicitly guard each non-finite input category, including the Boolean
# subclass of int, without strengthening finite numeric input preconditions.
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_06)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_07)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_08)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_09)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_10)
# A finite float is accepted exactly; numeric integer boundaries are
# independently specified so Python's float-conversion overflow cannot
# silently turn a large integer into a valid report observation.
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_11)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_12)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_13)
# Distinct unsupported input families must never be coerced into a real.
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_14)
@deal.ensure(_R72_CHECK_FINITE_REAL_ENSURE_15)
def finite_real(value: object) -> TypeGuard[int | float]:
    """Recognize only finite Python real numbers within the numerical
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
_R72_CHECK_VALID_SEED_VALUES_POST_04: Final[Callable[[bool], bool | str]] = (
    lambda result: type(result) is bool
)


# Typed predicates for valid_seed_values; input and result types mirror
# its signature.
# Deal binds defaults and keyword arguments into the exact
# short-signature record.
class _R75Bound_valid_seed_values_pre(TypedDict):
    """Exact bound pre argument record for valid_seed_values."""

    seeds: Collection[object]
    offset: int


_R75_CHECK_VALID_SEED_VALUES_PRE_01: Final[
    Callable[[Mapping[str, object]], bool | str]
] = lambda _: (isinstance(_['seeds'], Collection))

_R75_CHECK_VALID_SEED_VALUES_PRE_02: Final[
    Callable[[_R75Bound_valid_seed_values_pre], bool | str]
] = lambda _: (type(_['offset']) is int)

_R75_CHECK_VALID_SEED_VALUES_PRE_03: Final[
    Callable[[_R75Bound_valid_seed_values_pre], bool | str]
] = lambda _: (0 <= _['offset'] < 2**32)


class _R75Bound_valid_seed_values_ensure(TypedDict):
    """Exact bound ensure argument record for valid_seed_values."""

    seeds: Collection[object]
    offset: int
    result: bool


_R75_CHECK_VALID_SEED_VALUES_ENSURE_07: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (len(_['seeds']) != 0 or _['result'] is True)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_08: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    len(_['seeds']) == 0
    or not all(
        type(seed) is int and 0 <= seed < 2**32 - _['offset']
        for seed in _['seeds']
    )
    or _['result'] is True
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_09: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(type(seed) is bool for seed in _['seeds']) or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_10: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(isinstance(seed, float) for seed in _['seeds'])
    or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_11: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(
        isinstance(seed, int) and type(seed) not in (int, bool)
        for seed in _['seeds']
    )
    or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_12: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(isinstance(seed, (str, bytes, bytearray)) for seed in _['seeds'])
    or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_13: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(
        not isinstance(seed, (int, float, str, bytes, bytearray))
        for seed in _['seeds']
    )
    or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_14: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(type(seed) is int and seed < 0 for seed in _['seeds'])
    or _['result'] is False
)

_R75_CHECK_VALID_SEED_VALUES_ENSURE_15: Final[
    Callable[[_R75Bound_valid_seed_values_ensure], bool | str]
] = lambda _: (
    not any(
        type(seed) is int and seed >= 2**32 - _['offset']
        for seed in _['seeds']
    )
    or _['result'] is False
)


@deal.pre(_R75_CHECK_VALID_SEED_VALUES_PRE_01)
@deal.pre(_R75_CHECK_VALID_SEED_VALUES_PRE_02)
@deal.pre(_R75_CHECK_VALID_SEED_VALUES_PRE_03)
@deal.post(_R72_CHECK_VALID_SEED_VALUES_POST_04)
@deal.raises()
@deal.has()
# Deal supplies result by keyword; the required keyword-only parameter
# retains omitted, positional and keyword offset call styles.
# Acceptance and rejection domains are checked independently; empty
# collections are vacuously valid here (replicate count is a graph rule).
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_07)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_08)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_09)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_10)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_11)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_12)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_13)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_14)
@deal.ensure(_R75_CHECK_VALID_SEED_VALUES_ENSURE_15)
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
        type(seed) is int and 0 <= seed < 2**32 - offset for seed in seeds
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


# Inspect the raw input and the concrete result independently. The header
# identifies the supplied source; no claim about cryptographic randomness
# or statistical independence follows from the file or its digest.
_SEED_CATALOG_INPUT: Final[Callable[[object], bool]] = lambda raw: isinstance(
    raw, bytes,
)
_SEED_CATALOG_RECORD: Final[Callable[[object], bool]] = (
    lambda result: isinstance(result, RandomSeedCatalog)
)
_SEED_CATALOG_COUNT: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: len(result.seeds) == RANDOM_SEED_COUNT
)
_SEED_CATALOG_INTEGER: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: all(type(seed) is int for seed in result.seeds)
)
_SEED_CATALOG_UNIQUE: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: len(set(result.seeds)) == len(result.seeds)
)
_SEED_CATALOG_LOWER: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: all(seed >= 0 for seed in result.seeds)
)
_SEED_CATALOG_UPPER: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: all(
        seed < 2**32 - _MAX_SEED_OFFSET for seed in result.seeds
    )
)
_SEED_CATALOG_HASH_WIDTH: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: len(result.sha256) == 64
)
_SEED_CATALOG_HASH_DIGITS: Final[Callable[[RandomSeedCatalog], bool]] = (
    lambda result: all(digit in '0123456789abcdef' for digit in result.sha256)
)
_SEED_CATALOG_ASCII: Final[Callable[[bytes, RandomSeedCatalog], bool]] = (
    lambda raw, result: raw.isascii()
)
_SEED_CATALOG_HEADER: Final[Callable[[bytes, RandomSeedCatalog], bool]] = (
    lambda raw, result: raw.decode('ascii').splitlines()[0]
    == RANDOM_SEED_HEADER
)
_SEED_CATALOG_ORDER: Final[Callable[[bytes, RandomSeedCatalog], bool]] = (
    lambda raw, result: result.seeds
    == tuple(
        int(token)
        for token in ' '.join(raw.decode('ascii').splitlines()[1:]).split()
    )
)
_SEED_CATALOG_CONTENT_HASH: Final[
    Callable[[bytes, RandomSeedCatalog], bool]
] = (lambda raw, result: result.sha256 == hashlib.sha256(raw).hexdigest())


@deal.pre(_SEED_CATALOG_INPUT)
@deal.post(_SEED_CATALOG_RECORD)
@deal.post(_SEED_CATALOG_COUNT)
@deal.post(_SEED_CATALOG_INTEGER)
@deal.post(_SEED_CATALOG_UNIQUE)
@deal.post(_SEED_CATALOG_LOWER)
@deal.post(_SEED_CATALOG_UPPER)
@deal.post(_SEED_CATALOG_HASH_WIDTH)
@deal.post(_SEED_CATALOG_HASH_DIGITS)
@deal.ensure(_SEED_CATALOG_ASCII)
@deal.ensure(_SEED_CATALOG_HEADER)
@deal.ensure(_SEED_CATALOG_ORDER)
@deal.ensure(_SEED_CATALOG_CONTENT_HASH)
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

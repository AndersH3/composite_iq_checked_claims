"""Shared finite-real validation used by all three report validators.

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
import math
from collections.abc import Collection
from typing import TypeGuard

import deal


# Typed predicates for finite_real; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# Runtime return-class validation must be able to inspect an arbitrary object.
_r72_check_finite_real_post_01: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, bool)
)

_r72_check_finite_real_ensure_04: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result: not result or isinstance(value, (int, float)) and not isinstance(value, bool)
)

_r72_check_finite_real_ensure_05: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result: not result or
             (isinstance(value, (int, float)) and -math.inf < value < math.inf)
)

_r72_check_finite_real_ensure_06: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result: not isinstance(value, bool) or result is False
)

_r72_check_finite_real_ensure_07: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result: isinstance(value, (int, float)) or result is False
)

_r72_check_finite_real_ensure_08: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, float) or not math.isnan(value) or result is False
)

_r72_check_finite_real_ensure_09: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, float) or value != math.inf or result is False
)

_r72_check_finite_real_ensure_10: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, float) or value != -math.inf or result is False
)

_r72_check_finite_real_ensure_11: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, float) or result is math.isfinite(value)
)

_r72_check_finite_real_ensure_12: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not (isinstance(value, int) and not isinstance(value, bool)
                  and value.bit_length() <= 1023) or result is True
)

_r72_check_finite_real_ensure_13: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not (isinstance(value, int) and not isinstance(value, bool)
                  and value.bit_length() >= 1026) or result is False
)

_r72_check_finite_real_ensure_14: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, complex) or result is False
)

_r72_check_finite_real_ensure_15: Final[Callable[[object, bool], bool | str]] = (
    lambda value, result:
             not isinstance(value, (str, bytes, bytearray)) or result is False
)

@deal.post(_r72_check_finite_real_post_01)
@deal.has()
@deal.raises()
@deal.ensure(_r72_check_finite_real_ensure_04)
# A successful result implies a numeric input; check this locally rather
# than depending on another decorator to narrow an arbitrary object.
@deal.ensure(_r72_check_finite_real_ensure_05)
# Explicitly guard each non-finite input category, including the Boolean
# subclass of int, without strengthening finite numeric input preconditions.
@deal.ensure(_r72_check_finite_real_ensure_06)
@deal.ensure(_r72_check_finite_real_ensure_07)
@deal.ensure(_r72_check_finite_real_ensure_08)
@deal.ensure(_r72_check_finite_real_ensure_09)
@deal.ensure(_r72_check_finite_real_ensure_10)
# A finite float is accepted exactly; numeric integer boundaries are
# independently specified so Python's float-conversion overflow cannot
# silently turn a large integer into a valid report observation.
@deal.ensure(_r72_check_finite_real_ensure_11)
@deal.ensure(_r72_check_finite_real_ensure_12)
@deal.ensure(_r72_check_finite_real_ensure_13)
# Distinct unsupported input families must never be coerced into a real.
@deal.ensure(_r72_check_finite_real_ensure_14)
@deal.ensure(_r72_check_finite_real_ensure_15)
def finite_real(value: object) -> TypeGuard[int | float]:
    """Recognize only finite Python real numbers within the numerical working range.
    
    Reject booleans despite their integer subclass, strings, NaN, and both infinities.
    Handle integer-to-float overflow without coercing untrusted values into valid evidence.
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
# Typed predicates for valid_seed_values; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
_r72_check_valid_seed_values_post_04: Final[Callable[[bool], bool | str]] = (
    lambda result: type(result) is bool
)

# Typed predicates for valid_seed_values; input and result types mirror its signature.
# Deal binds defaults and keyword arguments into the exact short-signature record.
class _R75Bound_valid_seed_values_pre(TypedDict):
    """Exact bound pre argument record for valid_seed_values."""
    seeds: Collection[object]
    offset: int


_r75_check_valid_seed_values_pre_01: Final[Callable[[_R75Bound_valid_seed_values_pre], bool | str]] = (
    lambda _: (isinstance(_['seeds'], Collection)
)
)

_r75_check_valid_seed_values_pre_02: Final[Callable[[_R75Bound_valid_seed_values_pre], bool | str]] = (
    lambda _: (type(_['offset']) is int
)
)

_r75_check_valid_seed_values_pre_03: Final[Callable[[_R75Bound_valid_seed_values_pre], bool | str]] = (
    lambda _: (0 <= _['offset'] < 2**32
)
)

class _R75Bound_valid_seed_values_ensure(TypedDict):
    """Exact bound ensure argument record for valid_seed_values."""
    seeds: Collection[object]
    offset: int
    result: bool


_r75_check_valid_seed_values_ensure_07: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (len(_['seeds']) != 0 or _['result'] is True
)
)

_r75_check_valid_seed_values_ensure_08: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (len(_['seeds']) == 0 or not all(type(seed) is int and 0 <= seed < 2**32 - _['offset']
                                  for seed in _['seeds']) or _['result'] is True
)
)

_r75_check_valid_seed_values_ensure_09: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(type(seed) is bool for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_10: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(isinstance(seed, float) for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_11: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(isinstance(seed, int) and type(seed) not in (int, bool)
                     for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_12: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(isinstance(seed, (str, bytes, bytearray))
                     for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_13: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(not isinstance(seed, (int, float, str, bytes, bytearray))
                     for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_14: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(type(seed) is int and seed < 0 for seed in _['seeds']) or _['result'] is False
)
)

_r75_check_valid_seed_values_ensure_15: Final[Callable[[_R75Bound_valid_seed_values_ensure], bool | str]] = (
    lambda _: (not any(type(seed) is int and seed >= 2**32 - _['offset']
                     for seed in _['seeds']) or _['result'] is False
)
)

@deal.pre(_r75_check_valid_seed_values_pre_01)
@deal.pre(_r75_check_valid_seed_values_pre_02)
@deal.pre(_r75_check_valid_seed_values_pre_03)
@deal.post(_r72_check_valid_seed_values_post_04)
@deal.raises()
@deal.has()
# Deal supplies result by keyword; the required keyword-only parameter
# retains omitted, positional and keyword offset call styles.
# Acceptance and rejection domains are checked independently; empty
# collections are vacuously valid here (replicate count is a graph rule).
@deal.ensure(_r75_check_valid_seed_values_ensure_07)
@deal.ensure(_r75_check_valid_seed_values_ensure_08)
@deal.ensure(_r75_check_valid_seed_values_ensure_09)
@deal.ensure(_r75_check_valid_seed_values_ensure_10)
@deal.ensure(_r75_check_valid_seed_values_ensure_11)
@deal.ensure(_r75_check_valid_seed_values_ensure_12)
@deal.ensure(_r75_check_valid_seed_values_ensure_13)
@deal.ensure(_r75_check_valid_seed_values_ensure_14)
@deal.ensure(_r75_check_valid_seed_values_ensure_15)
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
    return all(type(seed) is int and 0 <= seed < 2**32 - offset
               for seed in seeds)

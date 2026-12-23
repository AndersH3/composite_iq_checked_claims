"""Shared statistical schemas and exact sample identifiers.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import numbers
from collections.abc import Callable, Mapping, Sequence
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
type _PolicyValidator4 = (
    Callable[
        [Mapping[str, object], tuple[int, int, int]], bool | str,
    ]
)


# Validate and normalize stream identifiers at the statistical boundary.
# NumPy Integral values are accepted here and converted to exact Python
# integers; the downstream JSON report projection is deliberately stricter.
# Typed predicates for sample_identifiers: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicySampleIdentifiers(NamedTuple):
    """Immutable named validators for sample identifiers."""

    pre_01: _PolicyValidator1
    pre_02: _PolicyValidator1
    pre_03: _PolicyValidator1
    pre_04: _PolicyValidator1
    post_01: ObjectValidator
    post_02: _PolicyValidator3
    post_03: _PolicyValidator3
    post_04: _PolicyValidator3
    post_05: _PolicyValidator3
    post_06: _PolicyValidator3
    post_07: _PolicyValidator3
    ensure_01: _PolicyValidator4
    ensure_02: _PolicyValidator4
    ensure_03: _PolicyValidator4


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator1, _PolicyValidator1,
        _PolicyValidator1, ObjectValidator, _PolicyValidator3,
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator4,
        _PolicyValidator4, _PolicyValidator4,
    ]
] = (
    # pre_01
    (lambda meta: isinstance(meta, dict)),
    # pre_02
    (lambda meta: 'n_samples' in meta),
    # pre_03
    (lambda meta: 'replicate' in meta),
    # pre_04
    (lambda meta: 'seed' in meta),
    # post_01
    (
        lambda result: isinstance(result, tuple)
        and len(cast(Sequence[object], result)) == 3
    ),
    # post_02
    (lambda result: exact_python_int(result[0])),
    # post_03
    (lambda result: exact_python_int(result[1])),
    # post_04
    (lambda result: exact_python_int(result[2])),
    # post_05
    (lambda result: result[0] >= 2),
    # post_06
    (lambda result: result[1] >= 0),
    # post_07
    (lambda result: result[2] >= 0),
    # ensure_01
    (lambda meta, result: result[0] == meta['n_samples']),
    # ensure_02
    (lambda meta, result: result[1] == meta['replicate']),
    # ensure_03
    (lambda meta, result: result[2] == meta['seed']),
)


_DEAL_POLICY_01: Final[DealPolicySampleIdentifiers] = (
    DealPolicySampleIdentifiers(*_DEAL_ARGS_01)
)


@deal.pre(_DEAL_POLICY_01.pre_01)
@deal.pre(_DEAL_POLICY_01.pre_02)
@deal.pre(_DEAL_POLICY_01.pre_03)
@deal.pre(_DEAL_POLICY_01.pre_04)
@deal.post(_DEAL_POLICY_01.post_01)
@deal.post(_DEAL_POLICY_01.post_02)
@deal.post(_DEAL_POLICY_01.post_03)
@deal.post(_DEAL_POLICY_01.post_04)
@deal.post(_DEAL_POLICY_01.post_05)
@deal.post(_DEAL_POLICY_01.post_06)
@deal.post(_DEAL_POLICY_01.post_07)
@deal.ensure(_DEAL_POLICY_01.ensure_01)
@deal.ensure(_DEAL_POLICY_01.ensure_02)
@deal.ensure(_DEAL_POLICY_01.ensure_03)
@deal.raises(ValueError, TypeError, OverflowError)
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

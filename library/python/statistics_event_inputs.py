"""Normalize event-cell partitions and three theoretical probabilities.

Retain exact Python integer arithmetic and the original real-probability
checks before computing binomial estimates. Researcher/requester:
Anders Hellström; AI-assisted implementation.
"""

import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from typing import Final, NamedTuple, TypedDict

import deal

from library.python.numeric import exact_python_int


class EventCountFields(TypedDict):
    """Exact partition with derived marginal and union count fields."""

    neither: int
    a_only: int
    b_only: int
    both: int
    marginal_a: int
    marginal_b: int
    union_count: int


class EventInputs(EventCountFields):
    """A checked observed partition with its three model probabilities."""

    p_a: float
    p_b: float
    joint: float


type _EventPost = Callable[[EventInputs], bool]
type _EventEnsure = Callable[
    [int, Sequence[object], Mapping[str, object], EventInputs], bool,
]


class DealPolicyEventInputs(NamedTuple):
    """Independent normalized-input and conservation obligations."""

    integer_cells: _EventPost
    nonnegative_cells: _EventPost
    exact_partition: _EventEnsure
    retain_cells: _EventEnsure
    marginal_a: _EventPost
    marginal_b: _EventPost
    union_count: _EventPost
    normalized_a: _EventEnsure
    bounded_a: _EventPost
    bounded_b: _EventPost
    frechet_lower: _EventPost
    frechet_upper: _EventPost
    normalized_b: _EventEnsure
    normalized_joint: _EventEnsure


_DEAL_ARGS_INPUTS: Final[
    tuple[
        _EventPost,
        _EventPost,
        _EventEnsure,
        _EventEnsure,
        _EventPost,
        _EventPost,
        _EventPost,
        _EventEnsure,
        _EventPost,
        _EventPost,
        _EventPost,
        _EventPost,
        _EventEnsure,
        _EventEnsure,
    ]
] = (
    # integer_cells
    lambda result: all(
        exact_python_int(value) for value in (
            result['neither'], result['a_only'],
            result['b_only'], result['both'],
        )
    ),
    # nonnegative_cells
    lambda result: min(
        result['neither'], result['a_only'], result['b_only'], result['both'],
    ) >= 0,
    # exact_partition
    lambda n, counts, meta, result: (
        result['neither'] + result['a_only']
        + result['b_only'] + result['both'] == n
    ),
    # retain_cells
    lambda n, counts, meta, result: (
        tuple(counts) == (
            result['neither'], result['a_only'],
            result['b_only'], result['both'],
        )
    ),
    # marginal_a
    lambda result: (
        result['marginal_a'] == result['a_only'] + result['both']
    ),
    # marginal_b
    lambda result: (
        result['marginal_b'] == result['b_only'] + result['both']
    ),
    # union_count
    lambda result: (
        result['union_count'] == (
            result['a_only'] + result['b_only'] + result['both']
        )
    ),
    # normalized_a
    lambda n, counts, meta, result: (
        isinstance(value := meta['p_a'], numbers.Real)
        and result['p_a'] == float(value)
    ),
    # bounded_a
    lambda result: 0 < result['p_a'] < 1,
    # bounded_b
    lambda result: 0 < result['p_b'] < 1,
    # frechet_lower
    lambda result: (
        max(0, result['p_a'] + result['p_b'] - 1) <= result['joint']
    ),
    # frechet_upper
    lambda result: (
        result['joint'] <= min(result['p_a'], result['p_b'])
    ),
    # normalized_b
    lambda n, counts, meta, result: (
        isinstance(value := meta['p_b'], numbers.Real)
        and result['p_b'] == float(value)
    ),
    # normalized_joint
    lambda n, counts, meta, result: (
        isinstance(value := meta['theory_joint'], numbers.Real)
        and result['joint'] == float(value)
    ),
)


_DEAL_POLICY_INPUTS: Final[DealPolicyEventInputs] = (
    DealPolicyEventInputs(*_DEAL_ARGS_INPUTS)
)


# Contract: Every normalized partition cell has exact built-in integer type.
@deal.post(_DEAL_POLICY_INPUTS.integer_cells)
# Contract: Every normalized partition cell is nonnegative.
@deal.post(_DEAL_POLICY_INPUTS.nonnegative_cells)
# Contract: Four checked cells conserve the declared sample size.
@deal.ensure(_DEAL_POLICY_INPUTS.exact_partition)
# Contract: Count normalization preserves the original four integer values.
@deal.ensure(_DEAL_POLICY_INPUTS.retain_cells)
# Contract: Observed A comprises A-only and joint successes.
@deal.post(_DEAL_POLICY_INPUTS.marginal_a)
# Contract: Observed B comprises B-only and joint successes.
@deal.post(_DEAL_POLICY_INPUTS.marginal_b)
# Contract: Observed union comprises the three non-neither cells.
@deal.post(_DEAL_POLICY_INPUTS.union_count)
# Contract: The model A probability is the binary64 conversion of its input.
@deal.ensure(_DEAL_POLICY_INPUTS.normalized_a)
# Contract: Theoretical A probability is strictly between zero and one.
@deal.post(_DEAL_POLICY_INPUTS.bounded_a)
# Contract: Theoretical B probability is strictly between zero and one.
@deal.post(_DEAL_POLICY_INPUTS.bounded_b)
# Contract: The theoretical joint satisfies its Frechet lower bound.
@deal.post(_DEAL_POLICY_INPUTS.frechet_lower)
# Contract: The theoretical joint cannot exceed either marginal probability.
@deal.post(_DEAL_POLICY_INPUTS.frechet_upper)
# Contract: The model B probability is the binary64 conversion of its input.
@deal.ensure(_DEAL_POLICY_INPUTS.normalized_b)
# Contract: The model joint probability preserves its binary64 input value.
@deal.ensure(_DEAL_POLICY_INPUTS.normalized_joint)
# Contract: Invalid counts or real model values retain the original errors.
@deal.raises(ValueError, TypeError, OverflowError)
# Contract: Permit the Dask worker network effect, with no other I/O.
@deal.has('network')
def event_inputs(
    n: int, counts: Sequence[object], meta: Mapping[str, object],
) -> EventInputs:
    """Validate exact event cells before normalizing the three model values.

    Preserve count and probability evaluation order, exceptions, and the
    integer conservation boundary even when Deal checks are disabled.
    The result groups the original cells and their exact marginal counts.
    """
    cells: list[int] = []
    for count in counts:
        if isinstance(count, bool) or not isinstance(count, numbers.Integral):
            raise ValueError(
                'Four event cells must be a nonnegative integer partition '
                'of the sample',
            )
        exact_count = int(count)
        if not 0 <= exact_count <= n:
            raise ValueError(
                'Four event cells must be a nonnegative integer partition '
                'of the sample',
            )
        cells.append(exact_count)
    if len(cells) != 4 or sum(cells) != n:
        raise ValueError(
            'Four event cells must be a nonnegative integer partition of '
            'the sample',
        )
    probabilities: list[float] = []
    for key in ('p_a', 'p_b', 'theory_joint'):
        value = meta.get(key)
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise ValueError(
                'Theoretical event probabilities must be real numbers',
            )
        probabilities.append(float(value))
    pa, pb, j = probabilities[0], probabilities[1], probabilities[2]
    if (
        not all(math.isfinite(value) for value in (pa, pb, j))
        or not 0 < pa < 1
        or not 0 < pb < 1
        or not max(0, pa + pb - 1) <= j <= min(pa, pb)
    ):
        raise ValueError(
            'Theoretical event probabilities violate their domain',
        )
    return {
        'neither': cells[0],
        'a_only': cells[1],
        'b_only': cells[2],
        'both': cells[3],
        'marginal_a': cells[1] + cells[3],
        'marginal_b': cells[2] + cells[3],
        'union_count': cells[1] + cells[2] + cells[3],
        'p_a': pa,
        'p_b': pb,
        'joint': j,
    }

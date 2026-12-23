"""Observed event probabilities and conditional confidence intervals.

Preserve the contracted statistical calculations and original numerical
expressions; this module is part of the canonical statistics package.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import json
import math
import numbers
from collections.abc import Callable, Mapping, Sequence
from typing import Final, NamedTuple, SupportsIndex, TypedDict, cast

import deal
from scipy.stats import binomtest

from library.python.numeric import exact_python_int
from library.python.statistics_schema import (
    EVENT_META,
    TOWERS,
    sample_identifiers,
)


# Preserve the two shared return-shape obligations at the local audit
# boundary: the existing auditor resolves only local named predicates.
class EventReturnShape(NamedTuple):
    """Independent conditional-interval and event metadata shape checks."""

    interval: Callable[[object], bool | str]
    metadata: Callable[[object], bool | str]


_EVENT_SHAPE_ARGS: Final[
    tuple[Callable[[object], bool | str], Callable[[object], bool | str]]
] = (
    lambda result: isinstance(result, tuple)
    and len(cast(Sequence[object], result)) == 3,
    lambda result: isinstance(result, dict)
    and isinstance(cast(Mapping[object, object], result)['_meta'], dict),
)
_EVENT_SHAPE: Final[EventReturnShape] = EventReturnShape(*_EVENT_SHAPE_ARGS)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator10 = Callable[[int, int], bool | str]
type _PolicyValidator11 = (
    Callable[
        [int, int, tuple[float, float, float] | tuple[None, None, None]],
        bool | str,
    ]
)
type _PolicyValidator12 = (
    Callable[
        [int, int, tuple[float | None, float | None, float | None]],
        bool | str,
    ]
)


# The same selected-denominator calculation applies in both directions.
# A zero denominator has no conditional probability or confidence interval.
# Typed predicates for conditional_wilson: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyConditionalWilson(NamedTuple):
    """Immutable named validators for conditional wilson."""

    pre_01: _PolicyValidator10
    pre_02: _PolicyValidator10
    pre_03: _PolicyValidator10
    pre_04: _PolicyValidator10
    ensure_01: _PolicyValidator11
    ensure_02: _PolicyValidator11
    ensure_03: _PolicyValidator11
    ensure_04: _PolicyValidator12
    ensure_05: _PolicyValidator12
    ensure_06: _PolicyValidator11
    ensure_07: _PolicyValidator11
    ensure_08: _PolicyValidator11


_DEAL_ARGS_07: Final[
    tuple[
        _PolicyValidator10, _PolicyValidator10, _PolicyValidator10,
        _PolicyValidator10, _PolicyValidator11, _PolicyValidator11,
        _PolicyValidator11, _PolicyValidator12, _PolicyValidator12,
        _PolicyValidator11, _PolicyValidator11, _PolicyValidator11,
    ]
] = (
    # pre_01
    (lambda both, selected: exact_python_int(both)),
    # pre_02
    (lambda both, selected: exact_python_int(selected)),
    # pre_03
    (lambda both, selected: both >= 0),
    # pre_04
    (lambda both, selected: both <= selected),
    # ensure_01
    (
        lambda both, selected, result: selected != 0
        or result == (None, None, None)
    ),
    # ensure_02
    (
        lambda both, selected, result: selected == 0
        or result[0] == both / selected
    ),
    # ensure_03
    (
        lambda both, selected, result: selected == 0
        or all(isinstance(value, float) for value in result)
    ),
    # ensure_04
    (
        lambda both, selected, result: selected == 0
        or (
            result[1] is not None
            and result[0] is not None
            and (0 <= result[1] <= result[0])
        )
    ),
    # ensure_05
    (
        lambda both, selected, result: selected == 0
        or (
            result[0] is not None
            and result[2] is not None
            and (result[0] <= result[2] <= 1)
        )
    ),
    # ensure_06
    (
        lambda both, selected, result: selected == 0
        or both != 0
        or result[1] == 0
    ),
    # ensure_07
    (
        lambda both, selected, result: selected == 0
        or both != selected
        or result[2] == 1
    ),
    # ensure_08
    (
        lambda both, selected, result: selected == 0
        or both != 0
        or (result[2] is not None and result[2] > 0)
    ),
)


_DEAL_POLICY_07: Final[DealPolicyConditionalWilson] = (
    DealPolicyConditionalWilson(*_DEAL_ARGS_07)
)


@deal.pre(_DEAL_POLICY_07.pre_01)
@deal.pre(_DEAL_POLICY_07.pre_02)
@deal.pre(_DEAL_POLICY_07.pre_03)
@deal.pre(_DEAL_POLICY_07.pre_04)
@deal.post(_EVENT_SHAPE.interval)
@deal.ensure(_DEAL_POLICY_07.ensure_01)
@deal.ensure(_DEAL_POLICY_07.ensure_02)
@deal.ensure(_DEAL_POLICY_07.ensure_03)
# Bounds must independently establish defined endpoints before comparing
# them. A prior decorator cannot narrow the result inside this validator.
@deal.ensure(_DEAL_POLICY_07.ensure_04)
@deal.ensure(_DEAL_POLICY_07.ensure_05)
@deal.ensure(_DEAL_POLICY_07.ensure_06)
@deal.ensure(_DEAL_POLICY_07.ensure_07)
@deal.ensure(_DEAL_POLICY_07.ensure_08)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def conditional_wilson(
    both: int, selected: int,
) -> tuple[float, float, float] | tuple[None, None, None]:
    """Return the conditional rate and pointwise 95 percent Wilson bounds.

    The number selected by the conditioning event is the binomial
    denominator, not the full simulation size. SciPy supplies the bounds;
    an empty conditioning event returns three undefined values.
    """
    if not selected:
        return None, None, None
    interval = binomtest(both, selected).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    return both / selected, float(interval.low), float(interval.high)


class EventEstimates(TypedDict):
    """Derived event statistics independent of arbitrary case metadata.

    Counts are exact Python integers. Conditional probabilities and phi
    are None when their denominators vanish. The public summary retains
    these fields in the historical flat record.
    """

    neither: int
    a_only: int
    b_only: int
    both: int
    marginal_a: int
    marginal_b: int
    union_count: int
    joint: float
    union: float
    theory_union: float
    joint_low: float
    joint_high: float
    union_low: float
    union_high: float
    exact_joint_low: float
    exact_joint_high: float
    conditional_b_given_a: float | None
    conditional_a_given_b: float | None
    conditional_b_given_a_low: float | None
    conditional_b_given_a_high: float | None
    conditional_a_given_b_low: float | None
    conditional_a_given_b_high: float | None
    theory_conditional_b_given_a: float
    theory_conditional_a_given_b: float
    phi: float | None
    theory_phi: float
    mean_error_se: float


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator13 = (
    Callable[[int, Sequence[object], Mapping[str, object]], bool | str]
)
type _PolicyValidator14 = (
    Callable[
        [int, Sequence[object], Mapping[str, object], EventEstimates],
        bool | str,
    ]
)
type _PolicyValidator15 = Callable[[EventEstimates], bool | str]


# The typed numerical kernel neither reads nor rewrites provenance.
# Typed predicates for event_estimates: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyEventEstimates(NamedTuple):
    """Immutable named validators for event estimates."""

    pre_01: _PolicyValidator13
    pre_02: _PolicyValidator13
    pre_03: _PolicyValidator13
    pre_04: _PolicyValidator13
    ensure_01: _PolicyValidator14
    post_01: _PolicyValidator15
    post_02: _PolicyValidator15
    post_03: _PolicyValidator15
    post_04: _PolicyValidator15
    ensure_02: _PolicyValidator14
    ensure_03: _PolicyValidator14
    post_05: _PolicyValidator15
    post_06: _PolicyValidator15
    post_07: _PolicyValidator15
    post_08: _PolicyValidator15
    post_09: _PolicyValidator15
    post_10: _PolicyValidator15


_DEAL_ARGS_08: Final[
    tuple[
        _PolicyValidator13, _PolicyValidator13, _PolicyValidator13,
        _PolicyValidator13, _PolicyValidator14, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15, _PolicyValidator15,
        _PolicyValidator14, _PolicyValidator14, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15, _PolicyValidator15,
        _PolicyValidator15, _PolicyValidator15,
    ]
] = (
    # pre_01
    (lambda n, counts, meta: exact_python_int(n) and n >= 2),
    # pre_02
    (
        lambda n, counts, meta: isinstance(counts, (tuple, list))
        and len(counts) == 4
    ),
    # pre_03
    (lambda n, counts, meta: isinstance(meta, dict)),
    # pre_04
    (
        lambda n, counts, meta: {'p_a', 'p_b', 'theory_joint'} <= meta.keys()
    ),
    # ensure_01
    (
        lambda n, counts, meta, result: result['neither']
        + result['a_only']
        + result['b_only']
        + result['both']
        == n
    ),
    # post_01
    (
        lambda result: min(
            result['neither'],
            result['a_only'],
            result['b_only'],
            result['both'],
        )
        >= 0
    ),
    # post_02
    (
        lambda result: result['marginal_a']
        == result['a_only'] + result['both']
    ),
    # post_03
    (
        lambda result: result['marginal_b']
        == result['b_only'] + result['both']
    ),
    # post_04
    (
        lambda result: result['union_count']
        == result['a_only'] + result['b_only'] + result['both']
    ),
    # ensure_02
    (
        lambda n, counts, meta, result: result['joint'] == result['both'] / n
    ),
    # ensure_03
    (
        lambda n, counts, meta, result: result['union']
        == result['union_count'] / n
    ),
    # post_05
    (
        lambda result: 0
        <= result['joint_low']
        <= result['joint']
        <= result['joint_high']
        <= 1
    ),
    # post_06
    (
        lambda result: 0
        <= result['union_low']
        <= result['union']
        <= result['union_high']
        <= 1
    ),
    # post_07
    (
        lambda result: 0
        <= result['exact_joint_low']
        <= result['joint']
        <= result['exact_joint_high']
        <= 1
    ),
    # post_08
    (
        lambda result: result['marginal_a'] != 0
        or result['conditional_b_given_a'] is None
    ),
    # post_09
    (
        lambda result: result['marginal_b'] != 0
        or result['conditional_a_given_b'] is None
    ),
    # post_10
    (lambda result: result['mean_error_se'] >= 0),
)


_DEAL_POLICY_08: Final[DealPolicyEventEstimates] = (
    DealPolicyEventEstimates(*_DEAL_ARGS_08)
)


@deal.pre(_DEAL_POLICY_08.pre_01)
@deal.pre(_DEAL_POLICY_08.pre_02)
@deal.pre(_DEAL_POLICY_08.pre_03)
@deal.pre(_DEAL_POLICY_08.pre_04)
@deal.ensure(_DEAL_POLICY_08.ensure_01)
@deal.post(_DEAL_POLICY_08.post_01)
@deal.post(_DEAL_POLICY_08.post_02)
@deal.post(_DEAL_POLICY_08.post_03)
@deal.post(_DEAL_POLICY_08.post_04)
@deal.ensure(_DEAL_POLICY_08.ensure_02)
@deal.ensure(_DEAL_POLICY_08.ensure_03)
@deal.post(_DEAL_POLICY_08.post_05)
@deal.post(_DEAL_POLICY_08.post_06)
@deal.post(_DEAL_POLICY_08.post_07)
@deal.post(_DEAL_POLICY_08.post_08)
@deal.post(_DEAL_POLICY_08.post_09)
@deal.post(_DEAL_POLICY_08.post_10)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
def event_estimates(
    n: int,
    counts: Sequence[object],
    meta: Mapping[str, object],
) -> EventEstimates:
    """Compute statistics from validated count cells and probabilities.

    Compute event statistics from validated integer cells and real
    probabilities.

    Validate the partition before any interval or rate calculation. Reuse
    SciPy for Wilson and exact binomial bounds and the common conditional
    helper for both directions. Preserve the original floating operation
    order and exact integer conservation checks.
    """
    # Mixed signed and unsigned NumPy scalars can promote a sum to float.
    # Validate each cell before converting, and sum only exact Python integers.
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
    # Model probabilities must be real values, not coercible text.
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
    neither, aonly, bonly, both = cells[0], cells[1], cells[2], cells[3]
    na, nb, nu = aonly + both, bonly + both, aonly + bonly + both
    joint, union, theory_union = both / n, nu / n, pa + pb - j
    jci = binomtest(both, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    uci = binomtest(nu, n).proportion_ci(
        confidence_level=0.95, method='wilson',
    )
    exact = binomtest(both, n).proportion_ci(
        confidence_level=0.95, method='exact',
    )
    b_given_a, a_low, a_high = conditional_wilson(both, na)
    a_given_b, b_low, b_high = conditional_wilson(both, nb)
    empirical_denominator = math.sqrt(
        (na / n) * (1 - na / n) * (nb / n) * (1 - nb / n),
    )
    errors: list[float] = []
    for observed, expected in ((joint, j), (union, theory_union)):
        se = math.sqrt(expected * (1 - expected) / n)
        if not se and abs(observed - expected) > 1e-12:
            raise ValueError(
                'A deterministic event probability has inconsistent counts',
            )
        errors.append(abs(observed - expected) / se if se else 0.0)
    return {
        'neither': neither,
        'a_only': aonly,
        'b_only': bonly,
        'both': both,
        'marginal_a': na,
        'marginal_b': nb,
        'union_count': nu,
        'joint': joint,
        'union': union,
        'theory_union': theory_union,
        'joint_low': float(jci.low),
        'joint_high': float(jci.high),
        'union_low': float(uci.low),
        'union_high': float(uci.high),
        'exact_joint_low': float(exact.low),
        'exact_joint_high': float(exact.high),
        'conditional_b_given_a': b_given_a,
        'conditional_a_given_b': a_given_b,
        'conditional_b_given_a_low': a_low,
        'conditional_b_given_a_high': a_high,
        'conditional_a_given_b_low': b_low,
        'conditional_a_given_b_high': b_high,
        'theory_conditional_b_given_a': j / pa,
        'theory_conditional_a_given_b': j / pb,
        'phi': (
            (joint - na * nb / (n * n)) / empirical_denominator
            if empirical_denominator
            else None
        ),
        'theory_phi': (j - pa * pb) / math.sqrt(pa * (1 - pa) * pb * (1 - pb)),
        'mean_error_se': max(errors),
    }


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator16 = (
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex]], bool | str,
    ]
)
type _PolicyValidator17 = (
    Callable[
        [Mapping[str, object], Sequence[SupportsIndex], dict[str, object]],
        bool | str,
    ]
)
type EventRecordValidator = Callable[[dict[str, object]], bool | str]


# Typed predicates for event_result: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyEventResult(NamedTuple):
    """Immutable named validators for event result."""

    pre_01: _PolicyValidator16
    pre_02: _PolicyValidator16
    pre_03: _PolicyValidator16
    ensure_01: _PolicyValidator17
    ensure_02: _PolicyValidator17
    ensure_03: _PolicyValidator17
    post_02: EventRecordValidator
    post_03: EventRecordValidator
    ensure_04: _PolicyValidator17
    ensure_05: _PolicyValidator17
    post_04: EventRecordValidator
    post_05: EventRecordValidator


_DEAL_ARGS_09: Final[
    tuple[
        _PolicyValidator16, _PolicyValidator16, _PolicyValidator16,
        _PolicyValidator17, _PolicyValidator17, _PolicyValidator17,
        EventRecordValidator, EventRecordValidator, _PolicyValidator17,
        _PolicyValidator17, EventRecordValidator, EventRecordValidator,
    ]
] = (
    # pre_01
    (
        lambda meta, counts: isinstance(meta, dict)
        and meta.keys() >= EVENT_META
    ),
    # pre_02
    (lambda meta, counts: meta['project'] == TOWERS),
    # pre_03
    (
        lambda meta, counts: isinstance(counts, (tuple, list))
        and len(counts) == 4
    ),
    # ensure_01
    (
        lambda meta, counts, result: sum(int(count) for count in counts)
        == result['n_samples']
    ),
    # ensure_02
    (
        lambda meta, counts, result: (
            result['neither'],
            result['a_only'],
            result['b_only'],
            result['both'],
        )
        == tuple(counts)
    ),
    # ensure_03
    (
        lambda meta, counts, result: result['joint']
        == int(counts[3]) / sample_identifiers(meta)[0]
    ),
    # post_02
    (
        lambda result: isinstance(result['joint_low'], float)
        and isinstance(result['joint'], float)
        and isinstance(result['joint_high'], float)
        and (
            0
            <= result['joint_low']
            <= result['joint']
            <= result['joint_high']
            <= 1
        )
    ),
    # post_03
    (
        lambda result: isinstance(result['union_low'], float)
        and isinstance(result['union'], float)
        and isinstance(result['union_high'], float)
        and (
            0
            <= result['union_low']
            <= result['union']
            <= result['union_high']
            <= 1
        )
    ),
    # ensure_04
    (
        lambda meta, counts, result: result['conditional_b_given_a']
        == (
            int(counts[3]) / (int(counts[1]) + int(counts[3]))
            if int(counts[1]) + int(counts[3])
            else None
        )
    ),
    # ensure_05
    (
        lambda meta, counts, result: result['conditional_a_given_b']
        == (
            int(counts[3]) / (int(counts[2]) + int(counts[3]))
            if int(counts[2]) + int(counts[3])
            else None
        )
    ),
    # post_04
    (
        lambda result: exact_python_int(result['a_only'])
        and exact_python_int(result['both'])
        and (result['marginal_a'] == result['a_only'] + result['both'])
    ),
    # post_05
    (
        lambda result: exact_python_int(result['b_only'])
        and exact_python_int(result['both'])
        and (result['marginal_b'] == result['b_only'] + result['both'])
    ),
)


_DEAL_POLICY_09: Final[DealPolicyEventResult] = (
    DealPolicyEventResult(*_DEAL_ARGS_09)
)


@deal.pre(_DEAL_POLICY_09.pre_01)
@deal.pre(_DEAL_POLICY_09.pre_02)
@deal.pre(_DEAL_POLICY_09.pre_03)
@deal.post(_EVENT_SHAPE.metadata)
@deal.ensure(_DEAL_POLICY_09.ensure_01)
@deal.ensure(_DEAL_POLICY_09.ensure_02)
@deal.ensure(_DEAL_POLICY_09.ensure_03)
@deal.post(_DEAL_POLICY_09.post_02)
@deal.post(_DEAL_POLICY_09.post_03)
@deal.ensure(_DEAL_POLICY_09.ensure_04)
@deal.ensure(_DEAL_POLICY_09.ensure_05)
@deal.raises(ValueError, TypeError, OverflowError)
@deal.has('network')
@deal.post(_DEAL_POLICY_09.post_04)
@deal.post(_DEAL_POLICY_09.post_05)
def event_result(
    meta: Mapping[str, object],
    counts: Sequence[SupportsIndex],
) -> dict[str, object]:
    """Summarize a four-cell partition using the actual selected denominators.

    An undefined conditional probability is None, never an invented zero. The
    pointwise Wilson intervals use SciPy, and rare-joint exact intervals use
    binomial inversion. Neither interpretation proves pseudorandom normality.
    """
    # Reject a wrong analysis identity even when Deal is disabled.
    if meta.get('project') != TOWERS or not meta.keys() >= EVENT_META:
        raise ValueError(
            'Event metadata must identify the complete Towers case',
        )
    n = sample_identifiers(meta)[0]
    estimates = event_estimates(n, counts, meta)
    row: dict[str, object] = {
        key: (
            int(value)
            if not isinstance(value, bool)
            and isinstance(value, numbers.Integral)
            else float(value) if isinstance(value, numbers.Real) else value
        )
        for key, value in meta.items()
    }
    json.dumps(row, allow_nan=False)
    # Metadata can include additional JSON-compatible fields; advertise the
    # heterogeneous mapping rather than claiming a closed TypedDict schema.
    # Retain the metadata keys, insertion order and flat JSON schema.
    row.update(_meta=dict(row), **estimates)
    return row

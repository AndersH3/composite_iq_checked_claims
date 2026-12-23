"""Finalize block-level sufficient statistics with exact count conservation.

Reference records retain their original schemas. Moment and event
finalizers delegate to the canonical statistical library. Researcher/
requester: Anders Hellström. AI-assisted refactoring.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Final, NamedTuple, TypedDict, cast

import deal

from library.python.moments import MomentSummary, merge_moments
from library.python.numeric import exact_python_int
from library.python.statistics import event_result, moment_result

# Ordered cells correspond to neither, A only, B only, and both.
# Integers are exact sample counts, not estimated probabilities.
EventCounts = tuple[int, int, int, int]


class ReferenceCase(TypedDict):
    """One calibrated or nominal Gaussian admission case for block tasks.

    Each case retains its theoretical joint probability, both marginal
    probabilities, standardized thresholds, and stable report identity.
    """

    case_index: int
    case: str
    label: str
    p_a: float
    p_b: float
    cutoff_a: float
    cutoff_b: float
    theory_joint: float


class ReferenceData(TypedDict):
    """Serializable numerical-reference payload shared by Dask workers.

    The sources record content-addressed calculation inputs. Non-Towers
    projects carry empty case and source lists; Towers carries five cases.
    """

    project: str
    sources: list[dict[str, str]]
    cases: list[ReferenceCase]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator10 = (
    Callable[
        [Mapping[str, object], object, object], bool | str,
    ]
)
type _PolicyValidator11 = (
    Callable[
        [object, object, object, dict[str, object]], bool | str,
    ]
)


# These validators do not index a mapping by the generic MomentKey.
# Unused arguments accept object; used mappings preserve their known types.
# Key-dependent validators below inspect both concrete key schemas.
# The protected generic function still couples its key and block types.
class DealPolicyFinishMoment(NamedTuple):
    """Immutable named validators for finish moment."""

    r78_finish_moment_pre_01: _PolicyValidator10
    r78_finish_moment_pre_02: Callable[
        [
            object,
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            object,
        ],
        bool | str,
    ]
    r78_finish_moment_pre_03: Callable[
        [
            object,
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
        ],
        bool | str,
    ]
    r78_finish_moment_pre_04: _PolicyValidator10
    r78_finish_moment_pre_05: _PolicyValidator10
    r78_finish_moment_ensure_06: Callable[
        [Mapping[str, object], object, object, object], bool | str,
    ]
    r78_finish_moment_ensure_07: _PolicyValidator11
    r78_finish_moment_ensure_08: _PolicyValidator11
    r78_finish_moment_ensure_09: _PolicyValidator11
    r78_finish_moment_ensure_10: _PolicyValidator11
    r78_finish_moment_ensure_11: Callable[
        [Mapping[str, object], object, object, dict[str, object]],
        bool | str,
    ]
    r86_finish_moment_pre_count: Callable[
        [
            Mapping[str, object],
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
        ],
        bool,
    ]
    r86_finish_moment_ensure_rare: Callable[
        [
            Mapping[str, object],
            Sequence[
                Mapping[int, MomentSummary]
                | Mapping[tuple[int, str], MomentSummary]
            ],
            int | tuple[int, str],
            dict[str, object],
        ],
        bool,
    ]


_DEAL_ARGS_04: Final[
    tuple[
        _PolicyValidator10,
        Callable[
            [
                object,
                Sequence[
                    Mapping[int, MomentSummary]
                    | Mapping[tuple[int, str], MomentSummary]
                ],
                object,
            ],
            bool | str,
        ],
        Callable[
            [
                object,
                Sequence[
                    Mapping[int, MomentSummary]
                    | Mapping[tuple[int, str], MomentSummary]
                ],
                int | tuple[int, str],
            ],
            bool | str,
        ],
        _PolicyValidator10, _PolicyValidator10,
        Callable[[Mapping[str, object], object, object, object], bool | str],
        _PolicyValidator11, _PolicyValidator11, _PolicyValidator11,
        _PolicyValidator11,
        Callable[
            [Mapping[str, object], object, object, dict[str, object]],
            bool | str,
        ],
        Callable[
            [
                Mapping[str, object],
                Sequence[
                    Mapping[int, MomentSummary]
                    | Mapping[tuple[int, str], MomentSummary]
                ],
                int | tuple[int, str],
            ],
            bool,
        ],
        Callable[
            [
                Mapping[str, object],
                Sequence[
                    Mapping[int, MomentSummary]
                    | Mapping[tuple[int, str], MomentSummary]
                ],
                int | tuple[int, str],
                dict[str, object],
            ],
            bool,
        ],
    ]
] = (
    # r78_finish_moment_pre_01
    (
        lambda meta, parts, key: isinstance(meta, dict)
        and {'n_samples', 'project', 'theory_mean', 'theory_variance'}
        <= meta.keys()
    ),
    # r78_finish_moment_pre_02
    (
        lambda meta, parts, key: isinstance(parts, list) and bool(parts)
    ),
    # r78_finish_moment_pre_03
    (
        lambda meta, parts, key: all(
            (isinstance(block, dict) and key in block for block in parts),
        )
    ),
    # r78_finish_moment_pre_04
    (
        lambda meta, parts, key: exact_python_int(meta['n_samples'])
        and meta['n_samples'] >= 2
    ),
    # r78_finish_moment_pre_05
    (
        lambda meta, parts, key: isinstance(
            meta['theory_variance'], (int, float),
        )
        and (not isinstance(meta['theory_variance'], bool))
        and (meta['theory_variance'] >= 0)
    ),
    # r78_finish_moment_ensure_06
    (
        lambda meta, parts, key, result: isinstance(result, dict)
        and cast(Mapping[object, object], result)['n_samples']
        == meta['n_samples']
    ),
    # r78_finish_moment_ensure_07
    (
        lambda meta, parts, key, result: all(
            (
                isinstance(value, float) and value >= 0
                for value in (result['variance'], result['mse'])
            ),
        )
    ),
    # r78_finish_moment_ensure_08
    (
        lambda meta, parts, key, result: exact_python_int(result['count2'])
        and exact_python_int(result['count3'])
        and (exact_python_int(result['count_rare']))
        and (result['count2'] >= result['count3'] >= result['count_rare'] >= 0)
    ),
    # r78_finish_moment_ensure_09
    (
        lambda meta, parts, key, result: all(
            (
                isinstance(value, float) and value >= 0
                for value in (result['mean_se'], result['mean_error_se'])
            ),
        )
    ),
    # r78_finish_moment_ensure_10
    (
        lambda meta, parts, key, result: all(
            (
                isinstance(value, float) and math.isfinite(value)
                for value in (result['mean'], result['variance'])
            ),
        )
    ),
    # r78_finish_moment_ensure_11
    (
        lambda meta, parts, key, result: all(
            (
                result[field] == meta[field]
                for field in ('replicate', 'seed', 'project')
            ),
        )
    ),
    # A module-level lambda cannot bind the function's type variable. Use
    # the two concrete block schemas and compare their actual keys before
    # reading the selected summary. Missing keys fail independently; iterating
    # the tiny per-block case map preserves exactly one selected row per block.
    # r86_finish_moment_pre_count
    (
        lambda meta, parts, key: all(key in block for block in parts)
        and sum(
            (
                row['n']
                for block in parts
                for case_key, row in block.items()
                if case_key == key
            ),
        )
        == meta['n_samples']
    ),
    # r86_finish_moment_ensure_rare
    (
        lambda meta, parts, key, result: all(key in block for block in parts)
        and result['count_rare']
        == sum(
            (
                row['counts'][2]
                for block in parts
                for case_key, row in block.items()
                if case_key == key
            ),
        )
    ),
)


_DEAL_POLICY_04: Final[DealPolicyFinishMoment] = (
    DealPolicyFinishMoment(*_DEAL_ARGS_04)
)


# Contract: Before call: (meta is an instance of dict; and {'n_samples',
#   'project', 'theory_mean', 'theory_variance'} is at most the keys of meta).
@deal.pre(_DEAL_POLICY_04.r78_finish_moment_pre_01)
# Contract: Before call: (parts is an instance of list; and parts is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_04.r78_finish_moment_pre_02)
# Contract: Before call: for every block in parts, (block is an instance of
#   dict; and key belongs to block).
@deal.pre(_DEAL_POLICY_04.r78_finish_moment_pre_03)
# Contract: Before call: (meta['n_samples'] has the exact built-in integer
#   type; and meta['n_samples'] is at least 2).
@deal.pre(_DEAL_POLICY_04.r78_finish_moment_pre_04)
# Contract: Before call: (meta['theory_variance'] is an instance of (int,
#   float); and meta['theory_variance'] is not an instance of bool; and
#   meta['theory_variance'] is at least 0).
@deal.pre(_DEAL_POLICY_04.r78_finish_moment_pre_05)
# Contract: Before call: (for every block in parts, key belongs to block; and
#   the sum of (row['n'] for block in parts for case_key, row in block.items()
#   if case_key == key) equals meta['n_samples']).
@deal.pre(_DEAL_POLICY_04.r86_finish_moment_pre_count)
# Contract: Input/output relation: (result is an instance of dict; and
#   cast(Mapping[object, object], result)['n_samples'] equals
#   meta['n_samples']).
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_06)
# Contract: Input/output relation: for every value in (result['variance'],
#   result['mse']), (value is an instance of float; and value is at least 0).
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_07)
# Contract: Input/output relation: (result['count2'] has the exact built-in
#   integer type; and result['count3'] has the exact built-in integer type; and
#   result['count_rare'] has the exact built-in integer type; and
#   result['count2'] is at least result['count3']; and result['count3'] is at
#   least result['count_rare']; and result['count_rare'] is at least 0).
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_08)
# Contract: Input/output relation: for every value in (result['mean_se'],
#   result['mean_error_se']), (value is an instance of float; and value is at
#   least 0).
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_09)
# Contract: Input/output relation: for every value in (result['mean'],
#   result['variance']), (value is an instance of float; and value is finite).
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_10)
# Contract: Input/output relation: for every field in ('replicate', 'seed',
#   'project'), result[field] equals meta[field].
@deal.ensure(_DEAL_POLICY_04.r78_finish_moment_ensure_11)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, KeyError, ZeroDivisionError.
@deal.raises(ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: Input/output relation: (for every block in parts, key belongs to
#   block; and result['count_rare'] equals the sum of (row['counts'][2] for
#   block in parts for case_key, row in block.items() if case_key == key)).
@deal.ensure(_DEAL_POLICY_04.r86_finish_moment_ensure_rare)
def finish_moment[MomentKey: (int, tuple[int, str])](
    meta: Mapping[str, object],
    parts: Sequence[Mapping[MomentKey, MomentSummary]],
    key: MomentKey,
) -> dict[str, object]:
    """Finalize merged blocks without changing their count or estimator.

    The exact merged size must agree with the experiment metadata before
    dividing the centered sums of squares. Retain the historical summary
    schema and delegate the common moment and interval calculations.
    """
    summary = merge_moments([block[key] for block in parts])
    # Do not depend exclusively on enabled runtime preconditions for
    # sample conservation or for the unbiased variance denominator.
    total = meta.get('n_samples')
    if not exact_python_int(total) or total < 2 or summary['n'] != total:
        raise ValueError(
            'Merged blocks must conserve the declared sample size',
        )
    # Both layers now share the typed heterogeneous record interface.
    return moment_result(
        meta,
        summary['mean'],
        summary['m2'] / (summary['n'] - 1),
        summary['mse_sum'] / summary['n'],
        summary['counts'],
    )


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator12 = (
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
        ],
        bool | str,
    ]
)
type _PolicyValidator13 = (
    Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            dict[str, object],
        ],
        bool | str,
    ]
)


# Typed predicates for finish_event: preserve the original checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
class DealPolicyFinishEvent(NamedTuple):
    """Immutable named validators for finish event."""

    pre_01: _PolicyValidator12
    pre_02: _PolicyValidator12
    pre_03: _PolicyValidator12
    pre_04: _PolicyValidator12
    pre_05: Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            object,
        ],
        bool | str,
    ]
    pre_06: _PolicyValidator12
    pre_07: _PolicyValidator12
    ensure_01: Callable[
        [
            Mapping[str, object],
            Sequence[Mapping[int, EventCounts]],
            int,
            ReferenceData,
            object,
        ],
        bool | str,
    ]
    ensure_02: _PolicyValidator13
    ensure_03: _PolicyValidator13
    ensure_04: _PolicyValidator13
    ensure_05: _PolicyValidator13
    ensure_06: _PolicyValidator13


_DEAL_ARGS_05: Final[
    tuple[
        _PolicyValidator12, _PolicyValidator12, _PolicyValidator12,
        _PolicyValidator12,
        Callable[
            [
                Mapping[str, object],
                Sequence[Mapping[int, EventCounts]],
                int,
                object,
            ],
            bool | str,
        ],
        _PolicyValidator12, _PolicyValidator12,
        Callable[
            [
                Mapping[str, object],
                Sequence[Mapping[int, EventCounts]],
                int,
                ReferenceData,
                object,
            ],
            bool | str,
        ],
        _PolicyValidator13, _PolicyValidator13, _PolicyValidator13,
        _PolicyValidator13, _PolicyValidator13,
    ]
] = (
    # pre_01
    (
        lambda meta, parts, index, reference: isinstance(meta, dict)
        and {'n_samples', 'project', 'seed', 'replicate'} <= meta.keys()
    ),
    # pre_02
    (
        lambda meta, parts, index, reference: meta['project']
        == 'towers-multiple-test-admissions'
    ),
    # pre_03
    (
        lambda meta, parts, index, reference: isinstance(parts, list)
        and bool(parts)
    ),
    # pre_04
    (
        lambda meta, parts, index, reference: exact_python_int(index)
        and 1 <= index <= 5
    ),
    # pre_05
    (
        lambda meta, parts, index, reference: isinstance(reference, dict)
        and cast(Mapping[object, object], reference)['project']
        == meta['project']
    ),
    # pre_06
    (
        lambda meta, parts, index, reference: len(reference['cases']) == 5
        and all(index in block for block in parts)
    ),
    # pre_07
    (
        lambda meta, parts, index, reference: sum(
            (sum((int(count) for count in block[index])) for block in parts),
        )
        == meta['n_samples']
    ),
    # ensure_01
    (
        lambda meta, parts, index, reference, result: isinstance(result, dict)
        and cast(Mapping[object, object], result)['case_index'] == index
    ),
    # ensure_02
    (
        lambda meta, parts, index, reference, result: result['n_samples']
        == meta['n_samples']
    ),
    # ensure_03
    (
        lambda meta, parts, index, reference, result: all(
            (
                result[field] == sum((block[index][j] for block in parts))
                for j, field in enumerate(
                    ('neither', 'a_only', 'b_only', 'both'),
                )
            ),
        )
    ),
    # ensure_04
    (
        lambda meta, parts, index, reference, result: result['replicate']
        == meta['replicate']
        and result['seed'] == meta['seed']
    ),
    # ensure_05
    (
        lambda meta, parts, index, reference, result: isinstance(
            result['joint'], float,
        )
        and isinstance(result['union'], float)
        and (0 <= result['joint'] <= result['union'] <= 1)
    ),
    # ensure_06
    (
        lambda meta, parts, index, reference, result: isinstance(
            result['joint_low'], float,
        )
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
)


_DEAL_POLICY_05: Final[DealPolicyFinishEvent] = (
    DealPolicyFinishEvent(*_DEAL_ARGS_05)
)


# Contract: Before call: (meta is an instance of dict; and {'n_samples',
#   'project', 'seed', 'replicate'} is at most the keys of meta).
@deal.pre(_DEAL_POLICY_05.pre_01)
# Contract: Before call: meta['project'] equals
#   'towers-multiple-test-admissions'.
@deal.pre(_DEAL_POLICY_05.pre_02)
# Contract: Before call: (parts is an instance of list; and parts is truthy
#   (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_05.pre_03)
# Contract: Before call: (index has the exact built-in integer type; and index
#   lies in [1, 5]).
@deal.pre(_DEAL_POLICY_05.pre_04)
# Contract: Before call: (reference is an instance of dict; and
#   cast(Mapping[object, object], reference)['project'] equals
#   meta['project']).
@deal.pre(_DEAL_POLICY_05.pre_05)
# Contract: Before call: (the number of items in reference['cases'] equals 5;
#   and for every block in parts, index belongs to block).
@deal.pre(_DEAL_POLICY_05.pre_06)
# Contract: Before call: the sum of (sum((int(count) for count in
#   block[index])) for block in parts) equals meta['n_samples'].
@deal.pre(_DEAL_POLICY_05.pre_07)
# Contract: Input/output relation: (result is an instance of dict; and
#   cast(Mapping[object, object], result)['case_index'] equals index).
@deal.ensure(_DEAL_POLICY_05.ensure_01)
# Contract: Input/output relation: result['n_samples'] equals
#   meta['n_samples'].
@deal.ensure(_DEAL_POLICY_05.ensure_02)
# Contract: Input/output relation: for every (j, field) in
#   enumerate(('neither', 'a_only', 'b_only', 'both')), result[field] equals
#   the sum of (block[index][j] for block in parts).
@deal.ensure(_DEAL_POLICY_05.ensure_03)
# Contract: Input/output relation: (result['replicate'] equals
#   meta['replicate']; and result['seed'] equals meta['seed']).
@deal.ensure(_DEAL_POLICY_05.ensure_04)
# Contract: Input/output relation: (result['joint'] is an instance of float;
#   and result['union'] is an instance of float; and 0 is at most
#   result['joint']; and result['joint'] is at most result['union']; and
#   result['union'] is at most 1).
@deal.ensure(_DEAL_POLICY_05.ensure_05)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   OverflowError, KeyError.
@deal.raises(ValueError, TypeError, OverflowError, KeyError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
# Contract: Input/output relation: (result['joint_low'] is an instance of
#   float; and result['joint'] is an instance of float; and
#   result['joint_high'] is an instance of float; and 0 is at most
#   result['joint_low']; and result['joint_low'] is at most result['joint'];
#   and result['joint'] is at most result['joint_high']; and
#   result['joint_high'] is at most 1).
@deal.ensure(_DEAL_POLICY_05.ensure_06)
def finish_event(
    meta: Mapping[str, object],
    parts: Sequence[Mapping[int, EventCounts]],
    index: int,
    reference: ReferenceData,
) -> dict[str, object]:
    """Reduce validated disjoint block cells without concealing corruption.

    Each worker emits four nonnegative Python integer counts for each case.
    Reject invalid cells before summing, since a negative block count can
    otherwise cancel a positive count from another block. The aggregate
    must conserve the declared sample size. Individual block sizes are
    not carried by this interface, so only positivity and aggregate size
    can be established here, not each block's original requested size.
    """
    if (
        not exact_python_int(index)
        or not 1 <= index <= len(reference['cases'])
    ):
        raise ValueError('Invalid event case index')
    case = reference['cases'][index - 1]
    if case['case_index'] != index:
        raise ValueError(
            'Reference case identity does not match the requested index',
        )
    complete_meta: dict[str, object] = dict(meta)
    complete_meta.update(
        {
            'case_index': case['case_index'],
            'label': case['label'],
            'p_a': case['p_a'],
            'p_b': case['p_b'],
            'theory_joint': case['theory_joint'],
            'cutoff_a': case['cutoff_a'],
            'cutoff_b': case['cutoff_b'],
        },
    )
    total = meta.get('n_samples')
    if not exact_python_int(total) or total < 2 or not parts:
        raise ValueError(
            'Event blocks require a declared sample of at least two '
            'observations',
        )
    cells = [0, 0, 0, 0]
    for block in parts:
        counts = block[index]
        if len(counts) != 4 or any(
            not exact_python_int(count) or count < 0 for count in counts
        ):
            raise ValueError('An event block has invalid integer cells')
        if sum(counts) == 0:
            raise ValueError('An event block must contain observations')
        for j, count in enumerate(counts):
            cells[j] += count
    if sum(cells) != total:
        raise ValueError('Event blocks must conserve the declared sample size')
    # The public wrapper has the same typed, heterogeneous record shape.
    return event_result(complete_meta, tuple(cells))

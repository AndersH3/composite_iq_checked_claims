"""Format Towers admission probability and event-model report tables.

Preserve every numerical value and the original output schemas and
publication boundaries. No simulation or nested Dask compute occurs here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from reporting.asset_formatting import (
    ScalarRow,
    count_fields,
    format_number,
    numeric_fields,
    write_csv,
    write_table,
)

# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator11 = (
    Callable[[Path, list[ScalarRow], list[ScalarRow]], bool | str]
)
type _PolicyValidator12 = (
    Callable[
        [
            Path,
            list[ScalarRow],
            list[ScalarRow],
            tuple[ScalarRow, ScalarRow, int, int],
        ],
        bool | str,
    ]
)


# The Towers output has four-cell event partitions and two distinct
# conditional denominators. Return the selected narrative records and
# rare-event count range, rather than repeating their selection.
# Typed predicates for write_towers_tables: preserve the original checks
# and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyWriteTowersTables(NamedTuple):
    """Immutable named validators for write towers tables."""

    pre_01: Callable[
        [object, list[ScalarRow], list[ScalarRow]], bool | str,
    ] = lambda directory, pooled, replicas: isinstance(directory, Path)
    pre_02: _PolicyValidator11 = lambda directory, pooled, replicas: (
        directory.is_dir()
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_03: Callable[[Path, object, list[ScalarRow]], bool | str] = (
        lambda directory, pooled, replicas: isinstance(pooled, list)
    )
    pre_04: _PolicyValidator11 = lambda directory, pooled, replicas: bool(
        pooled,
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_06: Callable[[Path, list[ScalarRow], object], bool | str] = (
        lambda directory, pooled, replicas: isinstance(replicas, list)
    )
    pre_07: _PolicyValidator11 = lambda directory, pooled, replicas: bool(
        replicas,
    )
    ensure_01: _PolicyValidator12 = (
        lambda directory, pooled, replicas, result: directory.joinpath(
            'events.csv',
        ).is_file()
    )
    ensure_04: _PolicyValidator12 = (
        lambda directory, pooled, replicas, result: (
            '\\input{simulation-data/reverse-conditionals.tex}'
            in directory.joinpath('conditionals.tex').read_text(
                encoding='utf-8',
            )
        )
    )
    ensure_05: Callable[
        [Path, list[ScalarRow], list[ScalarRow], object],
        bool | str,
    ] = lambda directory, pooled, replicas, result: (
        isinstance(
            result,
            tuple,
        )
        and len(cast(Sequence[object], result)) == 4
    )
    ensure_06: _PolicyValidator12 = (
        lambda directory, pooled, replicas, result: (
            result[0] in pooled and result[0]['label'] in {'Calibrated', 'OR2'}
        )
    )
    ensure_07: _PolicyValidator12 = (
        lambda directory, pooled, replicas, result: (
            result[1] in pooled and result[1]['label'] == 'Rare'
        )
    )


_DEAL_POLICY_10: Final[DealPolicyWriteTowersTables] = (
    DealPolicyWriteTowersTables()
)


@dataclass(frozen=True, slots=True)
class DealPolicyWriteTowersTablesCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_05: Callable[[Path, Sequence[object], list[ScalarRow]], bool | str]
    pre_08: Callable[[Path, list[ScalarRow], Sequence[object]], bool | str]
    ensure_02: _PolicyValidator12
    ensure_03: _PolicyValidator12
    ensure_08: _PolicyValidator12
    ensure_09: _PolicyValidator12


_DEAL_POLICY_10_COLLECTION: Final[
    DealPolicyWriteTowersTablesCollectionChecks
] = DealPolicyWriteTowersTablesCollectionChecks(
    pre_05=(
        lambda directory, pooled, replicas: all(
            (isinstance(row, dict) for row in pooled),
        )
    ),
    pre_08=(
        lambda directory, pooled, replicas: all(
            (isinstance(row, dict) for row in replicas),
        )
    ),
    ensure_02=(
        lambda directory, pooled, replicas, result: all(
            (
                directory.joinpath(name + '.tex').is_file()
                for name in (
                    'events',
                    'joint',
                    'union',
                    'conditionals',
                    'reverse-conditionals',
                    'replicates',
                    'calibration',
                    'phi',
                    'rare-event',
                )
            ),
        )
    ),
    ensure_03=(
        lambda directory, pooled, replicas, result: all(
            (
                '\\input{simulation-data/' + name + '.tex}'
                in directory.joinpath('events.tex').read_text(
                    encoding='utf-8',
                )
                for name in ('joint', 'union', 'rare-event')
            ),
        )
    ),
    ensure_08=(
        lambda directory, pooled, replicas, result: (
            result[2]
            == min(
                (
                    count_fields(row, ('both',))['both']
                    for row in replicas
                    if row['label'] == 'Rare'
                ),
            )
        )
    ),
    ensure_09=(
        lambda directory, pooled, replicas, result: (
            result[3]
            == max(
                (
                    count_fields(row, ('both',))['both']
                    for row in replicas
                    if row['label'] == 'Rare'
                ),
            )
        )
    ),
)


# Contract: Before call: directory is an instance of Path.
@deal.pre(_DEAL_POLICY_10.pre_01)
# Contract: Before call: directory is an existing directory.
@deal.pre(_DEAL_POLICY_10.pre_02)
# Contract: Before call: pooled is an instance of list.
@deal.pre(_DEAL_POLICY_10.pre_03)
# Contract: Before call: pooled is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_10.pre_04)
# Contract: Before call: for every row in pooled, row is an instance of dict.
@deal.pre(_DEAL_POLICY_10_COLLECTION.pre_05)
# Contract: Before call: replicas is an instance of list.
@deal.pre(_DEAL_POLICY_10.pre_06)
# Contract: Before call: replicas is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_10.pre_07)
# Contract: Before call: for every row in replicas, row is an instance of dict.
@deal.pre(_DEAL_POLICY_10_COLLECTION.pre_08)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, csv.Error, OverflowError.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Input/output relation: directory.joinpath('events.csv') is an
#   existing file.
@deal.ensure(_DEAL_POLICY_10.ensure_01)
# Contract: Input/output relation: for every name in ('events', 'joint',
#   'union', 'conditionals', 'reverse-conditionals', 'replicates',
#   'calibration', 'phi', 'rare-event'), directory.joinpath(name + '.tex') is
#   an existing file.
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_02)
# Contract: Input/output relation: for every name in ('joint', 'union',
#   'rare-event'), '\\input{simulation-data/' + name + '.tex}' belongs to
#   directory.joinpath('events.tex').read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_03)
# Contract: Input/output relation:
#   '\\input{simulation-data/reverse-conditionals.tex}' belongs to
#   directory.joinpath('conditionals.tex').read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_10.ensure_04)
# Contract: Input/output relation: (result is an instance of tuple; and the
#   number of items in result equals 4).
@deal.ensure(_DEAL_POLICY_10.ensure_05)
# Contract: Input/output relation: (result[0] belongs to pooled; and
#   result[0]['label'] belongs to {'Calibrated', 'OR2'}).
@deal.ensure(_DEAL_POLICY_10.ensure_06)
# Contract: Input/output relation: (result[1] belongs to pooled; and
#   result[1]['label'] equals 'Rare').
@deal.ensure(_DEAL_POLICY_10.ensure_07)
# Contract: Input/output relation: result[2] equals min((count_fields(row,
#   ('both',))['both'] for row in replicas if row['label'] == 'Rare')).
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_08)
# Contract: Input/output relation: result[3] equals max((count_fields(row,
#   ('both',))['both'] for row in replicas if row['label'] == 'Rare')).
@deal.ensure(_DEAL_POLICY_10_COLLECTION.ensure_09)
def write_towers_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
) -> tuple[ScalarRow, ScalarRow, int, int]:
    """Write the Towers event and conditional-probability report tables.

    Keep the original four-cell counts, calibration case, rare-event
    intervals, and replicate-specific denominators. Return the calibrated
    and rare pooled records plus minimum and maximum replicate rare counts
    for the generic writer's existing discussion and diagnostic macros.
    Missing required cases or malformed fields fail rather than being
    replaced by fabricated results. No statistical estimation is done.
    """
    # PGFPlots consumes events.csv as well as its TeX table; overwrite
    # both from these same pooled counts on each new simulation.
    # Reject a malformed display label rather than stringify arbitrary cells.
    if any(
        not isinstance(row['label'], str) or not row['label']
        for row in pooled + replicas
    ):
        raise TypeError('Towers labels must be nonempty strings')
    write_csv(directory.joinpath('events.csv'), pooled)
    # Event tables use the validated reference-case labels directly;
    # no second, potentially inconsistent display-name mapping is needed.
    write_table(
        directory.joinpath('events.tex'),
        ['Rule', 'Neither', '$A$ only', '$B$ only', 'Both'],
        [
            [str(row['label'])]
            + [
                format_number(count_fields(row, (key,))[key])
                for key in ('neither', 'a_only', 'b_only', 'both')
            ]
            for row in pooled
        ],
        'Pooled event-cell counts',
    )
    for name, estimate, target, low, high, title in [
        (
            'joint',
            'joint',
            'theory_joint',
            'joint_low',
            'joint_high',
            'Joint probabilities and 95\\% Wilson bounds',
        ),
        (
            'union',
            'union',
            'theory_union',
            'union_low',
            'union_high',
            'OR-rule probabilities and 95\\% Wilson bounds',
        ),
    ]:
        write_table(
            directory.joinpath(name + '.tex'),
            ['Rule', 'Target', 'Observed', '95\\% lower', '95\\% upper'],
            [
                [str(row['label'])]
                + [
                    format_number(
                        None
                        if row[key] is None
                        else float(numeric_fields(row, (key,))[key]),
                    )
                    for key in (target, estimate, low, high)
                ]
                for row in pooled
            ],
            title,
        )
        with directory.joinpath('events.tex').open(
            'a', encoding='utf-8',
        ) as stream:
            stream.write('\\input{simulation-data/' + name + '.tex}\n')
    write_table(
        directory.joinpath('conditionals.tex'),
        [
            'Rule',
            '$N_A$',
            '$P(B|A)$ target',
            'Observed',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                str(row['label']),
                format_number(
                    count_fields(row, ('marginal_a',))['marginal_a'],
                ),
            ]
            + [
                format_number(
                    None
                    if row[key] is None
                    else float(numeric_fields(row, (key,))[key]),
                )
                for key in (
                    'theory_conditional_b_given_a',
                    'conditional_b_given_a',
                    'conditional_b_given_a_low',
                    'conditional_b_given_a_high',
                )
            ]
            for row in pooled
        ],
        'Repeat qualification among passers of test A',
    )
    write_table(
        directory.joinpath('reverse-conditionals.tex'),
        [
            'Rule',
            '$N_B$',
            '$P(A|B)$ target',
            'Observed',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                str(row['label']),
                format_number(
                    count_fields(row, ('marginal_b',))['marginal_b'],
                ),
            ]
            + [
                format_number(
                    None
                    if row[key] is None
                    else float(numeric_fields(row, (key,))[key]),
                )
                for key in (
                    'theory_conditional_a_given_b',
                    'conditional_a_given_b',
                    'conditional_a_given_b_low',
                    'conditional_a_given_b_high',
                )
            ]
            for row in pooled
        ],
        'Repeat qualification among passers of test B',
    )
    with directory.joinpath('conditionals.tex').open(
        'a', encoding='utf-8',
    ) as stream:
        stream.write('\\input{simulation-data/reverse-conditionals.tex}\n')
    write_table(
        directory.joinpath('replicates.tex'),
        ['Replicate', 'Rule', '$N_A$', '$N_B$', 'Both', 'Union'],
        [
            [
                format_number(count_fields(row, ('replicate',))['replicate']),
                str(row['label']),
            ]
            + [
                format_number(count_fields(row, (key,))[key])
                for key in ('marginal_a', 'marginal_b', 'both', 'union_count')
            ]
            for row in replicas
        ],
        'Each seeded replicate retains its own event denominators',
    )
    calibrated = next(
        (row for row in pooled if row['label'] in {'Calibrated', 'OR2'}), None,
    )
    if calibrated is None:
        raise ValueError('Calibrated OR rule is absent')
    write_table(
        directory.joinpath('calibration.tex'),
        [
            'Cutoff $t$',
            'SD-16 score',
            'Target OR',
            'Observed OR',
            '95\\% lower',
            '95\\% upper',
        ],
        [
            [
                format_number(
                    float(
                        numeric_fields(calibrated, ('cutoff_a',))['cutoff_a'],
                    ),
                ),
                format_number(
                    100
                    + 16
                    * float(
                        numeric_fields(calibrated, ('cutoff_a',))['cutoff_a'],
                    ),
                ),
                '$0.02$',
                format_number(
                    float(numeric_fields(calibrated, ('union',))['union']),
                ),
                format_number(
                    float(
                        numeric_fields(calibrated, ('union_low',))[
                            'union_low'
                        ],
                    ),
                ),
                format_number(
                    float(
                        numeric_fields(calibrated, ('union_high',))[
                            'union_high'
                        ],
                    ),
                ),
            ],
        ],
        'Calibrated common cutoff and observed combined eligibility',
    )
    write_table(
        directory.joinpath('phi.tex'),
        [
            'Rule',
            'Continuous correlation',
            'Binary phi target',
            'Binary phi observed',
        ],
        [
            [
                str(row['label']),
                '$0.7$',
                format_number(
                    None
                    if row['theory_phi'] is None
                    else numeric_fields(row, ('theory_phi',))['theory_phi'],
                ),
                format_number(
                    None
                    if row['phi'] is None
                    else numeric_fields(row, ('phi',))['phi'],
                ),
            ]
            for row in pooled
        ],
        'Continuous-score correlation and thresholded indicator correlation',
    )
    rare_case = next((row for row in pooled if row['label'] == 'Rare'), None)
    if rare_case is None:
        raise ValueError('Rare joint-event case is absent')
    write_table(
        directory.joinpath('rare-event.tex'),
        ['Joint target', 'Observed', 'Exact 95\\% lower', 'Exact 95\\% upper'],
        [
            [
                format_number(float(numeric_fields(rare_case, (key,))[key]))
                for key in (
                    'theory_joint',
                    'joint',
                    'exact_joint_low',
                    'exact_joint_high',
                )
            ],
        ],
        'Rare-rule joint probability: exact binomial interval',
    )
    with directory.joinpath('events.tex').open(
        'a', encoding='utf-8',
    ) as stream:
        stream.write('\\input{simulation-data/rare-event.tex}\n')
    rare_counts = [
        count_fields(row, ('both',))['both']
        for row in replicas
        if row['label'] == 'Rare'
    ]
    rare_min, rare_max = min(rare_counts), max(rare_counts)
    return calibrated, rare_case, rare_min, rare_max

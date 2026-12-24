"""Format Hoeflin and sequential moment-model report tables.

Preserve every numerical value and the original output schemas and
publication boundaries. No simulation or nested Dask compute occurs here.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import csv
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import exact_python_int
from reporting.asset_formatting import (
    ScalarRow,
    count_fields,
    format_number,
    numeric_fields,
    write_csv,
    write_table,
)


class SequentialFiniteView(NamedTuple):
    """Column and title configuration shared by a finite-law table pair."""

    stem: str
    headings: tuple[str, ...]
    fields: tuple[str, ...]
    conditional_title: str
    population_title: str


class SequentialTableTarget(NamedTuple):
    """One member of the conditional/population finite-law table pair."""

    mode: str
    stem: str
    title: str


class MomentTablePublication(NamedTuple):
    """Ensure a table writer returns no payload after publication."""

    no_payload: Callable[[object], bool | str]


_PUBLICATION_ARGS: Final[tuple[Callable[[object], bool | str]]] = (
    lambda result: result is None,
)
_PUBLICATION: Final[MomentTablePublication] = MomentTablePublication(
    *_PUBLICATION_ARGS,
)


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator9 = (
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
)
type _PolicyValidator10 = (
    Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
)


# Preserve the Hoeflin standardized-moment and rare-event tables independently
# of the generic report publication boundary.
# Typed predicates for write_hoeflin_tables: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyWriteHoeflinTables(NamedTuple):
    """Immutable named validators for write hoeflin tables."""

    pre_01: Callable[
        [object, list[ScalarRow], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ] = lambda directory, pooled, replicas, config: isinstance(
        directory,
        Path,
    )
    pre_02: _PolicyValidator9 = lambda directory, pooled, replicas, config: (
        directory.is_dir()
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_03: Callable[
        [Path, object, list[ScalarRow], Mapping[str, object]],
        bool | str,
    ] = lambda directory, pooled, replicas, config: isinstance(
        pooled,
        list,
    )
    pre_04: _PolicyValidator9 = lambda directory, pooled, replicas, config: (
        bool(pooled)
    )
    # The runtime class check accepts an arbitrary object before any domain

    # check.
    pre_06: Callable[
        [Path, list[ScalarRow], object, Mapping[str, object]],
        bool | str,
    ] = lambda directory, pooled, replicas, config: isinstance(
        replicas,
        list,
    )
    pre_07: _PolicyValidator9 = lambda directory, pooled, replicas, config: (
        bool(replicas)
    )
    pre_09: _PolicyValidator9 = lambda directory, pooled, replicas, config: (
        isinstance(
            config,
            dict,
        )
        and 'seeds' in config
    )
    pre_10: _PolicyValidator9 = lambda directory, pooled, replicas, config: (
        isinstance(
            config['seeds'],
            (list, tuple),
        )
        and bool(cast(Sequence[object], config['seeds']))
    )
    ensure_01: _PolicyValidator10 = (
        lambda directory, pooled, replicas, config, result: directory.joinpath(
            'moments.csv',
        ).is_file()
    )
    ensure_02: _PolicyValidator10 = (
        lambda directory, pooled, replicas, config, result: directory.joinpath(
            'tails.csv',
        ).is_file()
    )
    ensure_04: _PolicyValidator10 = (
        lambda directory, pooled, replicas, config, result: (
            directory.joinpath('moments.csv').read_bytes()
            == directory.joinpath('tails.csv').read_bytes()
        )
    )
    ensure_05: _PolicyValidator10 = (
        lambda directory, pooled, replicas, config, result: (
            '\\input{simulation-data/rare.tex}'
            in directory.joinpath('tails.tex').read_text(encoding='utf-8')
        )
    )


_DEAL_POLICY_09: Final[DealPolicyWriteHoeflinTables] = (
    DealPolicyWriteHoeflinTables()
)


@dataclass(frozen=True, slots=True)
class DealPolicyWriteHoeflinTablesCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    pre_05: Callable[
        [Path, Sequence[object], list[ScalarRow], Mapping[str, object]],
        bool | str,
    ]
    pre_08: Callable[
        [Path, list[ScalarRow], Sequence[object], Mapping[str, object]],
        bool | str,
    ]
    ensure_03: _PolicyValidator10


_DEAL_POLICY_09_COLLECTION: Final[
    DealPolicyWriteHoeflinTablesCollectionChecks
] = DealPolicyWriteHoeflinTablesCollectionChecks(
    pre_05=(
        lambda directory, pooled, replicas, config: all(
            (isinstance(row, dict) for row in pooled),
        )
    ),
    pre_08=(
        lambda directory, pooled, replicas, config: all(
            (isinstance(row, dict) for row in replicas),
        )
    ),
    ensure_03=(
        lambda directory, pooled, replicas, config, result: all(
            (
                directory.joinpath(name + '.tex').is_file()
                for name in ('moments', 'tails', 'rare', 'replicates')
            ),
        )
    ),
)


# Contract: Before call: directory is an instance of Path.
@deal.pre(_DEAL_POLICY_09.pre_01)
# Contract: Before call: directory is an existing directory.
@deal.pre(_DEAL_POLICY_09.pre_02)
# Contract: Before call: pooled is an instance of list.
@deal.pre(_DEAL_POLICY_09.pre_03)
# Contract: Before call: pooled is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Before call: for every row in pooled, row is an instance of dict.
@deal.pre(_DEAL_POLICY_09_COLLECTION.pre_05)
# Contract: Before call: replicas is an instance of list.
@deal.pre(_DEAL_POLICY_09.pre_06)
# Contract: Before call: replicas is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_09.pre_07)
# Contract: Before call: for every row in replicas, row is an instance of dict.
@deal.pre(_DEAL_POLICY_09_COLLECTION.pre_08)
# Contract: Before call: (config is an instance of dict; and 'seeds' belongs to
#   config).
@deal.pre(_DEAL_POLICY_09.pre_09)
# Contract: Before call: (config['seeds'] is an instance of (list, tuple); and
#   config['seeds'] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_09.pre_10)
# Contract: On return: the _PUBLICATION.no_payload predicate accepts the value.
@deal.post(_PUBLICATION.no_payload)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, csv.Error, OverflowError.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Input/output relation: directory.joinpath('moments.csv') is an
#   existing file.
@deal.ensure(_DEAL_POLICY_09.ensure_01)
# Contract: Input/output relation: directory.joinpath('tails.csv') is an
#   existing file.
@deal.ensure(_DEAL_POLICY_09.ensure_02)
# Contract: Input/output relation: for every name in ('moments', 'tails',
#   'rare', 'replicates'), directory.joinpath(name + '.tex') is an existing
#   file.
@deal.ensure(_DEAL_POLICY_09_COLLECTION.ensure_03)
# Contract: Input/output relation:
#   directory.joinpath('moments.csv').read_bytes() equals
#   directory.joinpath('tails.csv').read_bytes().
@deal.ensure(_DEAL_POLICY_09.ensure_04)
# Contract: Input/output relation: '\\input{simulation-data/rare.tex}' belongs
#   to directory.joinpath('tails.tex').read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_09.ensure_05)
def write_hoeflin_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
    config: Mapping[str, object],
) -> None:
    """Write the Hoeflin moments, tail frequencies and per-seed tables.

    Preserve the historical pair of identical CSV views and the separate
    rare-event TeX table. Each configured seed must have its representative
    n=1000 row. All numerical values originate in the supplied records;
    this function only formats and serializes them, without sampling.
    """
    write_csv(directory.joinpath('moments.csv'), pooled)
    write_csv(directory.joinpath('tails.csv'), pooled)
    write_table(
        directory.joinpath('moments.tex'),
        [
            '$n$',
            '$\\bar Z_C$',
            '$S^2_{Z_C}$',
            'SD target',
            'SD observed',
            'MSE target',
            'MSE observed',
        ],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(float(numeric_fields(row, ('mean',))['mean'])),
                format_number(
                    float(numeric_fields(row, ('variance',))['variance']),
                ),
                format_number(
                    float(numeric_fields(row, ('theory_sd',))['theory_sd']),
                ),
                format_number(
                    float(
                        numeric_fields(row, ('observed_sd',))['observed_sd'],
                    ),
                ),
                format_number(
                    float(numeric_fields(row, ('theory_mse',))['theory_mse']),
                ),
                format_number(float(numeric_fields(row, ('mse',))['mse'])),
            ]
            for row in pooled
        ],
        'Pooled standardized moments, raw-mean SD and factor-prediction MSE',
    )
    write_table(
        directory.joinpath('tails.tex'),
        ['$n$', '$K_2$', '$K_2/T$', '$K_3$', '$K_3/T$'],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(count_fields(row, ('count2',))['count2']),
                format_number(float(numeric_fields(row, ('rate2',))['rate2'])),
                format_number(count_fields(row, ('count3',))['count3']),
                format_number(float(numeric_fields(row, ('rate3',))['rate3'])),
            ]
            for row in pooled
        ],
        'Pooled moderate-tail exceedances',
    )
    # A second complete table keeps the tiny probabilities legible rather
    # than squeezing all moderate and rare columns into one overwide table.
    rare_path = directory.joinpath('rare.tex')
    write_table(
        rare_path,
        [
            '$n$',
            '$K_q$',
            '$10^6 K_q/T$',
            'Exact 95\\% lower',
            'Exact 95\\% upper',
        ],
        [
            [
                format_number(count_fields(row, ('n',))['n']),
                format_number(
                    count_fields(row, ('count_rare',))['count_rare'],
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rate_rare',))['rate_rare']),
                    3,
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rare_low',))['rare_low']),
                    3,
                ),
                format_number(
                    1e6
                    * float(numeric_fields(row, ('rare_high',))['rare_high']),
                    3,
                ),
            ]
            for row in pooled
        ],
        'Rare-event frequencies and exact bounds, all rates per million',
    )
    with directory.joinpath('tails.tex').open('a', encoding='utf-8') as stream:
        stream.write('\\input{simulation-data/rare.tex}\n')
    seed_rows: list[list[str]] = []
    seeds = config['seeds']
    if not isinstance(seeds, (list, tuple)) or not seeds:
        raise TypeError('Hoeflin base seeds must be a nonempty list or tuple')
    for seed in cast(Sequence[object], seeds):
        if not exact_python_int(seed):
            raise TypeError('Hoeflin base seeds must be Python integers')
        subset = [row for row in replicas if row['seed'] == seed]
        selected = next(
            (row for row in subset if count_fields(row, ('n',))['n'] == 1000),
            None,
        )
        if selected is None:
            raise ValueError('Each Hoeflin replicate must include n=1000')
        seed_rows.append(
            [
                format_number(
                    count_fields(selected, ('replicate',))['replicate'],
                ),
                format_number(int(seed)),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('mean_error_se',))[
                                    'mean_error_se'
                                ],
                            ),
                        )
                        for row in subset
                    ),
                    3,
                ),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('variance',))['variance'],
                            )
                            - 1,
                        )
                        for row in subset
                    ),
                ),
                format_number(
                    count_fields(selected, ('count_rare',))['count_rare'],
                ),
            ],
        )
    write_table(
        directory.joinpath('replicates.tex'),
        [
            'Replicate',
            'Seed',
            'Max $|z_{mean}|$',
            'Max $|S^2-1|$',
            '$K_q$ at $n=1000$',
        ],
        seed_rows,
        'Individual seeded runs; maxima are over the eight coupled sizes',
    )


# Sequential tables have a distinct finite/limiting-law schema. Keep
# their serialization separate from the generic publication boundary.
# Typed predicates for write_sequential_tables: preserve the original
# checks and call
# signature. The annotations mirror the protected function's parameter
# and return types; each binding is evaluated only when Deal calls it.
# The runtime class check accepts an arbitrary object before any domain check.
@dataclass(frozen=True, slots=True)
class DealPolicyWriteSequentialTables:
    """Immutable named validators for write sequential tables."""

    pre_03: Callable[
        [Path, object, list[ScalarRow], Mapping[str, object]], bool | str,
    ]
    pre_06: Callable[
        [Path, list[ScalarRow], object, Mapping[str, object]], bool | str,
    ]
    ensure_02: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_03: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_04: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]
    ensure_05: Callable[
        [Path, list[ScalarRow], list[ScalarRow], Mapping[str, object], None],
        bool | str,
    ]


_DEAL_POLICY_11: Final[DealPolicyWriteSequentialTables] = (
    DealPolicyWriteSequentialTables(
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_03=(
            lambda directory, pooled, replicas, config: isinstance(
                pooled, list,
            )
        ),
        # The runtime class check accepts an arbitrary object before any domain
        # check.
        pre_06=(
            lambda directory, pooled, replicas, config: isinstance(
                replicas, list,
            )
        ),
        ensure_02=(
            lambda directory, pooled, replicas, config, result: all(
                (
                    directory.joinpath(f'{mode}-r{r}.csv').is_file()
                    for mode in ('population', 'conditional')
                    for r in (1, 2, 3)
                ),
            )
        ),
        ensure_03=(
            lambda directory, pooled, replicas, config, result: all(
                (
                    directory.joinpath(name + '.tex').is_file()
                    for name in (
                        'means',
                        'population-means',
                        'sds',
                        'population-sds',
                        'limits',
                        'replicates',
                    )
                ),
            )
        ),
        ensure_04=(
            lambda directory, pooled, replicas, config, result:
                '\\input{simulation-data/population-means.tex}'
            in directory.joinpath('means.tex').read_text(encoding='utf-8')
        ),
        ensure_05=(
            lambda directory, pooled, replicas, config, result:
                '\\input{simulation-data/population-sds.tex}'
            in directory.joinpath('sds.tex').read_text(encoding='utf-8')
        ),
    )
)


# Contract: Before call: directory is an instance of Path.
@deal.pre(_DEAL_POLICY_09.pre_01)
# Contract: Before call: directory is an existing directory.
@deal.pre(_DEAL_POLICY_09.pre_02)
# Contract: Before call: pooled is an instance of list.
@deal.pre(_DEAL_POLICY_11.pre_03)
# Contract: Before call: pooled is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_09.pre_04)
# Contract: Before call: for every row in pooled, row is an instance of dict.
@deal.pre(_DEAL_POLICY_09_COLLECTION.pre_05)
# Contract: Before call: replicas is an instance of list.
@deal.pre(_DEAL_POLICY_11.pre_06)
# Contract: Before call: replicas is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_09.pre_07)
# Contract: Before call: for every row in replicas, row is an instance of dict.
@deal.pre(_DEAL_POLICY_09_COLLECTION.pre_08)
# Contract: Before call: (config is an instance of dict; and 'seeds' belongs to
#   config).
@deal.pre(_DEAL_POLICY_09.pre_09)
# Contract: Before call: (config['seeds'] is an instance of (list, tuple); and
#   config['seeds'] is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_09.pre_10)
# Contract: On return: the _PUBLICATION.no_payload predicate accepts the value.
@deal.post(_PUBLICATION.no_payload)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, csv.Error, OverflowError.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow only these declared Deal effects: network, write, read.
@deal.has('network', 'write', 'read')
# Contract: Input/output relation: directory.joinpath('moments.csv') is an
#   existing file.
@deal.ensure(_DEAL_POLICY_09.ensure_01)
# Contract: Input/output relation: for every mode in ('population',
#   'conditional'), then r in (1, 2, 3), directory.joinpath(f'{mode}-r{r}.csv')
#   is an existing file.
@deal.ensure(_DEAL_POLICY_11.ensure_02)
# Contract: Input/output relation: for every name in ('means',
#   'population-means', 'sds', 'population-sds', 'limits', 'replicates'),
#   directory.joinpath(name + '.tex') is an existing file.
@deal.ensure(_DEAL_POLICY_11.ensure_03)
# Contract: Input/output relation:
#   '\\input{simulation-data/population-means.tex}' belongs to
#   directory.joinpath('means.tex').read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_11.ensure_04)
# Contract: Input/output relation:
#   '\\input{simulation-data/population-sds.tex}' belongs to
#   directory.joinpath('sds.tex').read_text(encoding='utf-8').
@deal.ensure(_DEAL_POLICY_11.ensure_05)
def write_sequential_tables(
    directory: Path,
    pooled: list[ScalarRow],
    replicas: list[ScalarRow],
    config: Mapping[str, object],
) -> None:
    """Serialize the Sequential project's finite and limiting-law tables.

    Inputs are scalar pooled and replicate records, in their established
    order, plus the base-seed configuration. Write the complete moments
    CSV, six finite-law subsets, six TeX tables, and the existing TeX
    inclusion references. Retain the distinction between population and
    conditional laws and between base and derived stream seeds.
    Missing required fields or representative replicate cases fail rather
    than inventing a numerical observation. No random sampling is done.
    """
    write_csv(directory.joinpath('moments.csv'), pooled)
    # Mode tags determine which rows appear in finite and limiting-law views.
    if any(
        not isinstance(row['mode'], str)
        or row['mode']
        not in {
            'population',
            'conditional',
            'population_limit',
            'conditional_limit',
        }
        for row in pooled + replicas
    ):
        raise ValueError('Sequential mode must identify a maintained law')
    finite = [
        row for row in pooled if row['mode'] in {'population', 'conditional'}
    ]
    # Cartesian inventory of (law mode, start count), in the original order.
    for case in product(('population', 'conditional'), (1, 2, 3)):
        write_csv(
            directory.joinpath(case[0] + '-r' + str(case[1]) + '.csv'),
            [
                row
                for row in finite
                if row['mode'] == case[0] and row['r'] == case[1]
            ],
        )
    # The finite-law mean and SD views share the same row-selection and
    # formatting algorithm. Only titles, headers, and numerical columns vary.
    # Generate each conditional/population pair before its inclusion link.
    for view in (
        SequentialFiniteView(
            'means',
            ('Target IQ', 'Observed IQ', 'MC SE (IQ)', '$|z_{mean}|$'),
            ('theory_mean_iq', 'mean_iq', 'mean_se_iq', 'mean_error_se'),
            'Conditional centres after the observed IQ-150 block',
            'Whole-battery population centres',
        ),
        SequentialFiniteView(
            'sds',
            ('Target SD', 'Observed SD', '95\\% lower', '95\\% upper'),
            ('theory_sd_iq', 'sd_iq', 'sd_low_iq', 'sd_high_iq'),
            'Conditional SD of actual outcomes (IQ points)',
            'Whole-battery population SD (IQ points)',
        ),
    ):
        for target in (
            SequentialTableTarget(
                'conditional', view.stem, view.conditional_title,
            ),
            SequentialTableTarget(
                'population', 'population-' + view.stem, view.population_title,
            ),
        ):
            write_table(
                directory.joinpath(target.stem + '.tex'),
                ['$r$', '$k$', *view.headings],
                [
                    [
                        format_number(count_fields(row, ('r',))['r']),
                        format_number(count_fields(row, ('k',))['k']),
                    ]
                    + [
                        format_number(
                            float(numeric_fields(row, (key,))[key]), 4,
                        )
                        for key in view.fields
                    ]
                    for row in finite
                    if row['mode'] == target.mode
                ],
                target.title,
            )
        with directory.joinpath(view.stem + '.tex').open(
            'a', encoding='utf-8',
        ) as stream:
            stream.write(
                '\\input{simulation-data/population-' + view.stem + '.tex}\n',
            )
    write_table(
        directory.joinpath('limits.tex'),
        ['$r$', 'Law', 'Target IQ', 'Observed IQ', 'Target SD', 'Observed SD'],
        [
            [
                format_number(count_fields(row, ('r',))['r']),
                'Pop.' if row['mode'] == 'population_limit' else 'Cond.',
            ]
            + [
                format_number(float(numeric_fields(row, (key,))[key]), 4)
                for key in (
                    'theory_mean_iq',
                    'mean_iq',
                    'theory_sd_iq',
                    'sd_iq',
                )
            ]
            for row in pooled
            if str(row['mode']).endswith('_limit')
        ],
        'Gaussian laws with the analytically calculated limiting parameters',
    )
    seed_rows: list[list[str]] = []
    seeds = config['seeds']
    if not isinstance(seeds, (list, tuple)) or not seeds:
        raise TypeError(
            'Sequential base seeds must be a nonempty list or tuple',
        )
    for replicate, seed in enumerate(cast(Sequence[object], seeds), 1):
        if not exact_python_int(seed):
            raise TypeError('Sequential base seeds must be Python integers')
        # Each r has a derived stream seed; group by replicate identity,
        # and display the base seed alongside the selected r=3 result.
        subset = [row for row in replicas if row['replicate'] == replicate]
        selected = next(
            (
                row
                for row in subset
                if row['r'] == 3
                and row['k'] == 10
                and row['mode'] == 'conditional'
            ),
            None,
        )
        if selected is None:
            raise ValueError(
                'Each sequential replicate must include r=3,k=10 conditional',
            )
        seed_rows.append(
            [
                format_number(
                    count_fields(selected, ('replicate',))['replicate'],
                ),
                format_number(int(seed)),
                format_number(
                    max(
                        abs(
                            float(
                                numeric_fields(row, ('mean_error_se',))[
                                    'mean_error_se'
                                ],
                            ),
                        )
                        for row in subset
                    ),
                    3,
                ),
                format_number(
                    float(numeric_fields(selected, ('mean_iq',))['mean_iq']),
                    4,
                ),
                format_number(
                    float(numeric_fields(selected, ('sd_iq',))['sd_iq']), 4,
                ),
            ],
        )
    write_table(
        directory.joinpath('replicates.tex'),
        [
            'Replicate',
            'Base seed',
            'Max $|z_{mean}|$',
            '$r=3,k=10$ mean IQ',
            'SD IQ',
        ],
        seed_rows,
        'Separate seeded runs; maxima cover all 24 laws',
    )

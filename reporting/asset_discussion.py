"""Write project-specific report tables and their recorded-run narratives.

Keep original display strings, row selections and numerical formatting.
Only the generic asset writer handles summary JSON, seed provenance and
shared diagnostics. Researcher/requester: Anders Hellström.
"""
import csv
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from library.python.numeric import exact_python_int, finite_real
from reporting.asset_event_tables import write_towers_tables
from reporting.asset_formatting import (
    ScalarRow,
    count_fields,
    format_number,
    numeric_fields,
)
from reporting.asset_moment_tables import (
    write_hoeflin_tables,
    write_sequential_tables,
)


class NarrativeInputs(NamedTuple):
    """Ordered scalar projections, output directory and display diagnostics."""

    directory: Path
    pooled: list[ScalarRow]
    replicas: list[ScalarRow]
    config: Mapping[str, object]
    ratios: list[float]


class NarrativeResult(NamedTuple):
    """Rendered discussion and displayed extreme rare-event counts."""

    discussion: str
    rare_min: int
    rare_max: int


type _InputCheck = Callable[[NarrativeInputs], bool]
type _OutputCheck = Callable[[NarrativeResult], bool]


class DealPolicyNarrative(NamedTuple):
    """Validate the recorded-run publication boundary without resampling."""

    input_type: Callable[[object], bool]
    directory: _InputCheck
    pooled: _InputCheck
    replicas: _InputCheck
    pooled_rows: _InputCheck
    replica_rows: _InputCheck
    configuration: _InputCheck
    ratios: _InputCheck
    result_type: Callable[[object], bool]
    starting_heading: _OutputCheck
    final_line: _OutputCheck
    native_count: _OutputCheck
    count_range: _OutputCheck


_DEAL_ARGS_NARRATIVE: Final[
    tuple[
        Callable[[object], bool],
        _InputCheck,
        _InputCheck,
        _InputCheck,
        _InputCheck,
        _InputCheck,
        _InputCheck,
        _InputCheck,
        Callable[[object], bool],
        _OutputCheck,
        _OutputCheck,
        _OutputCheck,
        _OutputCheck,
    ]
] = (
    # input_type
    lambda inputs: isinstance(
        inputs, NarrativeInputs,
    ),
    # directory
    lambda inputs: inputs.directory.is_dir(),
    # pooled
    lambda inputs: bool(inputs.pooled),
    # replicas
    lambda inputs: bool(inputs.replicas),
    # pooled_rows
    lambda inputs: all(
        isinstance(cast(object, row), dict) and bool(row)
        for row in inputs.pooled
    ),
    # replica_rows
    lambda inputs: all(
        isinstance(cast(object, row), dict) and bool(row)
        for row in inputs.replicas
    ),
    # configuration
    lambda inputs: all(
        exact_python_int(value) and value > 0
        for value in (
            inputs.config[key] for key in ('trials', 'chunk', 'replicates')
        )
    ),
    # ratios
    lambda inputs: all(
        finite_real(ratio) and ratio >= 0 for ratio in inputs.ratios
    ),
    # result_type
    lambda result: isinstance(
        result, NarrativeResult,
    ),
    # starting_heading
    lambda result: (
        result.discussion.startswith(
            r'\subsection{Specific observations in the recorded run}' + '\n',
        )
    ),
    # final_line
    lambda result: result.discussion.endswith('\n'),
    # native_count
    lambda result: (
        exact_python_int(result.rare_min) and exact_python_int(result.rare_max)
    ),
    # count_range
    lambda result: (
        0 <= result.rare_min <= result.rare_max
    ),
)


_DEAL_POLICY_NARRATIVE: Final[DealPolicyNarrative] = (
    DealPolicyNarrative(*_DEAL_ARGS_NARRATIVE)
)


# Contract: Require the typed publication input record.
@deal.pre(_DEAL_POLICY_NARRATIVE.input_type)
# Contract: The output directory already exists.
@deal.pre(_DEAL_POLICY_NARRATIVE.directory)
# Contract: At least one pooled record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled)
# Contract: At least one replicate record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.replicas)
# Contract: Every pooled row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled_rows)
# Contract: Every replicate row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.replica_rows)
# Contract: The original three simulation counts are positive native integers.
@deal.pre(_DEAL_POLICY_NARRATIVE.configuration)
# Contract: Displayed relative discrepancies are finite and nonnegative.
@deal.pre(_DEAL_POLICY_NARRATIVE.ratios)
# Contract: Return the narrative and two rare-event extrema together.
@deal.post(_DEAL_POLICY_NARRATIVE.result_type)
# Contract: The narrative opens with the recorded-run subsection.
@deal.post(_DEAL_POLICY_NARRATIVE.starting_heading)
# Contract: The narrative terminates with a TeX source newline.
@deal.post(_DEAL_POLICY_NARRATIVE.final_line)
# Contract: The displayed rare-event extrema must be native integers.
@deal.post(_DEAL_POLICY_NARRATIVE.native_count)
# Contract: The reported rare-event count range is ordered and nonnegative.
@deal.post(_DEAL_POLICY_NARRATIVE.count_range)
# Contract: Preserve the publication boundary's declared failures.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow the original publication effects only.
@deal.has('network', 'write', 'read')
def hoeflin_discussion(inputs: NarrativeInputs) -> NarrativeResult:
    """Write Hoeflin battery tables and coupled-size observations."""
    directory, pooled, replicas = (
        inputs.directory,
        inputs.pooled,
        inputs.replicas,
    )
    config = inputs.config
    write_hoeflin_tables(directory, pooled, replicas, config)
    # Hoeflin's narrative concerns the eight pooled battery sizes,
    # not the individual replicate counts used by the Towers writer.
    rare_counts = [
        count_fields(row, ('count_rare',))['count_rare'] for row in pooled
    ]
    rare_min, rare_max = min(rare_counts), max(rare_counts)
    first = next(row for row in pooled if row['n'] == 1)
    last = next(row for row in pooled if row['n'] == 1000)
    first_numbers = numeric_fields(first, ('mse',))
    last_numbers = numeric_fields(last, ('mse', 'observed_sd'))
    discussion = (
        r'\subsection{Specific observations in the recorded run}'
        + '\n'
        + 'At $n=1$ and $n=1000$, the observed factor-prediction MSEs are '
        + format_number(first_numbers['mse'])
        + ' and '
        + format_number(last_numbers['mse'])
        + ', respectively. The raw-mean SD at $n=1000$ is '
        + format_number(last_numbers['observed_sd'])
        + (
            r', close to its positive correlation floor $\sqrt{0.6}$; '
            r'the decreasing MSE concerns recovery of the simulated '
            r'factor, not removal of population differences. '
        )
        + 'The pooled rare count ranges from '
        + str(rare_min)
        + ' to '
        + str(rare_max)
        + (
            r' across the eight coupled sizes. A count on this scale '
            r'is sensitive to individual extreme draws; the exact '
            r'intervals quantify that uncertainty. The shared draws '
            r'prevent adding these eight counts as independent '
            r'evidence.'
        )
        + '\n'
    )
    return NarrativeResult(discussion, rare_min, rare_max)


# Contract: Require the typed publication input record.
@deal.pre(_DEAL_POLICY_NARRATIVE.input_type)
# Contract: The output directory already exists.
@deal.pre(_DEAL_POLICY_NARRATIVE.directory)
# Contract: At least one pooled record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled)
# Contract: At least one replicate record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.replicas)
# Contract: Every pooled row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled_rows)
# Contract: Every replicate row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.replica_rows)
# Contract: The original three simulation counts are positive native integers.
@deal.pre(_DEAL_POLICY_NARRATIVE.configuration)
# Contract: Displayed relative discrepancies are finite and nonnegative.
@deal.pre(_DEAL_POLICY_NARRATIVE.ratios)
# Contract: Return the narrative and two rare-event extrema together.
@deal.post(_DEAL_POLICY_NARRATIVE.result_type)
# Contract: The narrative opens with the recorded-run subsection.
@deal.post(_DEAL_POLICY_NARRATIVE.starting_heading)
# Contract: The narrative terminates with a TeX source newline.
@deal.post(_DEAL_POLICY_NARRATIVE.final_line)
# Contract: The displayed rare-event extrema must be native integers.
@deal.post(_DEAL_POLICY_NARRATIVE.native_count)
# Contract: The reported rare-event count range is ordered and nonnegative.
@deal.post(_DEAL_POLICY_NARRATIVE.count_range)
# Contract: Preserve the publication boundary's declared failures.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow the original publication effects only.
@deal.has('network', 'write', 'read')
def towers_discussion(inputs: NarrativeInputs) -> NarrativeResult:
    """Write Towers event tables and calibration observations."""
    directory, pooled, replicas = (
        inputs.directory,
        inputs.pooled,
        inputs.replicas,
    )
    calibrated, rare_case, rare_min, rare_max = write_towers_tables(
        directory, pooled, replicas,
    )
    nominal = next(row for row in pooled if row['label'] == 'E2')
    nominal_numbers = numeric_fields(nominal, ('union',))
    calibrated_numbers = numeric_fields(
        calibrated,
        (
            'union_low',
            'theory_union',
            'union_high',
            'union',
            'mean_error_se',
        ),
    )
    target_inside = (
        calibrated_numbers['union_low']
        <= calibrated_numbers['theory_union']
        <= calibrated_numbers['union_high']
    )
    discussion = (
        r'\subsection{Specific observations in the recorded run}'
        + '\n'
        + 'The nominal E2 rule admits '
        + str(nominal['union_count'])
        + ' of '
        + str(nominal['n_samples'])
        + ' pairs ('
        + format_number(100 * nominal_numbers['union'], 4)
        + r'\%), while OR2 admits '
        + str(calibrated['union_count'])
        + ' ('
        + format_number(100 * calibrated_numbers['union'], 4)
        + r'\%). The latter is '
        + format_number(calibrated_numbers['mean_error_se'], 3)
        + (
            ' binomial standard errors from its fixed model target. '
            'The target '
        )
        + ('is inside' if target_inside else 'is outside')
        + (
            r" this run's displayed 95\% Wilson interval. Such a "
            r'pointwise interval can miss a known target in a '
            r'correctly specified simulation; the much more '
            r'conservative, predeclared implementation diagnostic '
            r'still passes. The cutoff and seeds were not retuned.'
        )
        + '\n\n'
        + 'For Rare, '
        + str(rare_case['both'])
        + ' joint passes occur among '
        + str(rare_case['marginal_a'])
        + (
            ' passers of A. Thus the conditional estimate is based on '
            'that small actual denominator, not the full '
        )
        + str(rare_case['n_samples'])
        + (
            ' pairs. The conditional interval and the separate exact '
            'joint interval make the loss of rare-event precision '
            'visible.'
        )
        + '\n'
    )
    return NarrativeResult(discussion, rare_min, rare_max)


# Contract: Require the typed publication input record.
@deal.pre(_DEAL_POLICY_NARRATIVE.input_type)
# Contract: The output directory already exists.
@deal.pre(_DEAL_POLICY_NARRATIVE.directory)
# Contract: At least one pooled record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled)
# Contract: At least one replicate record must be present.
@deal.pre(_DEAL_POLICY_NARRATIVE.replicas)
# Contract: Every pooled row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.pooled_rows)
# Contract: Every replicate row has a nonempty scalar mapping.
@deal.pre(_DEAL_POLICY_NARRATIVE.replica_rows)
# Contract: The original three simulation counts are positive native integers.
@deal.pre(_DEAL_POLICY_NARRATIVE.configuration)
# Contract: Displayed relative discrepancies are finite and nonnegative.
@deal.pre(_DEAL_POLICY_NARRATIVE.ratios)
# Contract: Return the narrative and two rare-event extrema together.
@deal.post(_DEAL_POLICY_NARRATIVE.result_type)
# Contract: The narrative opens with the recorded-run subsection.
@deal.post(_DEAL_POLICY_NARRATIVE.starting_heading)
# Contract: The narrative terminates with a TeX source newline.
@deal.post(_DEAL_POLICY_NARRATIVE.final_line)
# Contract: The displayed rare-event extrema must be native integers.
@deal.post(_DEAL_POLICY_NARRATIVE.native_count)
# Contract: The reported rare-event count range is ordered and nonnegative.
@deal.post(_DEAL_POLICY_NARRATIVE.count_range)
# Contract: Preserve the publication boundary's declared failures.
@deal.raises(
    OSError, ValueError, TypeError, KeyError, csv.Error, OverflowError,
)
# Contract: Allow the original publication effects only.
@deal.has('network', 'write', 'read')
def sequential_discussion(inputs: NarrativeInputs) -> NarrativeResult:
    """Write sequential-law tables and finite-limit observations."""
    directory, pooled, replicas = (
        inputs.directory,
        inputs.pooled,
        inputs.replicas,
    )
    config = inputs.config
    ratios = inputs.ratios
    rare_min, rare_max = 0, 0
    write_sequential_tables(directory, pooled, replicas, config)
    selected = next(
        row
        for row in pooled
        if row['r'] == 2
        and row['k'] == 10
        and row['mode'] == 'conditional'
    )
    limit = next(
        row
        for row in pooled
        if row['r'] == 1 and row['mode'] == 'conditional_limit'
    )
    selected_numbers = numeric_fields(
        selected, ('mean_iq', 'sd_iq', 'theory_mean_iq', 'theory_sd_iq'),
    )
    limit_numbers = numeric_fields(limit, ('mean_iq', 'mean_error_se'))
    discussion = (
        r'\subsection{Specific observations in the recorded run}'
        + '\n'
        + (
            'With two observed IQ-150 scores and ten future scores, '
            'the simulated actual-mean centre is '
        )
        + format_number(selected_numbers['mean_iq'], 4)
        + ' IQ and its outcome SD is '
        + format_number(selected_numbers['sd_iq'], 4)
        + ' IQ, compared with targets '
        + format_number(selected_numbers['theory_mean_iq'], 4)
        + ' and '
        + format_number(selected_numbers['theory_sd_iq'], 4)
        + (
            '. These SD units describe a single actual mean, not its '
            'Monte Carlo estimation error. '
        )
        + 'For the one-start limiting law, the observed centre '
        + format_number(limit_numbers['mean_iq'], 4)
        + ' differs from target 130 by '
        + format_number(limit_numbers['mean_error_se'], 3)
        + (
            ' Monte Carlo standard errors. This small '
            'centre-estimation discrepancy is distinct from the '
            'limiting outcome SD of approximately 7.35 IQ\\@. '
            'The largest '
            'relative SD discrepancy over all laws is '
        )
        + format_number(100 * max(ratios, default=0), 4)
        + (
            r'\%; pointwise 95\% intervals are not simultaneous '
            r'guarantees across all 24 laws.'
        )
        + '\n'
    )
    return NarrativeResult(discussion, rare_min, rare_max)


type _SeedInput = Callable[[str, Mapping[str, object], int], bool]
type _SeedOutput = Callable[[str, Mapping[str, object], int, str], bool]


class DealPolicySeedProvenance(NamedTuple):
    """Preserve the observed discussion and append executed seed evidence."""

    discussion: Callable[[object, Mapping[str, object], int], bool]
    config: Callable[[str, object, int], bool]
    replicate_count: _SeedInput
    matching_count: _SeedInput
    heading: _SeedInput
    newline: _SeedInput
    result_type: Callable[[object], bool]
    prefix: _SeedOutput
    absent: _SeedOutput
    present: _SeedOutput
    label: _SeedOutput
    roots: _SeedOutput
    digest: _SeedOutput


_DEAL_ARGS_SEEDS: Final[
    tuple[
        Callable[[object, Mapping[str, object], int], bool],
        Callable[[str, object, int], bool],
        _SeedInput,
        _SeedInput,
        _SeedInput,
        _SeedInput,
        Callable[[object], bool],
        _SeedOutput,
        _SeedOutput,
        _SeedOutput,
        _SeedOutput,
        _SeedOutput,
        _SeedOutput,
    ]
] = (
    # discussion
    (
        lambda discussion, config, replicate_count: isinstance(discussion, str)
    ),
    # config
    (
        lambda discussion, config, replicate_count: isinstance(config, Mapping)
    ),
    # replicate_count
    lambda discussion, config, replicate_count: (
        exact_python_int(replicate_count) and replicate_count > 0
    ),
    # matching_count
    lambda discussion, config, replicate_count: (
        config.get('replicates') == replicate_count
    ),
    # heading
    lambda discussion, config, replicate_count: (
        discussion.startswith(r'\subsection{Specific observations')
    ),
    # newline
    lambda discussion, config, replicate_count: (
        discussion.endswith('\n')
    ),
    # result_type
    lambda result: isinstance(
        result, str,
    ),
    # prefix
    lambda discussion, config, replicate_count, result: (
        result.startswith(discussion)
    ),
    # absent
    lambda discussion, config, replicate_count, result: (
        config.get('seed_source') is not None or result == discussion
    ),
    # present
    (
        lambda discussion, config, replicate_count, result: (
            config.get('seed_source') is None or len(result) > len(discussion)
        )
    ),
    # label
    lambda discussion, config, replicate_count, result: (
        config.get('seed_source') is None
        or 'Executed seed provenance.' in result[len(discussion):]
    ),
    # roots
    lambda discussion, config, replicate_count, result: (
        config.get('seed_source') is None
        or ', '.join(
            str(root)
            for root in cast(Sequence[object], config['seeds'])
        ) in result[len(discussion):]
    ),
    # digest
    lambda discussion, config, replicate_count, result: (
        config.get('seed_source') is None
        or str(cast(Mapping[str, object], config['seed_source'])['sha256'])
        in result[len(discussion):]
    ),
)


_DEAL_POLICY_SEEDS: Final[DealPolicySeedProvenance] = (
    DealPolicySeedProvenance(*_DEAL_ARGS_SEEDS)
)


# Contract: The prior narrative is textual.
@deal.pre(_DEAL_POLICY_SEEDS.discussion)
# Contract: The executed configuration is a mapping.
@deal.pre(_DEAL_POLICY_SEEDS.config)
# Contract: Replicate count is a positive exact Python integer.
@deal.pre(_DEAL_POLICY_SEEDS.replicate_count)
# Contract: The replicate count is the one in the executed configuration.
@deal.pre(_DEAL_POLICY_SEEDS.matching_count)
# Contract: Preserve the recorded-run subsection identity.
@deal.pre(_DEAL_POLICY_SEEDS.heading)
# Contract: The incoming TeX subsection ends in a source newline.
@deal.pre(_DEAL_POLICY_SEEDS.newline)
# Contract: Return text without introducing another representation.
@deal.post(_DEAL_POLICY_SEEDS.result_type)
# Contract: Retain the complete original discussion byte-for-byte.
@deal.ensure(_DEAL_POLICY_SEEDS.prefix)
# Contract: No seed catalog means the discussion remains unchanged.
@deal.ensure(_DEAL_POLICY_SEEDS.absent)
# Contract: An executed catalog produces additional provenance text.
@deal.ensure(_DEAL_POLICY_SEEDS.present)
# Contract: The appended text explicitly labels executed seed provenance.
@deal.ensure(_DEAL_POLICY_SEEDS.label)
# Contract: Report the actual ordered root seeds without reordering.
@deal.ensure(_DEAL_POLICY_SEEDS.roots)
# Contract: Include the actual executed catalog digest.
@deal.ensure(_DEAL_POLICY_SEEDS.digest)
# Contract: Malformed seed metadata remains an explicit failure.
@deal.raises(ValueError)
# Contract: This text-only operation must not perform external I/O.
@deal.has()
def append_seed_provenance(
    discussion: str, config: Mapping[str, object], replicate_count: int,
) -> str:
    """Append the executed seed catalog to the original narrative text."""
    # Catalog provenance belongs to the generated discussion, not to a
    # manually edited seed label. Historical and small test records without
    # a catalog retain their original byte representation.
    seed_source = config.get('seed_source')
    if seed_source is not None:
        seed_digest = (
            cast(Mapping[object, object], seed_source).get('sha256')
            if isinstance(seed_source, Mapping)
            else None
        )
        root_values = cast(Sequence[object], config.get('seeds'))
        if (
            not isinstance(seed_digest, str)
            or re.fullmatch('[0-9a-f]{64}', seed_digest) is None
            or not isinstance(root_values, (list, tuple))
            or len(root_values) != replicate_count
            or not all(
                isinstance(root, int)
                and exact_python_int(root)
                and 0 <= root < 2**32
                for root in root_values
            )
        ):
            raise ValueError('Expected catalog digest and ordered roots')
        discussion += (
            '\n'
            + r'\par\begingroup\raggedright\noindent'
            + r'\textbf{Executed seed provenance.} '
            + 'Ordered root seeds: '
            + ', '.join(str(root) for root in root_values)
            + '. Catalog SHA-256: '
            + r'\nolinkurl{'
            + seed_digest
            + '}. The values above are tied to this executed campaign.'
            + r'\par\endgroup'
            + '\n'
        )
    return discussion

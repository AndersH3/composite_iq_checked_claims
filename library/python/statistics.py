"""Public compatibility surface for the canonical statistical library.

Moment, event and replicate calculations are implemented in dedicated
modules, with the same contracted function identities exposed here.
"""

from library.python import (
    statistics_events,
    statistics_moments,
    statistics_pooling,
    statistics_project_exports,
    statistics_schema,
)

COMMON = statistics_project_exports.COMMON
HOEFLIN = statistics_project_exports.HOEFLIN
MOMENT_META = statistics_project_exports.MOMENT_META
PROJECTS = statistics_project_exports.PROJECTS
SEQUENTIAL = statistics_project_exports.SEQUENTIAL
TOWERS = statistics_project_exports.TOWERS

# Bind public and historical private names directly to their owners.
# Assignment preserves object identity, including the original Deal wrappers
# and the runtime classes used as type annotations.
EVENT_CASE_FIELDS = statistics_schema.EVENT_CASE_FIELDS
EVENT_META = statistics_schema.EVENT_META
AdmissionRow = statistics_schema.AdmissionRow
GridRow = statistics_schema.GridRow
sample_identifiers = statistics_schema.sample_identifiers

MomentEstimateRequest = statistics_moments.MomentEstimateRequest
MomentEstimates = statistics_moments.MomentEstimates
SequentialIQRequest = statistics_moments.SequentialIQRequest
_sequential_iq_fields = statistics_moments.sequential_iq_fields
moment_estimates = statistics_moments.moment_estimates
moment_result = statistics_moments.moment_result

EventEstimates = statistics_events.EventEstimates
_conditional_wilson = statistics_events.conditional_wilson
event_estimates = statistics_events.event_estimates
event_result = statistics_events.event_result

_pool_case_group = statistics_pooling.pool_case_group
_pool_moment_group = statistics_pooling.pool_moment_group
_replicate_moments = statistics_pooling.replicate_moments
_replicate_partition = statistics_pooling.replicate_partition
pool_rows = statistics_pooling.pool_rows

_event_estimates = event_estimates
_moment_estimates = moment_estimates
_sample_identifiers = sample_identifiers


__all__: list[str] = []
__all__ += statistics_project_exports.__all__
__all__ += [
    'EVENT_CASE_FIELDS',
    'EVENT_META',
    'AdmissionRow',
    'GridRow',
    'sample_identifiers',
    '_sequential_iq_fields',
    'MomentEstimateRequest',
    'MomentEstimates',
    'SequentialIQRequest',
    'moment_estimates',
    'moment_result',
    '_conditional_wilson',
    'EventEstimates',
    'event_estimates',
    'event_result',
    '_pool_moment_group',
    '_replicate_partition',
    '_replicate_moments',
    '_pool_case_group',
    'pool_rows',
    '_event_estimates',
    '_moment_estimates',
    '_sample_identifiers',
]

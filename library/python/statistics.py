"""Public compatibility surface for the canonical statistical library.

Moment, event and replicate calculations are implemented in dedicated
modules, with the same contracted function identities exposed here.
"""

from library.python import statistics_project_exports
from library.python.statistics_events import (
    EventEstimates,
    event_estimates,
    event_result,
)
from library.python.statistics_events import (
    conditional_wilson as _conditional_wilson,
)
from library.python.statistics_moments import (
    MomentEstimateRequest,
    MomentEstimates,
    SequentialIQRequest,
    moment_estimates,
    moment_result,
)
from library.python.statistics_moments import (
    sequential_iq_fields as _sequential_iq_fields,
)
from library.python.statistics_pooling import (
    pool_case_group as _pool_case_group,
)
from library.python.statistics_pooling import (
    pool_moment_group as _pool_moment_group,
)
from library.python.statistics_pooling import (
    pool_rows,
)
from library.python.statistics_pooling import (
    replicate_moments as _replicate_moments,
)
from library.python.statistics_pooling import (
    replicate_partition as _replicate_partition,
)
from library.python.statistics_schema import (
    EVENT_CASE_FIELDS,
    EVENT_META,
    AdmissionRow,
    GridRow,
    sample_identifiers,
)

COMMON = statistics_project_exports.COMMON
HOEFLIN = statistics_project_exports.HOEFLIN
MOMENT_META = statistics_project_exports.MOMENT_META
PROJECTS = statistics_project_exports.PROJECTS
SEQUENTIAL = statistics_project_exports.SEQUENTIAL
TOWERS = statistics_project_exports.TOWERS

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

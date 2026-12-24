"""Backwards-compatible import facade for the centralized report statistics.

Canonical implementation: library.python.statistics. Do not add computations
here; Hoeflin/Ferguson, Towers and Sequential statistics share the same code.
"""

from library.python import statistics as canonical_statistics
from library.python import statistics_project_exports

COMMON = canonical_statistics.COMMON
HOEFLIN = canonical_statistics.HOEFLIN
MOMENT_META = canonical_statistics.MOMENT_META
PROJECTS = canonical_statistics.PROJECTS
SEQUENTIAL = canonical_statistics.SEQUENTIAL
TOWERS = canonical_statistics.TOWERS
EVENT_META = canonical_statistics.EVENT_META
event_result = canonical_statistics.event_result
moment_result = canonical_statistics.moment_result
pool_rows = canonical_statistics.pool_rows

# Explicitly preserve the historical public API. These imports are
# intentional re-exports, not unused implementations.
__all__: list[str] = []
__all__ += statistics_project_exports.__all__
__all__ += [
    'EVENT_META',
    'moment_result',
    'event_result',
    'pool_rows',
]

"""Backwards-compatible import facade for the centralized report statistics.

Canonical implementation: library.python.statistics. Do not add computations
here; Hoeflin/Ferguson, Towers and Sequential statistics share the same code.
"""

from library.python import statistics as canonical_statistics
from library.python.statistics import (
    EVENT_META as EVENT_META,
    event_result as event_result,
    moment_result as moment_result,
    pool_rows as pool_rows,
)

COMMON = canonical_statistics.COMMON
HOEFLIN = canonical_statistics.HOEFLIN
MOMENT_META = canonical_statistics.MOMENT_META
PROJECTS = canonical_statistics.PROJECTS
SEQUENTIAL = canonical_statistics.SEQUENTIAL
TOWERS = canonical_statistics.TOWERS

# Explicitly preserve the historical public API. These imports are
# intentional re-exports, not unused implementations.
__all__ = [
    *canonical_statistics.REPORTING_SCHEMA_EXPORTS,
    'EVENT_META',
    'moment_result',
    'event_result',
    'pool_rows',
]

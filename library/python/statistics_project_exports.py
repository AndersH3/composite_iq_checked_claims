"""Shared public project identifiers and moment metadata for both facades.

The schema implementation remains the only owner of these objects; this
module declares the exact common export surface for both compatibility
facades without reconstructing the names dynamically.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

from library.python import statistics_schema

COMMON = statistics_schema.COMMON
HOEFLIN = statistics_schema.HOEFLIN
MOMENT_META = statistics_schema.MOMENT_META
PROJECTS = statistics_schema.PROJECTS
SEQUENTIAL = statistics_schema.SEQUENTIAL
TOWERS = statistics_schema.TOWERS

__all__ = [
    'HOEFLIN',
    'TOWERS',
    'SEQUENTIAL',
    'PROJECTS',
    'COMMON',
    'MOMENT_META',
]

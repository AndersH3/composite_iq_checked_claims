"""Typed namespace for the existing Dask simulation command-line parser.

Keep resource and graph options shared with the optional distributed
executor without loading its worker dependencies during local execution.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""
import argparse


class _SimulationArguments(argparse.Namespace):
    """Fields populated by the maintained simulation CLI parser.

    The parser owns conversion, defaults, choices and help text; the
    existing checks below continue to enforce the numerical domain.
    """

    trials: int
    chunk: int
    replicates: int
    workers: int
    engine: str
    scheduler: str
    memory_limit: str
    dashboard_address: str | None
    performance_report: str | None
    plan: bool
    pdf: bool


SimulationArguments = _SimulationArguments

"""Typed namespace for the existing Dask simulation command-line parser.

Keep resource and graph options shared with the optional distributed
executor without loading its worker dependencies during local execution.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""
import argparse
from collections.abc import Callable
from typing import Final, NamedTuple, TypedDict, cast

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    'BoundCommandArguments',
    'SimulationArguments',
    '_DEAL_POLICY_COMMAND_ARGUMENTS',
]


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


class BoundCommandArguments(TypedDict):
    """The exact short-signature argument bound by Deal for either CLI."""

    argv: list[str] | None


class DealPolicyCommandArguments(NamedTuple):
    """Shared argument-list shape and literal NUL exclusion for both CLIs."""

    argv_strings: Callable[[BoundCommandArguments], bool | str]


_DEAL_ARGS_COMMAND_ARGUMENTS: Final[
    tuple[
        Callable[[BoundCommandArguments], bool | str],
    ]
] = (
    # argv_strings
    (
        lambda _: (
            _['argv'] is None
            or (
                isinstance(cast(object, _['argv']), list)
                and all(
                    isinstance(cast(object, arg), str) and '\x00' not in arg
                    for arg in _['argv']
                )
            )
        )
    ),
)


_DEAL_POLICY_COMMAND_ARGUMENTS: Final[DealPolicyCommandArguments] = (
    DealPolicyCommandArguments(*_DEAL_ARGS_COMMAND_ARGUMENTS)
)

"""Construct the test-only lazy Towers reference task without executing it.

Maintain an independent Dask factory boundary for both the graph-budget and
numerical-law tests. Researcher/requester: Anders Hellström.
AI-assisted implementation.
"""

from collections.abc import Callable, Mapping, Sized
from typing import Final, NamedTuple, cast

import deal
from conftest import protected_history_intact, reference_inputs_intact
from dask.delayed import Delayed
from dask.highlevelgraph import HighLevelGraph

from reporting import simulate
from reporting.block_simulations import delayed

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    '_DEAL_POLICY_TEST_ROW_SCHEMA',
    'towers_reference_task',
]


class DealPolicyReferenceTask(NamedTuple):
    """Protect source identity, reference evidence and lazy graph shape."""

    project: Callable[[str], bool] = lambda project: (
        project == 'towers-multiple-test-admissions'
    )
    known_project: Callable[[str], bool] = lambda project: (
        project in simulate.PROJECTS
    )
    root: Callable[[str], bool] = lambda project: simulate.ROOT.is_absolute()
    verifier: Callable[[str], bool] = lambda project: simulate.ROOT.joinpath(
        'analyses', project, 'scripts', 'verify_calculations.py',
    ).is_file()
    analytic: Callable[[str], bool] = lambda project: simulate.ROOT.joinpath(
        'library', 'python', 'towers_analytic.py',
    ).is_file()
    reference: Callable[[str], bool] = lambda project: (
        reference_inputs_intact()
    )
    history: Callable[[str], bool] = lambda project: protected_history_intact()
    delayed_type: Callable[[object], bool] = lambda result: isinstance(
        result, Delayed,
    )
    key: Callable[[Delayed], bool] = lambda result: isinstance(
        cast(object, result.key), str,
    )
    prefix: Callable[[Delayed], bool] = lambda result: (
        isinstance(cast(object, result.key), str)
        and cast(str, result.key).startswith('reference_data-')
    )
    graph: Callable[[Delayed], bool] = lambda result: isinstance(
        cast(object, result.dask), HighLevelGraph,
    )
    singleton: Callable[[Delayed], bool] = lambda result: (
        isinstance(cast(object, result.dask), Sized)
        and len(cast(Sized, result.dask)) == 1
    )
    own_key: Callable[[Delayed], bool] = lambda result: (
        result.key in result.dask
    )
    unchanged: Callable[[Delayed], bool] = lambda result: (
        reference_inputs_intact()
    )
    retained: Callable[[Delayed], bool] = lambda result: (
        protected_history_intact()
    )


_DEAL_POLICY_REFERENCE_TASK: Final[DealPolicyReferenceTask] = (
    DealPolicyReferenceTask()
)


# Contract: Only the Towers analytic reference is requested.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.project)
# Contract: Verify the project exists in the maintained inventory.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.known_project)
# Contract: The reference source root must be absolute.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.root)
# Contract: Preserve the original verifier facade source boundary.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.verifier)
# Contract: Verify that the actual quadrature implementation exists.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.analytic)
# Contract: The recorded reference inputs must retain their integrity.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.reference)
# Contract: Historical evidence must be intact before graph construction.
@deal.pre(_DEAL_POLICY_REFERENCE_TASK.history)
# Contract: Dask must return a real public Delayed instance.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.delayed_type)
# Contract: The task is addressed by a string key.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.key)
# Contract: The key must identify the original reference data callable.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.prefix)
# Contract: The lazy graph uses the actual Dask HighLevelGraph type.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.graph)
# Contract: Only one reference task is introduced into the graph.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.singleton)
# Contract: The task's key must be present in its graph.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.own_key)
# Contract: The reference inputs must remain unchanged.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.unchanged)
# Contract: Historical publication evidence must remain intact.
@deal.post(_DEAL_POLICY_REFERENCE_TASK.retained)
# Contract: Retain the test assertion on malformed factory results.
@deal.raises(AssertionError)
# Contract: Allow the original Dask transport, source reads and imports.
@deal.has('network', 'read', 'import')
def towers_reference_task(project: str) -> Delayed:
    """Create the one genuine reference task shared by the two tests."""
    raw_reference: object = delayed(simulate.reference_data)(project)
    if not isinstance(raw_reference, Delayed):
        raise AssertionError
    return raw_reference


class DealPolicyTestRowSchema(NamedTuple):
    """Independently check the container and textual keys of resolved rows."""

    textual_keys: Callable[[tuple[object, ...]], bool]


_DEAL_ARGS_TEST_ROW_SCHEMA: Final[
    tuple[
        Callable[[tuple[object, ...]], bool],
    ]
] = (
    # textual_keys
    (
        lambda rows: all(
            isinstance(item, dict)
            and all(
                isinstance(key, str)
                for key in cast(Mapping[object, object], item)
            )
            for item in rows
        )
    ),
)


_DEAL_POLICY_TEST_ROW_SCHEMA: Final[DealPolicyTestRowSchema] = (
    DealPolicyTestRowSchema(*_DEAL_ARGS_TEST_ROW_SCHEMA)
)

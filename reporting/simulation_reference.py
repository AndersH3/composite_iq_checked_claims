"""Resolve and validate content-addressed analytical simulation reference data.

Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import math
import runpy
from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)
from dataclasses import dataclass
from typing import (
    Final,
    NamedTuple,
    cast,
)

import deal
from scipy import (
    optimize,
    stats,
)

from library.python.numeric import (
    exact_python_int,
    finite_real,
)
from reporting.block_simulations import (
    ReferenceCase,
    ReferenceData,
)
from reporting.provenance import digest
from reporting.simulation_model import (
    PROJECTS,
    ROOT,
)

# Explicit interface for shared graph/data-policy ownership.
__all__ = [
    '_PolicyValidator2',
    '_PolicyValidator5',
    'checked_reference_joint',
    'reference_data',
]

# The run_path export has a known argument shape but an untrusted return
# value. Keep the scalar boundary distinct from the map-projection helper:
# the latter correctly permits KeyError for arbitrary report column names.
_ReferenceJoint = Callable[[float, float, float], object]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[_ReferenceJoint, float, float, float], bool]
type _PolicyValidator2 = Callable[[object], bool]
type _PolicyValidator3 = Callable[[int | float], bool]
type _PolicyValidator4 = (
    Callable[[_ReferenceJoint, float, float, float, int | float], bool]
)


class DealPolicyCheckedReferenceJoint(NamedTuple):
    """Immutable named validators for checked reference joint."""

    callable: Callable[[object, float, float, float], bool] = (
        lambda joint_tail, a, b, rho: callable(joint_tail)
    )
    finite_a: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(a)
    finite_b: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(b)
    finite_rho: _PolicyValidator1 = lambda joint_tail, a, b, rho: finite_real(
        rho,
    )
    domain_a: _PolicyValidator1 = lambda joint_tail, a, b, rho: -8 <= a <= 8
    domain_b: _PolicyValidator1 = lambda joint_tail, a, b, rho: -8 <= b <= 8
    domain_rho: _PolicyValidator1 = lambda joint_tail, a, b, rho: (
        -0.95 <= rho <= 0.95
    )
    real: _PolicyValidator2 = lambda result: (
        isinstance(result, (int, float)) and (not isinstance(result, bool))
    )
    nonnegative: _PolicyValidator3 = lambda result: result >= 0
    probability: _PolicyValidator3 = lambda result: result <= 1 + 5e-14
    # The same numerical tolerance and marginal bounds as the maintained

    # reference quadrature protect consumers of the dynamic scalar export.
    lower: _PolicyValidator4 = lambda joint_tail, a, b, rho, result: (
        max(
            0,
            float(stats.norm.sf(a)) + float(stats.norm.sf(b)) - 1,
        )
        - 5e-14
        <= result
    )
    upper: _PolicyValidator4 = lambda joint_tail, a, b, rho, result: (
        result <= min(float(stats.norm.sf(a)), float(stats.norm.sf(b))) + 5e-14
    )


_DEAL_POLICY_01: Final[DealPolicyCheckedReferenceJoint] = (
    DealPolicyCheckedReferenceJoint()
)


# Contract: Before call: joint_tail is callable.
@deal.pre(_DEAL_POLICY_01.callable)
# Contract: Before call: a is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_a)
# Contract: Before call: b is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_b)
# Contract: Before call: rho is finite and real-valued.
@deal.pre(_DEAL_POLICY_01.finite_rho)
# Contract: Before call: a lies in [-8, 8].
@deal.pre(_DEAL_POLICY_01.domain_a)
# Contract: Before call: b lies in [-8, 8].
@deal.pre(_DEAL_POLICY_01.domain_b)
# Contract: Before call: rho lies in [-0.95, 0.95].
@deal.pre(_DEAL_POLICY_01.domain_rho)
# Contract: On return: (result is an instance of (int, float); and result is
#   not an instance of bool).
@deal.post(_DEAL_POLICY_01.real)
# Contract: On return: the math.isfinite predicate accepts the value.
@deal.post(math.isfinite)
# Contract: On return: result is at least 0.
@deal.post(_DEAL_POLICY_01.nonnegative)
# Contract: On return: result is at most 1 + 5e-14.
@deal.post(_DEAL_POLICY_01.probability)
# Contract: Input/output relation: max(0, float(stats.norm.sf(a)) +
#   float(stats.norm.sf(b)) - 1) - 5e-14 is at most result.
@deal.ensure(_DEAL_POLICY_01.lower)
# Contract: Input/output relation: result is at most
#   min(float(stats.norm.sf(a)), float(stats.norm.sf(b))) + 5e-14.
@deal.ensure(_DEAL_POLICY_01.upper)
# Contract: Permit only these exception types to escape: TypeError, ValueError.
@deal.raises(TypeError, ValueError)
# Contract: Allow only these declared Deal effects: network.
@deal.has('network')
def checked_reference_joint(
    joint_tail: _ReferenceJoint, a: float, b: float, rho: float,
) -> int | float:
    """Validate one externally exported scalar Gaussian joint probability.

    Invoke the maintained SciPy quadrature exactly once. Reject a non-real
    or nonfinite value without coercion, even when Deal is disabled, and
    check its probability and Frechet bounds against the two marginal
    survival probabilities. The cutoff and correlation domains match the
    maintained quadrature; no synthetic dictionary or missing-key failure
    belongs to this scalar interface. Valid results retain their original
    numeric value, so neither the root solver nor reference records round
    or otherwise transform the integral.
    """
    value = joint_tail(a, b, rho)
    if not finite_real(value):
        raise TypeError('Towers joint reference requires a finite real number')
    p_a, p_b = float(stats.norm.sf(a)), float(stats.norm.sf(b))
    if (
        not 0 <= value <= 1 + 5e-14
        or not max(0, p_a + p_b - 1) - 5e-14 <= value <= min(p_a, p_b) + 5e-14
    ):
        raise ValueError('Towers joint reference violates probability bounds')
    return value


# Keep dynamic export validation separate from the quadrature: it never
# loads a module, calls the untrusted export, or changes case probabilities.
type _ReferenceInputCase = tuple[str, int | float, int | float]
type _ReferenceExports = tuple[_ReferenceJoint, list[_ReferenceInputCase]]
type _ExportCheck = Callable[[_ReferenceExports], bool]
type _ExportRelation = Callable[
    [Mapping[str, object], _ReferenceExports], bool,
]


class DealPolicyReferenceExports(NamedTuple):
    """Validate the original callable and ordered input-case schema."""

    mapping: Callable[[object], bool]
    pair: Callable[[object], bool]
    callable_export: _ExportCheck
    list_cases: _ExportCheck
    rows: _ExportCheck
    width: _ExportCheck
    names: _ExportCheck
    finite_a: _ExportCheck
    finite_b: _ExportCheck
    joint_identity: _ExportRelation
    case_count: _ExportRelation
    ordered_names: _ExportRelation
    unchanged_a: _ExportRelation
    unchanged_b: _ExportRelation


_DEAL_ARGS_REFERENCE_EXPORTS: Final[
    tuple[
        Callable[[object], bool],
        Callable[[object], bool],
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportCheck,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
        _ExportRelation,
    ]
] = (
    # mapping
    lambda library: isinstance(
        library, Mapping,
    ),
    # pair
    lambda result: (
        isinstance(result, tuple)
        and len(cast(tuple[object, ...], result)) == 2
    ),
    # callable_export
    lambda result: callable(result[0]),
    # list_cases
    lambda result: isinstance(
        cast(object, result[1]), list,
    ),
    # rows
    lambda result: all(
        isinstance(cast(object, row), tuple) for row in result[1]
    ),
    # width
    lambda result: all(
        len(row) == 3 for row in result[1]
    ),
    # names
    lambda result: all(
        isinstance(cast(object, row[0]), str) for row in result[1]
    ),
    # finite_a
    lambda result: all(
        finite_real(row[1]) for row in result[1]
    ),
    # finite_b
    lambda result: all(
        finite_real(row[2]) for row in result[1]
    ),
    # joint_identity
    lambda library, result: (
        result[0] is library['joint_tail']
    ),
    # case_count
    lambda library, result: (
        len(result[1]) == len(cast(tuple[object, ...], library['CASES']))
    ),
    # ordered_names
    lambda library, result: all(
        row[0] is original[0]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
    # unchanged_a
    lambda library, result: all(
        row[1] is original[1]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
    # unchanged_b
    lambda library, result: all(
        row[2] is original[2]
        for row, original in zip(
            result[1], cast(tuple[_ReferenceInputCase, ...], library['CASES']),
            strict=True,
        )
    ),
)


_DEAL_POLICY_REFERENCE_EXPORTS: Final[DealPolicyReferenceExports] = (
    DealPolicyReferenceExports(*_DEAL_ARGS_REFERENCE_EXPORTS)
)


# Contract: Accept a mapping of the dynamically exported names.
@deal.pre(_DEAL_POLICY_REFERENCE_EXPORTS.mapping)
# Contract: Return exactly the callable and its normalized case list.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.pair)
# Contract: The first field can be invoked by the caller.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.callable_export)
# Contract: The second field is an ordered Python list.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.list_cases)
# Contract: Every case is a tuple.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.rows)
# Contract: Each case contains exactly three fields.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.width)
# Contract: Every case identifier is a string.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.names)
# Contract: Each first marginal is an exact finite real scalar.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.finite_a)
# Contract: Each second marginal is an exact finite real scalar.
@deal.post(_DEAL_POLICY_REFERENCE_EXPORTS.finite_b)
# Contract: Preserve the original callable identity, without wrapping it.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.joint_identity)
# Contract: Preserve the number of original cases.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.case_count)
# Contract: Preserve each case identifier and its ordinal position.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.ordered_names)
# Contract: Preserve the original first marginal objects in case order.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.unchanged_a)
# Contract: Preserve the original second marginal objects in case order.
@deal.ensure(_DEAL_POLICY_REFERENCE_EXPORTS.unchanged_b)
# Contract: Reject invalid export schemas and cell domains explicitly.
@deal.raises(TypeError, ValueError)
# Contract: Permit scheduler transport without performing any file writes.
@deal.has('network')
def _checked_reference_exports(
    library: Mapping[str, object],
) -> _ReferenceExports:
    """Check dynamic Towers exports without evaluating the scalar callable.

    Validate every case before the reference root solver starts. Retain
    original field values, row order and the exact error messages, so this
    schema check cannot change quadrature or simulation results.
    """
    raw_joint = library.get('joint_tail')
    raw_cases = library.get('CASES')
    if not callable(raw_joint) or not isinstance(raw_cases, tuple):
        raise TypeError(
            'Towers reference requires a callable joint_tail and tuple '
            'CASES',
        )
    joint_tail = cast(_ReferenceJoint, raw_joint)
    case_rows = cast(Sequence[object], raw_cases)
    checked_cases: list[_ReferenceInputCase] = []
    for row in case_rows:
        if not isinstance(row, tuple):
            raise TypeError('Towers reference case must be a tuple')
        cells = cast(Sequence[object], row)
        if len(cells) != 3:
            raise ValueError(
                'Towers reference case must have three fields',
            )
        name, p_a, p_b = cells
        if (
            not isinstance(name, str)
            or not finite_real(p_a)
            or not finite_real(p_b)
        ):
            raise ValueError(
                'Towers reference case contains invalid fields',
            )
        checked_cases.append((name, p_a, p_b))
    return joint_tail, checked_cases


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator5 = Callable[[object], bool | str]
type _PolicyValidator6 = Callable[[ReferenceData], bool | str]


# Typed predicates for reference_data; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyReferenceData(NamedTuple):
    """Immutable named validators for reference data."""

    pre_01: Callable[[str], bool | str] = lambda project: project in PROJECTS
    post_02: _PolicyValidator5 = lambda result: (
        isinstance(result, dict)
        and set(cast(Mapping[object, object], result).keys())
        == {'project', 'sources', 'cases'}
    )
    post_03: Callable[[Mapping[str, object]], bool | str] = lambda result: (
        isinstance(result['cases'], list)
        and isinstance(result['sources'], list)
    )
    post_04: _PolicyValidator6 = lambda result: (
        len(result['cases']) == (5 if result['project'] == PROJECTS[1] else 0)
    )
    post_05: _PolicyValidator6 = lambda result: (
        len(result['sources'])
        == (2 if result['project'] == PROJECTS[1] else 0)
    )
    ensure_06: Callable[[str, ReferenceData], bool | str] = (
        lambda project, result: result['project'] == project
    )


_DEAL_POLICY_02: Final[DealPolicyReferenceData] = DealPolicyReferenceData()


@dataclass(frozen=True, slots=True)
class DealPolicyReferenceDataCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_07: _PolicyValidator6
    post_08: _PolicyValidator6
    post_09: _PolicyValidator6
    post_10: _PolicyValidator6
    post_13: _PolicyValidator6
    post_14: _PolicyValidator6
    post_15: _PolicyValidator6


_DEAL_POLICY_02_COLLECTION: Final[DealPolicyReferenceDataCollectionChecks] = (
    DealPolicyReferenceDataCollectionChecks(
        post_07=(
            lambda result: all(
                (len(row['sha256']) == 64 for row in result['sources']),
            )
        ),
        # Runtime class checks widen the inspected value to object; no schema
        # or narrower type is asserted, and Deal still evaluates isinstance.
        post_08=(
            lambda result: all(
                (
                    isinstance(cast(object, row['path']), str)
                    and (not row['path'].startswith('/'))
                    for row in result['sources']
                ),
            )
        ),
        post_09=(
            lambda result: (
                len({row['path'] for row in result['sources']})
                == len(result['sources'])
            )
        ),
        post_10=(
            lambda result: (
                len({row['case_index'] for row in result['cases']})
                == len(result['cases'])
            )
        ),
        post_13=(
            lambda result: all(
                (
                    0 < case['p_a'] < 1 and 0 < case['p_b'] < 1
                    for case in result['cases']
                ),
            )
        ),
        post_14=(
            lambda result: all(
                (
                    exact_python_int(case['case_index'])
                    and 1 <= case['case_index'] <= 5
                    for case in result['cases']
                ),
            )
        ),
        post_15=(
            lambda result: all(
                (
                    source['path'].endswith('.py')
                    for source in result['sources']
                ),
            )
        ),
    )
)


# Contract: Before call: project belongs to PROJECTS.
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: On return: (result is an instance of dict; and the set of the keys
#   of result equals {'project', 'sources', 'cases'}).
@deal.post(_DEAL_POLICY_02.post_02)
# Contract: On return: (result['cases'] is an instance of list; and
#   result['sources'] is an instance of list).
@deal.post(_DEAL_POLICY_02.post_03)
# Contract: On return: the number of items in result['cases'] equals 5 if
#   result['project'] == PROJECTS[1] else 0.
@deal.post(_DEAL_POLICY_02.post_04)
# Contract: On return: the number of items in result['sources'] equals 2 if
#   result['project'] == PROJECTS[1] else 0.
@deal.post(_DEAL_POLICY_02.post_05)
# Contract: Input/output relation: result['project'] equals project.
@deal.ensure(_DEAL_POLICY_02.ensure_06)
# Contract: On return: for every row in result['sources'], the number of items
#   in row['sha256'] equals 64.
@deal.post(_DEAL_POLICY_02_COLLECTION.post_07)
# Contract: On return: for every row in result['sources'], (row['path'] is an
#   instance of str; and it is not the case that row['path'] starts with '/').
@deal.post(_DEAL_POLICY_02_COLLECTION.post_08)
# Contract: On return: the number of items in {row['path'] for row in
#   result['sources']} equals the number of items in result['sources'].
@deal.post(_DEAL_POLICY_02_COLLECTION.post_09)
# Contract: On return: the number of items in {row['case_index'] for row in
#   result['cases']} equals the number of items in result['cases'].
@deal.post(_DEAL_POLICY_02_COLLECTION.post_10)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, ImportError.
@deal.raises(OSError, ValueError, TypeError, ImportError)
# Contract: Allow only these declared Deal effects: network, read, import.
@deal.has('network', 'read', 'import')
# Contract: On return: for every case in result['cases'], (case['p_a'] lies in
#   (0, 1); and case['p_b'] lies in (0, 1)).
@deal.post(_DEAL_POLICY_02_COLLECTION.post_13)
# Contract: On return: for every case in result['cases'], (case['case_index']
#   has the exact built-in integer type; and case['case_index'] lies in [1,
#   5]).
@deal.post(_DEAL_POLICY_02_COLLECTION.post_14)
# Contract: On return: for every source in result['sources'], source['path']
#   ends with '.py'.
@deal.post(_DEAL_POLICY_02_COLLECTION.post_15)
def reference_data(project: str) -> ReferenceData:
    """Compute numerical reference cases without importing a retired simulator.

    SciPy/NumPy and the maintained Python calculation modules own the
    reference quadrature. Sources are SHA-256 recorded for reproducibility.
    """
    sources: list[dict[str, str]] = []
    cases: list[ReferenceCase] = []
    if project == PROJECTS[1]:
        script_path = ROOT.joinpath(
            'analyses', project, 'scripts', 'verify_calculations.py',
        )
        # run_path documents a dictionary of exported names, not their
        # value types. Check the actual maintained exports before consuming
        # them; a callable's result remains an arbitrary object.
        joint_tail, checked_cases = _checked_reference_exports(
            cast(Mapping[str, object], runpy.run_path(str(script_path))),
        )
        # Account for both the compatibility facade and the exact
        # defining implementation of the reference integral.
        sources.extend(
            {
                'path': path.relative_to(ROOT).as_posix(),
                'sha256': digest(path),
            }
            for path in (
                script_path,
                ROOT.joinpath('library', 'python', 'towers_analytic.py'),
            )
        )
        # A fixed nominal 2% threshold is not the same as an OR rule that
        # admits 2% overall. Solve the latter against the reference integral.
        # Validate the scalar quadrature result directly; no synthetic map
        # or unchecked return-type assertion is needed for run_path.
        cutoff = optimize.brentq(
            lambda q: (
                2 * float(stats.norm.sf(q))
                - checked_reference_joint(joint_tail, q, q, 0.7)
                - 0.02
            ),
            1.5, 3.0, xtol=1e-13,
        )
        for index, ((name, p_a, p_b), label) in enumerate(
            zip(checked_cases, ('E2', 'E0.1', 'Rare', 'Mixed'), strict=True),
            1,
        ):
            a, b = float(stats.norm.isf(p_a)), float(stats.norm.isf(p_b))
            cases.append(
                {
                    'case_index': index,
                    'case': name,
                    'label': label,
                    'p_a': p_a,
                    'p_b': p_b,
                    'cutoff_a': a,
                    'cutoff_b': b,
                    'theory_joint': checked_reference_joint(
                        joint_tail, a, b, 0.7,
                    ),
                },
            )
        marginal = float(stats.norm.sf(cutoff))
        cases.append(
            {
                'case_index': 5,
                'case': 'calibrated_or',
                'label': 'Calibrated',
                'p_a': marginal,
                'p_b': marginal,
                'cutoff_a': cutoff,
                'cutoff_b': cutoff,
                'theory_joint': checked_reference_joint(
                    joint_tail, cutoff, cutoff, 0.7,
                ),
            },
        )
    return {'project': project, 'sources': sources, 'cases': cases}

#!/usr/bin/env python3
"""Audit at least fifteen distinct Deal contracts per named function.

Audit a minimum of fifteen distinct Deal contracts per named Python
function.
"""
import argparse
import ast
import json
import sys
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

import deal

# Direct execution begins in verification/; resolve the repository-owned
# shared command adapter before importing it.
if (
    _repository_path := str(Path(__file__).resolve().parents[1])
) not in sys.path:
    sys.path.insert(0, _repository_path)

from library.python.numeric import exact_python_int
from reporting.provenance import (
    CalledProcessError,
    SubprocessError,
    executable_path,
    run_captured_text,
)

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = {
    'pre',
    'post',
    'ensure',
    'raises',
    'reason',
    'has',
    'pure',
    'safe',
    'inv',
    'example',
    'chain',
}
MINIMUM_CONTRACTS = 15
# The independent executable-file floor applies to all tracked Python
# modules containing a named function, including tests and lint fixtures.
# Import-only modules have no callable boundary on which to hang a contract.
MINIMUM_FILE_CONTRACTS = 15
# The reporting target equals the mandatory per-function floor; a greater
# number of meaningful contracts is always allowed, never rejected.
TARGET_CONTRACTS = MINIMUM_CONTRACTS


class AuditArguments(argparse.Namespace):
    """Canonical repository root option shared by both audit CLIs."""

    root: Path


class FunctionAudit(TypedDict):
    """Structural coverage evidence for one named callable in a parsed AST.

    Counts distinguish all recognized decorators from unique identities.
    Line and name identify the callable; documented records the six-word
    minimum description check. This is a schema, not a semantic proof.
    """

    name: str
    line: int
    documented: bool
    contract_count: int
    distinct_contract_count: int
    duplicate_contract_count: int


class CallableLocation(TypedDict):
    """Identify a missing or undocumented callable by name and source line."""

    name: str
    line: int


class FileAudit(TypedDict):
    """Complete structural coverage and documentation evidence for one file.

    The detailed callable records preserve the per-function minimum rule;
    the location-only lists identify missing contracts and documentation.
    All fields match the existing machine-readable JSON report schema.
    """

    path: str
    function_count: int
    missing: list[CallableLocation]
    module_documented: bool
    undocumented: list[CallableLocation]
    imports_deal: bool
    contract_count: int
    file_distinct_contract_count: int
    minimum_contracts: int
    minimum_file_contracts: int
    insufficient_file: bool
    function_contracts: list[FunctionAudit]
    insufficient: list[FunctionAudit]
    duplicated: list[FunctionAudit]


# Typed predicates for is_contract; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
# The runtime class check accepts an arbitrary object before any domain
# check.
# Runtime return-class validation must be able to inspect an arbitrary
# object.
type _IsContractCombinedCheck1 = Callable[
    [ast.expr, set[str], bool], bool | str,
]


class DealPolicyIsContractCombined(NamedTuple):
    """Typed immutable validators for is contract."""

    pre_01: Callable[[object, set[str]], bool | str]
    pre_02: Callable[[ast.expr, object], bool | str]
    post_03: Callable[[object], bool | str]
    ensure_06: _IsContractCombinedCheck1
    ensure_07: _IsContractCombinedCheck1
    ensure_08: _IsContractCombinedCheck1
    ensure_09: _IsContractCombinedCheck1
    ensure_10: _IsContractCombinedCheck1
    ensure_11: _IsContractCombinedCheck1
    ensure_12: _IsContractCombinedCheck1
    ensure_13: _IsContractCombinedCheck1
    ensure_14: _IsContractCombinedCheck1
    ensure_15: _IsContractCombinedCheck1


_DEAL_ARGS_COV_01_COMBINED: Final[
    tuple[
        Callable[[object, set[str]], bool | str],
        Callable[[ast.expr, object], bool | str],
        Callable[[object], bool | str],
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
        _IsContractCombinedCheck1,
    ]
] = (
    # pre_01
    lambda node, aliases: isinstance(node, ast.expr),
    # pre_02
    lambda node, aliases: isinstance(aliases, set),
    # post_03
    lambda result: isinstance(result, bool),
    # ensure_06
    lambda node, aliases, result: (
        not isinstance(node, ast.Name) or result is False
    ),
    # ensure_07
    lambda node, aliases, result: (
        not isinstance(node, ast.Constant) or result is False
    ),
    # ensure_08
    lambda node, aliases, result: (
        not isinstance(node, ast.Call)
        or isinstance(node.func, ast.Attribute)
        or result is False
    ),
    # ensure_09
    lambda node, aliases, result: (
        not isinstance(node, ast.Attribute)
        or isinstance(node.value, ast.Name)
        or result is False
    ),
    # ensure_10
    lambda node, aliases, result: (
        not (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and (node.value.id in aliases)
            and (node.attr in CONTRACTS)
        )
        or result is True
    ),
    # ensure_11
    lambda node, aliases, result: (
        not isinstance(node, ast.Subscript) or not result
    ),
    # ensure_12
    lambda node, aliases, result: (
        not isinstance(node, ast.BinOp) or not result
    ),
    # ensure_13
    lambda node, aliases, result: (
        not isinstance(node, ast.Compare) or not result
    ),
    # ensure_14
    lambda node, aliases, result: (
        not isinstance(node, ast.Lambda) or not result
    ),
    # ensure_15
    lambda node, aliases, result: not isinstance(node, ast.Dict) or not result,
)


_DEAL_POLICY_COV_01: Final[DealPolicyIsContractCombined] = (
    DealPolicyIsContractCombined(*_DEAL_ARGS_COV_01_COMBINED)
)


@deal.pre(_DEAL_POLICY_COV_01.pre_01)
@deal.pre(_DEAL_POLICY_COV_01.pre_02)
@deal.post(_DEAL_POLICY_COV_01.post_03)
@deal.raises()
@deal.has()
# Protect against distinct ways to spoof a Deal decorator in Python AST:
# bare names, constants, non-attribute call targets and nested attributes.
# The positive implication separately protects an explicitly imported
# direct Deal attribute from being overlooked by a later AST refactor.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_06)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_07)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_08)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_09)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_10)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_11)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_12)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_13)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_14)
@deal.ensure(_DEAL_POLICY_COV_01.ensure_15)
def is_contract(node: ast.expr, aliases: set[str]) -> bool:
    """Identify only AST decorators actually imported from the Deal module.

    Normalize valid import aliases while rejecting unrelated names and
    syntax nodes.
    String literals, nested attributes, and comments cannot masquerade
    as contracts.
    """
    expression = node.func if isinstance(node, ast.Call) else node
    return (
        isinstance(expression, ast.Attribute)
        and isinstance(expression.value, ast.Name)
        and expression.value.id in aliases
        and expression.attr in CONTRACTS
    )


# Audit a single parsed callable before aggregating file-level totals.
# Keep the source-only identity algorithm independent of the filesystem.
# Typed predicates for audit_function; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
type _AuditFunctionCombinedCheck1 = Callable[
    [ast.FunctionDef | ast.AsyncFunctionDef, set[str]], bool | str,
]
type _AuditFunctionCombinedCheck2 = Callable[[FunctionAudit], bool | str]
type _AuditFunctionCombinedCheck3 = Callable[
    [ast.FunctionDef | ast.AsyncFunctionDef, set[str], FunctionAudit],
    bool | str,
]


class DealPolicyAuditFunctionCombined(NamedTuple):
    """Typed immutable validators for audit function."""

    pre_01: Callable[[object, set[str]], bool | str]
    pre_02: _AuditFunctionCombinedCheck1
    pre_03: Callable[
        [ast.FunctionDef | ast.AsyncFunctionDef, object], bool | str,
    ]
    pre_04: _AuditFunctionCombinedCheck1
    post_05: _AuditFunctionCombinedCheck2
    ensure_06: _AuditFunctionCombinedCheck3
    ensure_07: _AuditFunctionCombinedCheck3
    ensure_08: _AuditFunctionCombinedCheck3
    ensure_09: _AuditFunctionCombinedCheck3
    post_10: _AuditFunctionCombinedCheck2
    post_11: _AuditFunctionCombinedCheck2
    post_12: _AuditFunctionCombinedCheck2
    post_13: _AuditFunctionCombinedCheck2


_DEAL_ARGS_COV_03_COMBINED: Final[
    tuple[
        Callable[[object, set[str]], bool | str],
        _AuditFunctionCombinedCheck1,
        Callable[[ast.FunctionDef | ast.AsyncFunctionDef, object], bool | str],
        _AuditFunctionCombinedCheck1,
        _AuditFunctionCombinedCheck2,
        _AuditFunctionCombinedCheck3,
        _AuditFunctionCombinedCheck3,
        _AuditFunctionCombinedCheck3,
        _AuditFunctionCombinedCheck3,
        _AuditFunctionCombinedCheck2,
        _AuditFunctionCombinedCheck2,
        _AuditFunctionCombinedCheck2,
        _AuditFunctionCombinedCheck2,
    ]
] = (
    # pre_01
    lambda node, aliases: isinstance(
        node, (ast.FunctionDef, ast.AsyncFunctionDef),
    ),
    # pre_02
    lambda node, aliases: node.lineno > 0,
    # pre_03
    lambda node, aliases: (
        isinstance(aliases, set)
        and all(isinstance(a, str) for a in cast(Collection[object], aliases))
    ),
    # pre_04
    lambda node, aliases: all(
        isinstance(cast(object, d), ast.expr) for d in node.decorator_list
    ),
    # post_05
    lambda result: (
        set(result)
        == {
            'name',
            'line',
            'documented',
            'contract_count',
            'distinct_contract_count',
            'duplicate_contract_count',
        }
    ),
    # ensure_06
    lambda node, aliases, result: result['name'] == node.name,
    # ensure_07
    lambda node, aliases, result: result['line'] == node.lineno,
    # ensure_08
    lambda node, aliases, result: (
        result['documented']
        == (len((ast.get_docstring(node) or '').split()) >= 6)
    ),
    # ensure_09
    lambda node, aliases, result: (
        result['contract_count']
        == sum(is_contract(d, aliases) for d in node.decorator_list)
    ),
    # post_10
    lambda result: (
        0 <= result['distinct_contract_count'] <= result['contract_count']
    ),
    # post_11
    lambda result: (
        result['contract_count'] == 0 or result['distinct_contract_count'] > 0
    ),
    # post_12
    lambda result: (
        result['duplicate_contract_count']
        == result['contract_count'] - result['distinct_contract_count']
    ),
    # post_13
    lambda result: all(
        exact_python_int(result[key])
        for key in (
            'contract_count',
            'distinct_contract_count',
            'duplicate_contract_count',
        )
    ),
)


_DEAL_POLICY_COV_03: Final[DealPolicyAuditFunctionCombined] = (
    DealPolicyAuditFunctionCombined(*_DEAL_ARGS_COV_03_COMBINED)
)


@deal.pre(_DEAL_POLICY_COV_03.pre_01)
@deal.pre(_DEAL_POLICY_COV_03.pre_02)
@deal.pre(_DEAL_POLICY_COV_03.pre_03)
@deal.pre(_DEAL_POLICY_COV_03.pre_04)
@deal.post(_DEAL_POLICY_COV_03.post_05)
@deal.ensure(_DEAL_POLICY_COV_03.ensure_06)
@deal.ensure(_DEAL_POLICY_COV_03.ensure_07)
@deal.ensure(_DEAL_POLICY_COV_03.ensure_08)
@deal.ensure(_DEAL_POLICY_COV_03.ensure_09)
@deal.post(_DEAL_POLICY_COV_03.post_10)
@deal.post(_DEAL_POLICY_COV_03.post_11)
@deal.post(_DEAL_POLICY_COV_03.post_12)
@deal.post(_DEAL_POLICY_COV_03.post_13)
@deal.raises(ValueError, TypeError)
@deal.has('import')
def audit_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef, aliases: set[str],
) -> FunctionAudit:
    """Audit one parsed callable without reading or executing its source.

    Preserve decorator order, normalize imported Deal aliases and whitespace,
    and identify equivalent closed lambdas with unused parameters. Retain
    explicit defaults and behavior-related keyword arguments in the structural
    identity, excluding diagnostic message text.
    Report both total and distinct contracts so repetition cannot inflate
    the minimum-coverage metric. This is not a semantic equivalence proof.
    """
    decorators = [d for d in node.decorator_list if is_contract(d, aliases)]
    identities: list[
        tuple[
            str,
            tuple[tuple[str, str], ...] | None,
            tuple[tuple[str | None, str], ...] | None,
        ]
    ] = []
    for decorator in decorators:
        expression = (
            decorator.func if isinstance(decorator, ast.Call) else decorator
        )
        # The recognizer guarantees a direct Deal attribute. Make this
        # invariant explicit for static typing and fail closed if it changes.
        if not isinstance(expression, ast.Attribute):
            raise ValueError('Recognized contract must be a Deal attribute')
        # Normalize the imported Deal alias while retaining validator,
        # exception, marker and keyword syntax. Locations/whitespace are
        # not part of identity. This is a structural, not semantic, test.
        normalized_arguments: list[tuple[str, str]] = []
        if isinstance(decorator, ast.Call):
            for argument in decorator.args:
                # An unused lambda parameter never affects the checked
                # proposition. Normalize closed predicates even when one
                # validator accepts spare *args/**kwargs.
                # Keep used parameters and defaults unchanged.
                if isinstance(argument, ast.Lambda):
                    formals = {
                        parameter.arg
                        for parameter in (
                            argument.args.posonlyargs
                            + argument.args.args
                            + argument.args.kwonlyargs
                        )
                    }
                    for parameter in (
                        argument.args.vararg,
                        argument.args.kwarg,
                    ):
                        if parameter is not None:
                            formals.add(parameter.arg)
                    referenced = {
                        name.id
                        for name in ast.walk(argument.body)
                        if isinstance(name, ast.Name)
                    }
                    if (
                        not formals.intersection(referenced)
                        and not argument.args.defaults
                        and not any(
                            default is not None
                            for default in argument.args.kw_defaults
                        )
                    ):
                        normalized_arguments.append(
                            (
                                'closed-lambda',
                                ast.dump(
                                    argument.body, include_attributes=False,
                                ),
                            ),
                        )
                    else:
                        normalized_arguments.append(
                            (
                                'lambda',
                                ast.dump(argument, include_attributes=False),
                            ),
                        )
                else:
                    normalized_arguments.append(
                        (
                            'expression',
                            ast.dump(argument, include_attributes=False),
                        ),
                    )
        # A diagnostic message does not create a new checked proposition.
        # Preserve exception behavior and all other keyword arguments, but
        # do not let different message text inflate a predicate's identity.
        identity = (
            expression.attr,
            (
                tuple(normalized_arguments)
                if isinstance(decorator, ast.Call)
                else None
            ),
            (
                tuple(
                    (
                        keyword.arg,
                        ast.dump(keyword.value, include_attributes=False),
                    )
                    for keyword in decorator.keywords
                    if not (
                        expression.attr
                        in {'pre', 'post', 'ensure', 'inv', 'reason'}
                        and keyword.arg == 'message'
                    )
                )
                if isinstance(decorator, ast.Call)
                else None
            ),
        )
        identities.append(identity)
    # Every nested or top-level function needs its own description.
    # The AST excludes decorator-looking text inside strings/comments.
    description = ast.get_docstring(node)
    documented = bool(description and len(description.split()) >= 6)
    distinct = len(set(identities))
    return {
        'name': node.name,
        'line': node.lineno,
        'documented': documented,
        'contract_count': len(decorators),
        'distinct_contract_count': distinct,
        'duplicate_contract_count': len(identities) - distinct,
    }


# A policy is a frozen typed record of individually named validators.
# Recognize only its canonical, source-visible constructor. Each assertion
# below is an independent structural or preservation obligation.
type _PolicyMembersCombinedCheck1 = Callable[[object], bool | str]
type _PolicyMembersCombinedCheck2 = Callable[[ast.AnnAssign], bool | str]
type _PolicyMembersCombinedCheck3 = Callable[
    [ast.AnnAssign, dict[str, ast.Lambda]], bool | str,
]


class DealPolicyPolicyMembersCombined(NamedTuple):
    """Typed immutable validators for policy."""

    pre_node: _PolicyMembersCombinedCheck1
    pre_target: _PolicyMembersCombinedCheck2
    pre_final: _PolicyMembersCombinedCheck2
    pre_type: _PolicyMembersCombinedCheck2
    pre_constructor: _PolicyMembersCombinedCheck2
    pre_keywords_only: _PolicyMembersCombinedCheck2
    pre_nonempty: _PolicyMembersCombinedCheck2
    pre_field_names: _PolicyMembersCombinedCheck2
    pre_distinct_fields: _PolicyMembersCombinedCheck2
    pre_lambdas: _PolicyMembersCombinedCheck2
    post_mapping: _PolicyMembersCombinedCheck1
    post_values: Callable[[dict[str, ast.Lambda]], bool | str]
    ensure_order: _PolicyMembersCombinedCheck3
    ensure_identity: _PolicyMembersCombinedCheck3
    ensure_count: _PolicyMembersCombinedCheck3


_DEAL_ARGS_COV_05_COMBINED: Final[
    tuple[
        _PolicyMembersCombinedCheck1,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck1,
        Callable[[dict[str, ast.Lambda]], bool | str],
        _PolicyMembersCombinedCheck3,
        _PolicyMembersCombinedCheck3,
        _PolicyMembersCombinedCheck3,
    ]
] = (
    # pre_node
    lambda statement: isinstance(statement, ast.AnnAssign),
    # pre_target
    lambda statement: (
        isinstance(statement.target, ast.Name)
        and statement.target.id.startswith('_DEAL_POLICY_')
    ),
    # pre_final
    lambda statement: (
        isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.value, ast.Name)
        and (statement.annotation.value.id == 'Final')
    ),
    # pre_type
    lambda statement: (
        isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.slice, ast.Name)
        and statement.annotation.slice.id.startswith('DealPolicy')
    ),
    # pre_constructor
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Name)
        and isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.slice, ast.Name)
        and (statement.value.func.id == statement.annotation.slice.id)
    ),
    # pre_keywords_only
    lambda statement: (
        isinstance(statement.value, ast.Call) and (not statement.value.args)
    ),
    # pre_nonempty
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and bool(statement.value.keywords)
    ),
    # pre_field_names
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and all(
            kw.arg is not None
            and kw.arg.isidentifier()
            and (not kw.arg.startswith('_'))
            for kw in statement.value.keywords
        )
    ),
    # pre_distinct_fields
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and len({kw.arg for kw in statement.value.keywords})
        == len(statement.value.keywords)
    ),
    # pre_lambdas
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and all(
            isinstance(kw.value, ast.Lambda) for kw in statement.value.keywords
        )
    ),
    # post_mapping
    lambda result: isinstance(result, dict),
    # post_values
    lambda result: all(
        isinstance(cast(object, value), ast.Lambda)
        for value in result.values()
    ),
    # ensure_order
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and tuple(result) == tuple(kw.arg for kw in statement.value.keywords)
    ),
    # ensure_identity
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and all(
            kw.arg is not None and result.get(kw.arg) is kw.value
            for kw in statement.value.keywords
        )
    ),
    # ensure_count
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and len(result) == len(statement.value.keywords)
    ),
)


_DEAL_POLICY_COV_05: Final[DealPolicyPolicyMembersCombined] = (
    DealPolicyPolicyMembersCombined(*_DEAL_ARGS_COV_05_COMBINED)
)


@deal.pre(_DEAL_POLICY_COV_05.pre_node)
@deal.pre(_DEAL_POLICY_COV_05.pre_target)
@deal.pre(_DEAL_POLICY_COV_05.pre_final)
@deal.pre(_DEAL_POLICY_COV_05.pre_type)
@deal.pre(_DEAL_POLICY_COV_05.pre_constructor)
@deal.pre(_DEAL_POLICY_COV_05.pre_keywords_only)
@deal.pre(_DEAL_POLICY_COV_05.pre_nonempty)
@deal.pre(_DEAL_POLICY_COV_05.pre_field_names)
@deal.pre(_DEAL_POLICY_COV_05.pre_distinct_fields)
@deal.pre(_DEAL_POLICY_COV_05.pre_lambdas)
@deal.post(_DEAL_POLICY_COV_05.post_mapping)
@deal.post(_DEAL_POLICY_COV_05.post_values)
@deal.ensure(_DEAL_POLICY_COV_05.ensure_order)
@deal.ensure(_DEAL_POLICY_COV_05.ensure_identity)
@deal.ensure(_DEAL_POLICY_COV_05.ensure_count)
@deal.raises(ValueError, TypeError)
@deal.has()
def policy_members(statement: ast.AnnAssign) -> dict[str, ast.Lambda]:
    """Extract the exact lambdas from a canonical immutable policy binding.

    Validate the full constructor shape even with runtime contracts disabled.
    Keep the original nodes and insertion order, never execute the policy
    constructor or evaluate its predicates during structural inspection.
    Malformed or ambiguous policy declarations cannot count as coverage.
    """
    target, annotation, call = (
        statement.target, statement.annotation, statement.value,
    )
    if (
        not isinstance(target, ast.Name)
        or not target.id.startswith('_DEAL_POLICY_')
        or not isinstance(annotation, ast.Subscript)
        or not isinstance(annotation.value, ast.Name)
        or annotation.value.id != 'Final'
    ):
        raise ValueError('Expected a canonical immutable Deal policy')
    if (
        not isinstance(annotation.slice, ast.Name)
        or not annotation.slice.id.startswith('DealPolicy')
        or not isinstance(call, ast.Call)
        or not isinstance(call.func, ast.Name)
        or call.func.id != annotation.slice.id
    ):
        raise ValueError('Expected a canonical immutable Deal policy')
    if call.args or not call.keywords:
        raise ValueError('Expected a canonical immutable Deal policy')
    if (
        len({kw.arg for kw in call.keywords}) != len(call.keywords)
        or any(
            kw.arg is None or not kw.arg.isidentifier()
            or kw.arg.startswith('_') or not isinstance(kw.value, ast.Lambda)
            for kw in call.keywords
        )
    ):
        raise ValueError('Expected unique named lambda policy fields')
    # The preceding validation guarantees that the filters select every
    # keyword; the explicit narrowing also protects the typed boundary.
    return {
        kw.arg: kw.value for kw in call.keywords
        if kw.arg is not None and isinstance(kw.value, ast.Lambda)
    }


# The tuple boundary deliberately limits its input to three source statements:
# the typed record, its contextual tuple, and the immutable policy binding.
type _TuplePolicyMembersCombinedCheck1 = Callable[
    [ast.stmt, ast.stmt, ast.stmt], bool | str,
]
type _TuplePolicyMembersCombinedCheck2 = Callable[
    [dict[str, ast.Lambda]], bool | str,
]
type _TuplePolicyMembersCombinedCheck3 = Callable[
    [ast.stmt, ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
]


class DealPolicyTuplePolicyMembersCombined(NamedTuple):
    """Validate the syntax and original-node identity of tuple policies.

    Relate validated field order and lambdas to their defining tuple.
    """

    pre_nodes: Callable[[object, object, object], bool | str]
    pre_record: _TuplePolicyMembersCombinedCheck1
    pre_arguments: _TuplePolicyMembersCombinedCheck1
    pre_binding: _TuplePolicyMembersCombinedCheck1
    post_mapping: Callable[[object], bool | str]
    post_names: _TuplePolicyMembersCombinedCheck2
    post_unique: _TuplePolicyMembersCombinedCheck2
    post_nonempty: _TuplePolicyMembersCombinedCheck2
    post_values: _TuplePolicyMembersCombinedCheck2
    ensure_fields: _TuplePolicyMembersCombinedCheck3
    ensure_length: _TuplePolicyMembersCombinedCheck3
    ensure_identity: _TuplePolicyMembersCombinedCheck3
    ensure_annotations: _TuplePolicyMembersCombinedCheck3


_DEAL_ARGS_TUPLE_AUDIT_COMBINED: Final[
    tuple[
        Callable[[object, object, object], bool | str],
        _TuplePolicyMembersCombinedCheck1,
        _TuplePolicyMembersCombinedCheck1,
        _TuplePolicyMembersCombinedCheck1,
        Callable[[object], bool | str],
        _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3,
    ]
] = (
    # pre_nodes
    lambda record, arguments, binding: all(
        isinstance(node, ast.stmt) for node in (record, arguments, binding)
    ),
    # pre_record
    lambda record, arguments, binding: isinstance(record, ast.ClassDef),
    # pre_arguments
    lambda record, arguments, binding: isinstance(arguments, ast.AnnAssign),
    # pre_binding
    lambda record, arguments, binding: isinstance(binding, ast.AnnAssign),
    # post_mapping
    lambda result: isinstance(result, dict),
    # post_names
    lambda result: all(
        name.isidentifier() and (not name.startswith('_')) for name in result
    ),
    # post_unique
    lambda result: len({id(node) for node in result.values()}) == len(result),
    # post_nonempty
    lambda result: bool(result),
    # post_values
    lambda result: all(
        isinstance(cast(object, node), ast.Lambda) for node in result.values()
    ),
    # ensure_fields
    lambda record, arguments, binding, result: (
        isinstance(record, ast.ClassDef)
        and tuple(result)
        == tuple(
            field.target.id
            for field in record.body
            if isinstance(field, ast.AnnAssign)
            and isinstance(field.target, ast.Name)
        )
    ),
    # ensure_length
    lambda record, arguments, binding, result: (
        isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.value, ast.Tuple)
        and (len(arguments.value.elts) == len(result))
    ),
    # ensure_identity
    lambda record, arguments, binding, result: (
        isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.value, ast.Tuple)
        and all(
            (
                left is right
                for left, right in zip(
                    result.values(), arguments.value.elts, strict=True,
                )
            ),
        )
    ),
    # ensure_annotations
    lambda record, arguments, binding, result: (
        isinstance(record, ast.ClassDef)
        and isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.annotation, ast.Subscript)
        and isinstance(arguments.annotation.slice, ast.Subscript)
        and isinstance(arguments.annotation.slice.slice, ast.Tuple)
        and (
            tuple(
                ast.dump(field.annotation)
                for field in record.body
                if isinstance(field, ast.AnnAssign)
            )
            == tuple(
                ast.dump(item)
                for item in arguments.annotation.slice.slice.elts
            )
        )
    ),
)


_DEAL_POLICY_TUPLE_AUDIT: Final[DealPolicyTuplePolicyMembersCombined] = (
    DealPolicyTuplePolicyMembersCombined(*_DEAL_ARGS_TUPLE_AUDIT_COMBINED)
)


@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_nodes)
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_record)
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_arguments)
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_binding)
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_mapping)
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_names)
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_unique)
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_nonempty)
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_values)
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_fields)
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_length)
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_identity)
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_annotations)
@deal.raises(ValueError, TypeError)
@deal.has('import')
def tuple_policy_members(
    record: ast.stmt, arguments: ast.stmt, binding: ast.stmt,
) -> dict[str, ast.Lambda]:
    """Inspect an immutable named tuple with an explicitly typed input tuple.

    Require the field schema, callable tuple annotations, argument order and
    constructor to correspond exactly. Never execute a constructor or infer
    a lambda's identity from its name. Unsupported syntax is rejected.
    """
    if not (
        isinstance(record, ast.ClassDef)
        and not record.decorator_list and not record.keywords
        and len(record.bases) == 1
        and isinstance(record.bases[0], ast.Name)
        and record.bases[0].id == 'NamedTuple'
        and isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.target, ast.Name)
        and arguments.target.id.startswith('_DEAL_ARGS_')
        and isinstance(arguments.value, ast.Tuple)
        and isinstance(binding, ast.AnnAssign)
        and isinstance(binding.value, ast.Call)
        and isinstance(binding.value.func, ast.Name)
        and binding.value.func.id == record.name
    ):
        raise ValueError('Expected a typed tuple Deal policy')
    # The annotation is checked structurally; no callable type is evaluated.
    annotation = arguments.annotation
    if not (
        isinstance(annotation, ast.Subscript)
        and isinstance(annotation.value, ast.Name)
        and annotation.value.id == 'Final'
        and isinstance(annotation.slice, ast.Subscript)
        and isinstance(annotation.slice.value, ast.Name)
        and annotation.slice.value.id == 'tuple'
        and isinstance(annotation.slice.slice, ast.Tuple)
    ):
        raise ValueError('Expected a Final fixed tuple annotation')
    fields = [
        field for field in record.body if isinstance(field, ast.AnnAssign)
    ]
    if not (
        len(fields) == len(record.body) - 1
        and ast.get_docstring(record)
        and all(
            isinstance(field.target, ast.Name)
            and field.value is None for field in fields
        )
        and len(fields) == len(arguments.value.elts)
        and len(fields) == len(annotation.slice.slice.elts)
    ):
        raise ValueError('Expected one lambda per declared record field')
    call = binding.value
    if not (
        len(call.args) == 1
        and isinstance(call.args[0], ast.Starred)
        and isinstance(call.args[0].value, ast.Name)
        and call.args[0].value.id == arguments.target.id
        and not call.keywords
        and all(
            ast.dump(field.annotation) == ast.dump(item)
            for field, item in zip(
                fields, annotation.slice.slice.elts, strict=True,
            )
        )
    ):
        raise ValueError('Tuple policy binding or annotation mismatch')
    # Reuse the rigorously checked keyword policy syntax without cloning or
    # evaluating any lambda. The synthetic call preserves original identities.
    normalized = ast.AnnAssign(
        target=binding.target, annotation=binding.annotation, simple=1,
        value=ast.Call(
            func=call.func, args=[],
            keywords=[
                ast.keyword(arg=field.target.id, value=validator)
                for field, validator in zip(
                    fields, arguments.value.elts, strict=True,
                )
                if isinstance(field.target, ast.Name)
            ],
        ),
    )
    return policy_members(normalized)


# Typed predicates for audit_file; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
type _AuditFileCombinedCheck1 = Callable[[FileAudit], bool | str]


class DealPolicyAuditFileCombined(NamedTuple):
    """Typed immutable validators for audit file."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[Path], bool | str]
    post_03: _AuditFileCombinedCheck1
    post_06: _AuditFileCombinedCheck1
    post_07: _AuditFileCombinedCheck1
    post_08: _AuditFileCombinedCheck1
    post_09: _AuditFileCombinedCheck1
    post_10: _AuditFileCombinedCheck1
    post_11: _AuditFileCombinedCheck1
    post_12: _AuditFileCombinedCheck1
    post_13: _AuditFileCombinedCheck1
    post_14: _AuditFileCombinedCheck1
    post_15: _AuditFileCombinedCheck1


_DEAL_ARGS_COV_08_COMBINED: Final[
    tuple[
        Callable[[object], bool | str],
        Callable[[Path], bool | str],
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
    ]
] = (
    # pre_01
    lambda path: isinstance(path, Path),
    # pre_02
    lambda path: path.suffix == '.py',
    # post_03
    lambda result: (
        result['function_count'] >= 0
        and isinstance(cast(object, result['missing']), list)
        and isinstance(cast(object, result['imports_deal']), bool)
        and (result['contract_count'] >= 0)
    ),
    # post_06
    lambda result: (
        result['function_count'] == len(result['function_contracts'])
    ),
    # post_07
    lambda result: (
        result['contract_count']
        == sum(row['contract_count'] for row in result['function_contracts'])
    ),
    # post_08
    lambda result: result['minimum_contracts'] == MINIMUM_CONTRACTS,
    # post_09
    lambda result: len(result['missing']) <= len(result['insufficient']),
    # post_10
    lambda result: len(result['duplicated']) <= result['function_count'],
    # post_11
    lambda result: (
        result['file_distinct_contract_count']
        == sum(
            row['distinct_contract_count']
            for row in result['function_contracts']
        )
    ),
    # post_12
    lambda result: (
        result['insufficient_file']
        == (
            result['function_count'] > 0
            and result['file_distinct_contract_count'] < MINIMUM_FILE_CONTRACTS
        )
    ),
    # post_13
    lambda result: all(
        row['line'] > 0 for row in result['function_contracts']
    ),
    # post_14
    lambda result: all(
        row['contract_count'] >= row['distinct_contract_count'] >= 0
        for row in result['function_contracts']
    ),
    # post_15
    lambda result: (
        len(result['insufficient'])
        == sum(
            row['distinct_contract_count'] < MINIMUM_CONTRACTS
            for row in result['function_contracts']
        )
    ),
)


_DEAL_POLICY_COV_08: Final[DealPolicyAuditFileCombined] = (
    DealPolicyAuditFileCombined(*_DEAL_ARGS_COV_08_COMBINED)
)


@deal.pre(_DEAL_POLICY_COV_08.pre_01)
@deal.pre(_DEAL_POLICY_COV_08.pre_02)
@deal.post(_DEAL_POLICY_COV_08.post_03)
@deal.raises(OSError, ValueError, SyntaxError, TypeError)
@deal.has('read', 'import')
# These invariants protect the audit's quantitative claims rather than merely
# checking that its dictionary happens to have the expected field types.
@deal.post(_DEAL_POLICY_COV_08.post_06)
@deal.post(_DEAL_POLICY_COV_08.post_07)
@deal.post(_DEAL_POLICY_COV_08.post_08)
@deal.post(_DEAL_POLICY_COV_08.post_09)
@deal.post(_DEAL_POLICY_COV_08.post_10)
@deal.post(_DEAL_POLICY_COV_08.post_11)
@deal.post(_DEAL_POLICY_COV_08.post_12)
@deal.post(_DEAL_POLICY_COV_08.post_13)
@deal.post(_DEAL_POLICY_COV_08.post_14)
@deal.post(_DEAL_POLICY_COV_08.post_15)
def audit_file(path: Path) -> FileAudit:
    """Audit every named function in a Python module using its parsed AST.

    Count distinct Deal preconditions, postconditions, effects, and
    other validators.
    Expose missing, duplicated, and below-floor contracts without
    executing source code.
    Also audit module and function descriptions without loading the module.
    """
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    # The first AST statement must be an explanatory module docstring.
    # This includes package facades and test files with no named functions.
    purpose = ast.get_docstring(tree)
    module_documented = bool(purpose and len(purpose.split()) >= 6)
    aliases = {
        alias.asname or 'deal'
        for node in tree.body
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == 'deal'
    }
    # Resolve the maintained module-level Final lambda predicates into
    # their original expressions before computing structural identity.
    # Only preceding, explicitly immutable bindings and direct top-level
    # decorators are in scope. Do not execute imports or guess nested
    # bindings; arbitrary Python semantic equivalence is not decidable here.
    named_predicates: dict[str, ast.Lambda] = {}
    policies: dict[str, dict[str, ast.Lambda]] = {}
    for index, statement in enumerate(tree.body):
        if (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and isinstance(statement.annotation, ast.Subscript)
            and isinstance(statement.annotation.value, ast.Name)
            and statement.annotation.value.id == 'Final'
            and isinstance(statement.value, ast.Lambda)
        ):
            named_predicates[statement.target.id] = statement.value
        elif (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.target.id.startswith('_DEAL_POLICY_')
        ):
            policies[statement.target.id] = (
                tuple_policy_members(
                    tree.body[index - 2] if index >= 2 else statement,
                    tree.body[index - 1] if index >= 2 else statement,
                    statement,
                )
                if isinstance(statement.value, ast.Call)
                and statement.value.args else policy_members(statement)
            )
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in statement.decorator_list:
                if not (
                    isinstance(decorator, ast.Call)
                    and is_contract(decorator, aliases)
                    and decorator.args
                ):
                    continue
                predicate = decorator.args[0]
                if (
                    isinstance(predicate, ast.Name)
                    and predicate.id in named_predicates
                ):
                    decorator.args[0] = named_predicates[predicate.id]
                elif (
                    isinstance(predicate, ast.Attribute)
                    and isinstance(predicate.value, ast.Name)
                    and predicate.value.id.startswith('_DEAL_POLICY_')
                ):
                    # A missing binding or member is a hard audit failure.
                    members = policies.get(predicate.value.id, {})
                    if predicate.attr not in members:
                        raise ValueError('Unresolved Deal policy member')
                    decorator.args[0] = members[predicate.attr]
    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    function_contracts = [audit_function(node, aliases) for node in functions]
    missing: list[CallableLocation] = [
        {'name': row['name'], 'line': row['line']}
        for row in function_contracts
        if row['contract_count'] == 0
    ]
    insufficient = [
        row
        for row in function_contracts
        if row['distinct_contract_count'] < MINIMUM_CONTRACTS
    ]
    duplicated = [
        row for row in function_contracts if row['duplicate_contract_count']
    ]
    undocumented: list[CallableLocation] = [
        {'name': row['name'], 'line': row['line']}
        for row in function_contracts
        if not row['documented']
    ]
    count = sum(row['contract_count'] for row in function_contracts)
    distinct = sum(
        row['distinct_contract_count'] for row in function_contracts
    )
    # Count only distinct AST contract expressions *within each function*.
    # Identical-looking contracts on different callable boundaries are
    # different checks, whereas repeating one decorator is not progress.
    file_below_floor = bool(functions) and distinct < MINIMUM_FILE_CONTRACTS
    return {
        'path': str(path),
        'function_count': len(functions),
        'missing': missing,
        'module_documented': module_documented,
        'undocumented': undocumented,
        'imports_deal': bool(aliases),
        'contract_count': count,
        'file_distinct_contract_count': distinct,
        'minimum_contracts': MINIMUM_CONTRACTS,
        'minimum_file_contracts': MINIMUM_FILE_CONTRACTS,
        'insufficient_file': file_below_floor,
        'function_contracts': function_contracts,
        'insufficient': insufficient,
        'duplicated': duplicated,
    }


# Typed predicates for python_files; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
type _PythonFilesCombinedCheck1 = Callable[[Path], bool | str]
type _PythonFilesCombinedCheck2 = Callable[[list[Path]], bool | str]
type _PythonFilesCombinedCheck3 = Callable[[Path, list[Path]], bool | str]


class DealPolicyPythonFilesCombined(NamedTuple):
    """Typed immutable validators for python files."""

    pre_01: Callable[[object], bool | str]
    pre_02: _PythonFilesCombinedCheck1
    post_03: _PythonFilesCombinedCheck2
    post_06: _PythonFilesCombinedCheck2
    ensure_07: _PythonFilesCombinedCheck3
    post_08: _PythonFilesCombinedCheck2
    post_09: _PythonFilesCombinedCheck2
    ensure_10: _PythonFilesCombinedCheck3
    pre_11: _PythonFilesCombinedCheck1
    post_12: _PythonFilesCombinedCheck2
    ensure_13: _PythonFilesCombinedCheck3
    post_14: _PythonFilesCombinedCheck2
    post_15: _PythonFilesCombinedCheck2


_DEAL_ARGS_COV_10_COMBINED: Final[
    tuple[
        Callable[[object], bool | str],
        _PythonFilesCombinedCheck1,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck1,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
    ]
] = (
    # pre_01
    lambda root: isinstance(root, Path),
    # pre_02
    lambda root: root.is_dir(),
    # post_03
    lambda result: (
        isinstance(cast(object, result), list)
        and len(result) > 0
        and (len(result) == len(set(result)))
        and all(p.suffix == '.py' for p in result)
    ),
    # post_06
    lambda result: result == sorted(result),
    # ensure_07
    lambda root, result: all(path.is_relative_to(root) for path in result),
    # post_08
    lambda result: all(path.is_file() for path in result),
    # post_09
    lambda result: all(not path.is_symlink() for path in result),
    # ensure_10
    lambda root, result: all(
        '..' not in path.relative_to(root).parts for path in result
    ),
    # pre_11
    lambda root: root.is_absolute(),
    # post_12
    lambda result: all(path.is_absolute() for path in result),
    # ensure_13
    lambda root, result: all(
        path.resolve().is_relative_to(root.resolve()) for path in result
    ),
    # post_14
    lambda result: all(path.parent.is_dir() for path in result),
    # post_15
    lambda result: all(path.resolve().is_file() for path in result),
)


_DEAL_POLICY_COV_10: Final[DealPolicyPythonFilesCombined] = (
    DealPolicyPythonFilesCombined(*_DEAL_ARGS_COV_10_COMBINED)
)


@deal.pre(_DEAL_POLICY_COV_10.pre_01)
@deal.pre(_DEAL_POLICY_COV_10.pre_02)
@deal.post(_DEAL_POLICY_COV_10.post_03)
@deal.raises(
    OSError, FileNotFoundError, TypeError, ValueError,
    SubprocessError,
)
@deal.has('read', 'syscall')
# Enumerated code must be repository-relative, regular, non-symlink
# Python source and deterministic. A malicious or stale Git index must
# not silently introduce outside paths or missing files into the audit.
@deal.post(_DEAL_POLICY_COV_10.post_06)
@deal.ensure(_DEAL_POLICY_COV_10.ensure_07)
@deal.post(_DEAL_POLICY_COV_10.post_08)
@deal.post(_DEAL_POLICY_COV_10.post_09)
@deal.ensure(_DEAL_POLICY_COV_10.ensure_10)
@deal.pre(_DEAL_POLICY_COV_10.pre_11)
@deal.post(_DEAL_POLICY_COV_10.post_12)
@deal.ensure(_DEAL_POLICY_COV_10.ensure_13)
@deal.post(_DEAL_POLICY_COV_10.post_14)
@deal.post(_DEAL_POLICY_COV_10.post_15)
def python_files(root: Path) -> list[Path]:
    """Enumerate every relevant tracked Python file within the repository root.

    Use the Git index when present and a constrained local fallback otherwise.
    Reject empty inventories, path escapes, symlinks, and duplicate entries.
    """
    git = executable_path('git')
    try:
        output = run_captured_text(
            [
                str(git),
                '-C',
                str(root),
                'ls-files',
                '--cached',
                '--others',
                '--exclude-standard',
                '--',
                '*.py',
            ],
            cwd=None,
            timeout=15,
        ).stdout
    except CalledProcessError:
        # Support this computer10 workspace, which was authored through the
        # GitHub connector rather than a local checkout. CI uses Git's
        # inventory.
        ignored = {
            '.git',
            '.venv',
            '.venv-deal',
            'venv',
            '__pycache__',
            'obj',
            'obj-proof',
            'proof_obj',
            'bin',
        }
        paths = [
            p
            for p in root.rglob('*.py')
            if not ignored.intersection(p.relative_to(root).parts)
        ]
    else:
        paths = [root.joinpath(relative) for relative in output.splitlines()]
    paths = sorted(set(paths))
    if not paths:
        raise ValueError('Empty Python inventory cannot establish coverage')
    return paths


@deal.raises(
    SystemExit,
    OSError,
    FileNotFoundError,
    ValueError,
    SyntaxError,
    TypeError,
    SubprocessError,
)
@deal.has('read', 'stdout', 'stderr', 'syscall', 'import')
@deal.pre(lambda: isinstance(cast(object, sys.argv), list))
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) for argument in sys.argv
    ),
)
@deal.pre(lambda: ROOT.is_dir())
@deal.pre(
    lambda: isinstance(cast(object, MINIMUM_CONTRACTS), int)
    and MINIMUM_CONTRACTS >= 15,
)
@deal.pre(
    lambda: isinstance(cast(object, MINIMUM_FILE_CONTRACTS), int)
    and MINIMUM_FILE_CONTRACTS >= MINIMUM_CONTRACTS,
)
@deal.pre(
    lambda: isinstance(cast(object, TARGET_CONTRACTS), int)
    and TARGET_CONTRACTS >= MINIMUM_CONTRACTS,
)
@deal.pre(lambda: {'pre', 'post', 'ensure', 'raises', 'has'} <= CONTRACTS)
@deal.pre(lambda: ROOT.is_absolute())
@deal.pre(
    lambda: ROOT.joinpath(
        'verification', 'check_contract_coverage.py',
    ).is_file(),
)
@deal.pre(lambda: ROOT.joinpath('tests').is_dir())
@deal.pre(lambda: ROOT.joinpath('AGENTS.md').is_file())
@deal.pre(
    lambda: bool(sys.argv) and isinstance(cast(object, sys.argv[0]), str),
)
@deal.pre(
    lambda: {
        'pre',
        'post',
        'ensure',
        'raises',
        'reason',
        'has',
        'pure',
        'safe',
        'inv',
        'example',
        'chain',
    }
    >= CONTRACTS,
)
def main() -> None:
    """Run the fail-closed repository-wide Deal contract compliance audit.

    Report per-file and per-function coverage alongside the minimum
    distinct floor.
    Return nonzero on missing imports, duplicate contracts, or any
    below-floor function.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = AuditArguments()
    parser.parse_args(namespace=args)
    rows = [audit_file(path) for path in python_files(args.root)]
    # Import-only package entry points and compatibility facades contain
    # no subprograms and therefore have no Deal obligations to decorate.
    # A file with even one named function must still import Deal and
    # meet the full >=15 per-function contract floor; the negative fixture
    # tests this non-vacuous requirement.
    problems = [
        r
        for r in rows
        if r['insufficient']
        or r['insufficient_file']
        or r['duplicated']
        or r['undocumented']
        or not r['module_documented']
        or (
            r['function_count'] > 0
            and (not r['imports_deal'] or r['contract_count'] == 0)
        )
    ]
    report = {
        'python_files': len(rows),
        'named_functions': sum(r['function_count'] for r in rows),
        'deal_contracts': sum(r['contract_count'] for r in rows),
        'problems': problems,
        'minimum_contracts': MINIMUM_CONTRACTS,
        'minimum_file_contracts': MINIMUM_FILE_CONTRACTS,
        'files_below_minimum': sum(r['insufficient_file'] for r in rows),
        'files_without_purpose': sum(not r['module_documented'] for r in rows),
        'undocumented_functions': sum(len(r['undocumented']) for r in rows),
        'minimum_observed': min(
            row['distinct_contract_count']
            for r in rows
            for row in r['function_contracts']
        ),
        'complete': not problems,
    }
    contract_counts = [
        function['distinct_contract_count']
        for row in rows
        for function in row['function_contracts']
    ]
    report['target_contracts'] = TARGET_CONTRACTS
    report['functions_at_target'] = sum(
        count >= TARGET_CONTRACTS for count in contract_counts
    )
    report['functions_below_target'] = sum(
        count < TARGET_CONTRACTS for count in contract_counts
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

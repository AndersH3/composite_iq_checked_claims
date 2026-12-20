#!/usr/bin/env python3
"""Audit a minimum of fifteen distinct Deal contracts per named Python
function.
"""
from collections.abc import Callable, Collection
from typing import Final, cast
import argparse
import ast
import json
from pathlib import Path
from typing import TypedDict
import subprocess
from subprocess import CalledProcessError

import sys

import deal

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
_CHECK_IS_CONTRACT_PRE_01: Final[Callable[[object, set[str]], bool | str]] = (
    lambda node, aliases: isinstance(node, ast.expr)
)

# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_IS_CONTRACT_PRE_02: Final[Callable[[ast.expr, object], bool | str]] = (
    lambda node, aliases: isinstance(aliases, set)
)

# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_IS_CONTRACT_POST_03: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, bool)
)

_CHECK_IS_CONTRACT_ENSURE_06: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Name)
    or result is False
)

_CHECK_IS_CONTRACT_ENSURE_07: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Constant)
    or result is False
)

_CHECK_IS_CONTRACT_ENSURE_08: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Call)
    or isinstance(node.func, ast.Attribute)
    or result is False
)

_CHECK_IS_CONTRACT_ENSURE_09: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Attribute)
    or isinstance(node.value, ast.Name)
    or result is False
)

_CHECK_IS_CONTRACT_ENSURE_10: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id in aliases
        and node.attr in CONTRACTS
    )
    or result is True
)

_CHECK_IS_CONTRACT_ENSURE_11: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Subscript)
    or not result
)

_CHECK_IS_CONTRACT_ENSURE_12: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.BinOp) or not result
)

_CHECK_IS_CONTRACT_ENSURE_13: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Compare)
    or not result
)

_CHECK_IS_CONTRACT_ENSURE_14: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Lambda)
    or not result
)

_CHECK_IS_CONTRACT_ENSURE_15: Final[
    Callable[[ast.expr, set[str], bool], bool | str]
] = (
    lambda node, aliases, result: not isinstance(node, ast.Dict) or not result
)


@deal.pre(_CHECK_IS_CONTRACT_PRE_01)
@deal.pre(_CHECK_IS_CONTRACT_PRE_02)
@deal.post(_CHECK_IS_CONTRACT_POST_03)
@deal.raises()
@deal.has()
# Protect against distinct ways to spoof a Deal decorator in Python AST:
# bare names, constants, non-attribute call targets and nested attributes.
# The positive implication separately protects an explicitly imported
# direct Deal attribute from being overlooked by a later AST refactor.
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_06)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_07)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_08)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_09)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_10)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_11)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_12)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_13)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_14)
@deal.ensure(_CHECK_IS_CONTRACT_ENSURE_15)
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
_CHECK_AUDIT_FUNCTION_PRE_01: Final[
    Callable[[object, set[str]], bool | str]
] = lambda node, aliases: isinstance(
    node, (ast.FunctionDef, ast.AsyncFunctionDef),
)

_CHECK_AUDIT_FUNCTION_PRE_02: Final[
    Callable[[ast.FunctionDef | ast.AsyncFunctionDef, set[str]], bool | str]
] = (lambda node, aliases: node.lineno > 0)

_CHECK_AUDIT_FUNCTION_PRE_03: Final[
    Callable[[ast.FunctionDef | ast.AsyncFunctionDef, object], bool | str]
] = lambda node, aliases: isinstance(aliases, set) and all(
    isinstance(a, str) for a in cast(Collection[object], aliases)
)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_CHECK_AUDIT_FUNCTION_PRE_04: Final[
    Callable[[ast.FunctionDef | ast.AsyncFunctionDef, set[str]], bool | str]
] = lambda node, aliases: all(
    isinstance(cast(object, d), ast.expr) for d in node.decorator_list
)

_CHECK_AUDIT_FUNCTION_POST_05: Final[
    Callable[[FunctionAudit], bool | str]
] = lambda result: set(result) == {
    'name',
    'line',
    'documented',
    'contract_count',
    'distinct_contract_count',
    'duplicate_contract_count',
}

_CHECK_AUDIT_FUNCTION_ENSURE_06: Final[
    Callable[
        [ast.FunctionDef | ast.AsyncFunctionDef, set[str], FunctionAudit],
        bool | str,
    ]
] = (
    lambda node, aliases, result: result['name'] == node.name
)

_CHECK_AUDIT_FUNCTION_ENSURE_07: Final[
    Callable[
        [ast.FunctionDef | ast.AsyncFunctionDef, set[str], FunctionAudit],
        bool | str,
    ]
] = (
    lambda node, aliases, result: result['line'] == node.lineno
)

_CHECK_AUDIT_FUNCTION_ENSURE_08: Final[
    Callable[
        [ast.FunctionDef | ast.AsyncFunctionDef, set[str], FunctionAudit],
        bool | str,
    ]
] = lambda node, aliases, result: result['documented'] == (
    len((ast.get_docstring(node) or '').split()) >= 6
)

_CHECK_AUDIT_FUNCTION_ENSURE_09: Final[
    Callable[
        [ast.FunctionDef | ast.AsyncFunctionDef, set[str], FunctionAudit],
        bool | str,
    ]
] = lambda node, aliases, result: result['contract_count'] == sum(
    is_contract(d, aliases) for d in node.decorator_list
)

_CHECK_AUDIT_FUNCTION_POST_10: Final[Callable[[FunctionAudit], bool | str]] = (
    lambda result: 0
    <= result['distinct_contract_count']
    <= result['contract_count']
)

_CHECK_AUDIT_FUNCTION_POST_11: Final[Callable[[FunctionAudit], bool | str]] = (
    lambda result: result['contract_count'] == 0
    or result['distinct_contract_count'] > 0
)

_CHECK_AUDIT_FUNCTION_POST_12: Final[Callable[[FunctionAudit], bool | str]] = (
    lambda result: result['duplicate_contract_count']
    == result['contract_count'] - result['distinct_contract_count']
)

_CHECK_AUDIT_FUNCTION_POST_13: Final[Callable[[FunctionAudit], bool | str]] = (
    lambda result: all(
        type(result[key]) is int
        for key in (
            'contract_count',
            'distinct_contract_count',
            'duplicate_contract_count',
        )
    )
)


@deal.pre(_CHECK_AUDIT_FUNCTION_PRE_01)
@deal.pre(_CHECK_AUDIT_FUNCTION_PRE_02)
@deal.pre(_CHECK_AUDIT_FUNCTION_PRE_03)
@deal.pre(_CHECK_AUDIT_FUNCTION_PRE_04)
@deal.post(_CHECK_AUDIT_FUNCTION_POST_05)
@deal.ensure(_CHECK_AUDIT_FUNCTION_ENSURE_06)
@deal.ensure(_CHECK_AUDIT_FUNCTION_ENSURE_07)
@deal.ensure(_CHECK_AUDIT_FUNCTION_ENSURE_08)
@deal.ensure(_CHECK_AUDIT_FUNCTION_ENSURE_09)
@deal.post(_CHECK_AUDIT_FUNCTION_POST_10)
@deal.post(_CHECK_AUDIT_FUNCTION_POST_11)
@deal.post(_CHECK_AUDIT_FUNCTION_POST_12)
@deal.post(_CHECK_AUDIT_FUNCTION_POST_13)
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
_POLICY_PRE_NODE: Final[Callable[[object], bool | str]] = (
    lambda statement: isinstance(statement, ast.AnnAssign)
)
_POLICY_PRE_TARGET: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.target, ast.Name)
    and statement.target.id.startswith('_DEAL_POLICY_')
)
_POLICY_PRE_FINAL: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.annotation, ast.Subscript)
    and isinstance(statement.annotation.value, ast.Name)
    and statement.annotation.value.id == 'Final'
)
_POLICY_PRE_TYPE: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.annotation, ast.Subscript)
    and isinstance(statement.annotation.slice, ast.Name)
    and statement.annotation.slice.id.startswith('DealPolicy')
)
_POLICY_PRE_CONSTRUCTOR: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and isinstance(statement.value.func, ast.Name)
    and isinstance(statement.annotation, ast.Subscript)
    and isinstance(statement.annotation.slice, ast.Name)
    and statement.value.func.id == statement.annotation.slice.id
)
_POLICY_PRE_KEYWORDS_ONLY: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and not statement.value.args
)
_POLICY_PRE_NONEMPTY: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and bool(statement.value.keywords)
)
_POLICY_PRE_FIELD_NAMES: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and all(
        kw.arg is not None and kw.arg.isidentifier()
        and not kw.arg.startswith('_')
        for kw in statement.value.keywords
    )
)
_POLICY_PRE_DISTINCT_FIELDS: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and len({kw.arg for kw in statement.value.keywords})
    == len(statement.value.keywords)
)
_POLICY_PRE_LAMBDAS: Final[Callable[[ast.AnnAssign], bool | str]] = (
    lambda statement: isinstance(statement.value, ast.Call)
    and all(
        isinstance(kw.value, ast.Lambda) for kw in statement.value.keywords
    )
)
_POLICY_POST_MAPPING: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, dict)
)
_POLICY_POST_VALUES: Final[Callable[[dict[str, ast.Lambda]], bool | str]] = (
    lambda result: all(
        isinstance(cast(object, value), ast.Lambda)
        for value in result.values()
    )
)
_POLICY_ENSURE_ORDER: Final[
    Callable[[ast.AnnAssign, dict[str, ast.Lambda]], bool | str]
] = (
    lambda statement, result: isinstance(statement.value, ast.Call)
    and tuple(result) == tuple(kw.arg for kw in statement.value.keywords)
)
_POLICY_ENSURE_IDENTITY: Final[
    Callable[[ast.AnnAssign, dict[str, ast.Lambda]], bool | str]
] = (
    lambda statement, result: isinstance(statement.value, ast.Call)
    and all(
        kw.arg is not None and result.get(kw.arg) is kw.value
        for kw in statement.value.keywords
    )
)
_POLICY_ENSURE_COUNT: Final[
    Callable[[ast.AnnAssign, dict[str, ast.Lambda]], bool | str]
] = (
    lambda statement, result: isinstance(statement.value, ast.Call)
    and len(result) == len(statement.value.keywords)
)


@deal.pre(_POLICY_PRE_NODE)
@deal.pre(_POLICY_PRE_TARGET)
@deal.pre(_POLICY_PRE_FINAL)
@deal.pre(_POLICY_PRE_TYPE)
@deal.pre(_POLICY_PRE_CONSTRUCTOR)
@deal.pre(_POLICY_PRE_KEYWORDS_ONLY)
@deal.pre(_POLICY_PRE_NONEMPTY)
@deal.pre(_POLICY_PRE_FIELD_NAMES)
@deal.pre(_POLICY_PRE_DISTINCT_FIELDS)
@deal.pre(_POLICY_PRE_LAMBDAS)
@deal.post(_POLICY_POST_MAPPING)
@deal.post(_POLICY_POST_VALUES)
@deal.ensure(_POLICY_ENSURE_ORDER)
@deal.ensure(_POLICY_ENSURE_IDENTITY)
@deal.ensure(_POLICY_ENSURE_COUNT)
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
        or not isinstance(annotation.slice, ast.Name)
        or not annotation.slice.id.startswith('DealPolicy')
        or not isinstance(call, ast.Call)
        or not isinstance(call.func, ast.Name)
        or call.func.id != annotation.slice.id
        or bool(call.args)
        or not call.keywords
    ):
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


# Typed predicates for audit_file; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_AUDIT_FILE_PRE_01: Final[Callable[[object], bool | str]] = (
    lambda path: isinstance(path, Path)
)

_CHECK_AUDIT_FILE_PRE_02: Final[Callable[[Path], bool | str]] = (
    lambda path: path.suffix == '.py'
)

_CHECK_AUDIT_FILE_POST_03: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: result['function_count'] >= 0
    and isinstance(cast(object, result['missing']), list)
    and isinstance(cast(object, result['imports_deal']), bool)
    and result['contract_count'] >= 0
)

_CHECK_AUDIT_FILE_POST_06: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: result['function_count']
    == len(result['function_contracts'])
)

_CHECK_AUDIT_FILE_POST_07: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: result['contract_count']
    == sum(row['contract_count'] for row in result['function_contracts'])
)

_CHECK_AUDIT_FILE_POST_08: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: result['minimum_contracts'] == MINIMUM_CONTRACTS
)

_CHECK_AUDIT_FILE_POST_09: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: len(result['missing']) <= len(result['insufficient'])
)

_CHECK_AUDIT_FILE_POST_10: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: len(result['duplicated']) <= result['function_count']
)

_CHECK_AUDIT_FILE_POST_11: Final[
    Callable[[FileAudit], bool | str]
] = lambda result: result['file_distinct_contract_count'] == sum(
    row['distinct_contract_count'] for row in result['function_contracts']
)

_CHECK_AUDIT_FILE_POST_12: Final[
    Callable[[FileAudit], bool | str]
] = lambda result: result['insufficient_file'] == (
    result['function_count'] > 0
    and result['file_distinct_contract_count'] < MINIMUM_FILE_CONTRACTS
)

_CHECK_AUDIT_FILE_POST_13: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: all(row['line'] > 0 for row in result['function_contracts'])
)

_CHECK_AUDIT_FILE_POST_14: Final[Callable[[FileAudit], bool | str]] = (
    lambda result: all(
        row['contract_count'] >= row['distinct_contract_count'] >= 0
        for row in result['function_contracts']
    )
)

_CHECK_AUDIT_FILE_POST_15: Final[
    Callable[[FileAudit], bool | str]
] = lambda result: len(result['insufficient']) == sum(
    row['distinct_contract_count'] < MINIMUM_CONTRACTS
    for row in result['function_contracts']
)


@deal.pre(_CHECK_AUDIT_FILE_PRE_01)
@deal.pre(_CHECK_AUDIT_FILE_PRE_02)
@deal.post(_CHECK_AUDIT_FILE_POST_03)
@deal.raises(OSError, ValueError, SyntaxError, TypeError)
@deal.has('read', 'import')
# These invariants protect the audit's quantitative claims rather than merely
# checking that its dictionary happens to have the expected field types.
@deal.post(_CHECK_AUDIT_FILE_POST_06)
@deal.post(_CHECK_AUDIT_FILE_POST_07)
@deal.post(_CHECK_AUDIT_FILE_POST_08)
@deal.post(_CHECK_AUDIT_FILE_POST_09)
@deal.post(_CHECK_AUDIT_FILE_POST_10)
@deal.post(_CHECK_AUDIT_FILE_POST_11)
@deal.post(_CHECK_AUDIT_FILE_POST_12)
@deal.post(_CHECK_AUDIT_FILE_POST_13)
@deal.post(_CHECK_AUDIT_FILE_POST_14)
@deal.post(_CHECK_AUDIT_FILE_POST_15)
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
    for statement in tree.body:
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
            policies[statement.target.id] = policy_members(statement)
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
_CHECK_PYTHON_FILES_PRE_01: Final[Callable[[object], bool | str]] = (
    lambda root: isinstance(root, Path)
)

_CHECK_PYTHON_FILES_PRE_02: Final[Callable[[Path], bool | str]] = (
    lambda root: root.is_dir()
)

_CHECK_PYTHON_FILES_POST_03: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: isinstance(cast(object, result), list)
    and len(result) > 0
    and len(result) == len(set(result))
    and all(p.suffix == '.py' for p in result)
)

_CHECK_PYTHON_FILES_POST_06: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: result == sorted(result)
)

_CHECK_PYTHON_FILES_ENSURE_07: Final[
    Callable[[Path, list[Path]], bool | str]
] = lambda root, result: all(path.is_relative_to(root) for path in result)

_CHECK_PYTHON_FILES_POST_08: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: all(path.is_file() for path in result)
)

_CHECK_PYTHON_FILES_POST_09: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: all(not path.is_symlink() for path in result)
)

_CHECK_PYTHON_FILES_ENSURE_10: Final[
    Callable[[Path, list[Path]], bool | str]
] = lambda root, result: all(
    '..' not in path.relative_to(root).parts for path in result
)

_CHECK_PYTHON_FILES_PRE_11: Final[Callable[[Path], bool | str]] = (
    lambda root: root.is_absolute()
)

_CHECK_PYTHON_FILES_POST_12: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: all(path.is_absolute() for path in result)
)

_CHECK_PYTHON_FILES_ENSURE_13: Final[
    Callable[[Path, list[Path]], bool | str]
] = lambda root, result: all(
    path.resolve().is_relative_to(root.resolve()) for path in result
)

_CHECK_PYTHON_FILES_POST_14: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: all(path.parent.is_dir() for path in result)
)

_CHECK_PYTHON_FILES_POST_15: Final[Callable[[list[Path]], bool | str]] = (
    lambda result: all(path.resolve().is_file() for path in result)
)


@deal.pre(_CHECK_PYTHON_FILES_PRE_01)
@deal.pre(_CHECK_PYTHON_FILES_PRE_02)
@deal.post(_CHECK_PYTHON_FILES_POST_03)
@deal.raises(OSError, ValueError, subprocess.SubprocessError)
@deal.has('read', 'syscall')
# Enumerated code must be repository-relative, regular, non-symlink
# Python source and deterministic. A malicious or stale Git index must
# not silently introduce outside paths or missing files into the audit.
@deal.post(_CHECK_PYTHON_FILES_POST_06)
@deal.ensure(_CHECK_PYTHON_FILES_ENSURE_07)
@deal.post(_CHECK_PYTHON_FILES_POST_08)
@deal.post(_CHECK_PYTHON_FILES_POST_09)
@deal.ensure(_CHECK_PYTHON_FILES_ENSURE_10)
@deal.pre(_CHECK_PYTHON_FILES_PRE_11)
@deal.post(_CHECK_PYTHON_FILES_POST_12)
@deal.ensure(_CHECK_PYTHON_FILES_ENSURE_13)
@deal.post(_CHECK_PYTHON_FILES_POST_14)
@deal.post(_CHECK_PYTHON_FILES_POST_15)
def python_files(root: Path) -> list[Path]:
    """Enumerate every relevant tracked Python file within the repository root.

    Use the Git index when present and a constrained local fallback otherwise.
    Reject empty inventories, path escapes, symlinks, and duplicate entries.
    """
    try:
        output = subprocess.check_output(
            [
                'git',
                '-C',
                str(root),
                'ls-files',
                '--cached',
                '--others',
                '--exclude-standard',
                '--',
                '*.py',
            ],
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
        )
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
    ValueError,
    SyntaxError,
    TypeError,
    subprocess.SubprocessError,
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
    lambda: CONTRACTS
    <= {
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
    },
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

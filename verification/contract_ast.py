"""Inspect Deal decorators and resolve immutable local AST policy records.

The structural audit inspects exact original lambda nodes and identifies
duplicated contracts without invoking the audited source. File inventory
and command-line handling remain in check_contract_coverage.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import ast
from collections.abc import Callable, Collection
from typing import Final, NamedTuple, TypedDict, cast

import deal

from library.python.numeric import exact_python_int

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


# Contract: Before call: node is an instance of ast.expr.
@deal.pre(_DEAL_POLICY_COV_01.pre_01)
# Contract: Before call: aliases is an instance of set.
@deal.pre(_DEAL_POLICY_COV_01.pre_02)
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_COV_01.post_03)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Protect against distinct ways to spoof a Deal decorator in Python AST:
# bare names, constants, non-attribute call targets and nested attributes.
# The positive implication separately protects an explicitly imported
# direct Deal attribute from being overlooked by a later AST refactor.
# Contract: Input/output relation: if node is an instance of ast.Name, then
#   result is identical to False.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_06)
# Contract: Input/output relation: if node is an instance of ast.Constant, then
#   result is identical to False.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_07)
# Contract: Input/output relation: if node is an instance of ast.Call, then
#   node.func is an instance of ast.Attribute or result is identical to False.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_08)
# Contract: Input/output relation: if node is an instance of ast.Attribute,
#   then node.value is an instance of ast.Name or result is identical to False.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_09)
# Contract: Input/output relation: if (node is an instance of ast.Attribute;
#   and node.value is an instance of ast.Name; and node.value.id belongs to
#   aliases; and node.attr belongs to CONTRACTS), then result is identical to
#   True.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_10)
# Contract: Input/output relation: if node is an instance of ast.Subscript,
#   then it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_11)
# Contract: Input/output relation: if node is an instance of ast.BinOp, then it
#   is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_12)
# Contract: Input/output relation: if node is an instance of ast.Compare, then
#   it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_13)
# Contract: Input/output relation: if node is an instance of ast.Lambda, then
#   it is not the case that result is truthy.
@deal.ensure(_DEAL_POLICY_COV_01.ensure_14)
# Contract: Input/output relation: if node is an instance of ast.Dict, then it
#   is not the case that result is truthy.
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


# Contract: Before call: node is an instance of (ast.FunctionDef,
#   ast.AsyncFunctionDef).
@deal.pre(_DEAL_POLICY_COV_03.pre_01)
# Contract: Before call: node.lineno is greater than 0.
@deal.pre(_DEAL_POLICY_COV_03.pre_02)
# Contract: Before call: (aliases is an instance of set; and for every a in
#   aliases, a is an instance of str).
@deal.pre(_DEAL_POLICY_COV_03.pre_03)
# Contract: Before call: for every d in node.decorator_list, d is an instance
#   of ast.expr.
@deal.pre(_DEAL_POLICY_COV_03.pre_04)
# Contract: On return: the set of result equals {'name', 'line', 'documented',
#   'contract_count', 'distinct_contract_count', 'duplicate_contract_count'}.
@deal.post(_DEAL_POLICY_COV_03.post_05)
# Contract: Input/output relation: result['name'] equals node.name.
@deal.ensure(_DEAL_POLICY_COV_03.ensure_06)
# Contract: Input/output relation: result['line'] equals node.lineno.
@deal.ensure(_DEAL_POLICY_COV_03.ensure_07)
# Contract: Input/output relation: result['documented'] equals
#   len((ast.get_docstring(node) or '').split()) >= 6.
@deal.ensure(_DEAL_POLICY_COV_03.ensure_08)
# Contract: Input/output relation: result['contract_count'] equals the sum of
#   (is_contract(d, aliases) for d in node.decorator_list).
@deal.ensure(_DEAL_POLICY_COV_03.ensure_09)
# Contract: On return: result['distinct_contract_count'] lies in [0,
#   result['contract_count']].
@deal.post(_DEAL_POLICY_COV_03.post_10)
# Contract: On return: if result['contract_count'] differs from 0, then
#   result['distinct_contract_count'] is greater than 0.
@deal.post(_DEAL_POLICY_COV_03.post_11)
# Contract: On return: result['duplicate_contract_count'] equals
#   result['contract_count'] - result['distinct_contract_count'].
@deal.post(_DEAL_POLICY_COV_03.post_12)
# Contract: On return: for every key in ('contract_count',
#   'distinct_contract_count', 'duplicate_contract_count'), result[key] has the
#   exact built-in integer type.
@deal.post(_DEAL_POLICY_COV_03.post_13)
# Contract: Permit only these exception types to escape: ValueError, TypeError.
@deal.raises(ValueError, TypeError)
# Contract: Allow only these declared Deal effects: import.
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
                if not isinstance(argument, ast.Lambda):
                    normalized_arguments.append(
                        ('expression', ast.dump(
                            argument, include_attributes=False,
                        )),
                    )
                    continue
                formals = {
                    parameter.arg
                    for parameter in (
                        argument.args.posonlyargs
                        + argument.args.args
                        + argument.args.kwonlyargs
                    )
                }
                formals.update(
                    parameter.arg
                    for parameter in (
                        argument.args.vararg, argument.args.kwarg,
                    )
                    if parameter is not None
                )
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
                        ('closed-lambda', ast.dump(
                            argument.body, include_attributes=False,
                        )),
                    )
                else:
                    normalized_arguments.append(
                        ('lambda', ast.dump(
                            argument, include_attributes=False,
                        )),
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


# Contract: Before call: statement is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_COV_05.pre_node)
# Contract: Before call: (statement.target is an instance of ast.Name; and
#   statement.target.id starts with '_DEAL_POLICY_').
@deal.pre(_DEAL_POLICY_COV_05.pre_target)
# Contract: Before call: (statement.annotation is an instance of ast.Subscript;
#   and statement.annotation.value is an instance of ast.Name; and
#   statement.annotation.value.id equals 'Final').
@deal.pre(_DEAL_POLICY_COV_05.pre_final)
# Contract: Before call: (statement.annotation is an instance of ast.Subscript;
#   and statement.annotation.slice is an instance of ast.Name; and
#   statement.annotation.slice.id starts with 'DealPolicy').
@deal.pre(_DEAL_POLICY_COV_05.pre_type)
# Contract: Before call: (statement.value is an instance of ast.Call; and
#   statement.value.func is an instance of ast.Name; and statement.annotation
#   is an instance of ast.Subscript; and statement.annotation.slice is an
#   instance of ast.Name; and statement.value.func.id equals
#   statement.annotation.slice.id).
@deal.pre(_DEAL_POLICY_COV_05.pre_constructor)
# Contract: Before call: (statement.value is an instance of ast.Call; and it is
#   not the case that statement.value.args is truthy).
@deal.pre(_DEAL_POLICY_COV_05.pre_keywords_only)
# Contract: Before call: (statement.value is an instance of ast.Call; and
#   statement.value.keywords is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_COV_05.pre_nonempty)
# Contract: Before call: (statement.value is an instance of ast.Call; and for
#   every kw in statement.value.keywords, (kw.arg is not identical to None; and
#   kw.arg is a valid identifier; and it is not the case that kw.arg starts
#   with '_')).
@deal.pre(_DEAL_POLICY_COV_05.pre_field_names)
# Contract: Before call: (statement.value is an instance of ast.Call; and the
#   number of items in {kw.arg for kw in statement.value.keywords} equals the
#   number of items in statement.value.keywords).
@deal.pre(_DEAL_POLICY_COV_05.pre_distinct_fields)
# Contract: Before call: (statement.value is an instance of ast.Call; and for
#   every kw in statement.value.keywords, kw.value is an instance of
#   ast.Lambda).
@deal.pre(_DEAL_POLICY_COV_05.pre_lambdas)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_COV_05.post_mapping)
# Contract: On return: for every value in the values of result, value is an
#   instance of ast.Lambda.
@deal.post(_DEAL_POLICY_COV_05.post_values)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and tuple(result) equals tuple((kw.arg for kw in
#   statement.value.keywords))).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_order)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and for every kw in statement.value.keywords, (kw.arg is not identical to
#   None; and result.get(kw.arg) is identical to kw.value)).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_identity)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and the number of items in result equals the number of items in
#   statement.value.keywords).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_count)
# Contract: Permit only these exception types to escape: ValueError, TypeError.
@deal.raises(ValueError, TypeError)
# Contract: Permit no external side effects under Deal's effect model.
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
    post_values: _TuplePolicyMembersCombinedCheck2
    ensure_fields: _TuplePolicyMembersCombinedCheck3
    ensure_length: _TuplePolicyMembersCombinedCheck3
    ensure_identity: _TuplePolicyMembersCombinedCheck3
    ensure_annotations: _TuplePolicyMembersCombinedCheck3


_DEAL_ARGS_TUPLE_AUDIT_COMBINED: Final[
    tuple[
        Callable[[object, object, object], bool | str],
        _TuplePolicyMembersCombinedCheck1, _TuplePolicyMembersCombinedCheck1,
        _TuplePolicyMembersCombinedCheck1, Callable[[object], bool | str],
        _TuplePolicyMembersCombinedCheck2, _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck2, _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3, _TuplePolicyMembersCombinedCheck3,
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


# Contract: Before call: for every node in (record, arguments, binding), node
#   is an instance of ast.stmt.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_nodes)
# Contract: Before call: record is an instance of ast.ClassDef.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_record)
# Contract: Before call: arguments is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_arguments)
# Contract: Before call: binding is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_binding)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_mapping)
# Contract: On return: for every name in result, (name is a valid identifier;
#   and it is not the case that name starts with '_').
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_names)
# Contract: On return: the number of items in {id(node) for node in
#   result.values()} equals the number of items in result.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_unique)
# Contract: On return: the result is truthy (nonempty or nonzero).
@deal.post(bool)
# Contract: On return: for every node in the values of result, node is an
#   instance of ast.Lambda.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_values)
# Contract: Input/output relation: (record is an instance of ast.ClassDef; and
#   tuple(result) equals tuple((field.target.id for field in record.body if
#   isinstance(field, ast.AnnAssign) and isinstance(field.target, ast.Name)))).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_fields)
# Contract: Input/output relation: (arguments is an instance of ast.AnnAssign;
#   and arguments.value is an instance of ast.Tuple; and the number of items in
#   arguments.value.elts equals the number of items in result).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_length)
# Contract: Input/output relation: (arguments is an instance of ast.AnnAssign;
#   and arguments.value is an instance of ast.Tuple; and for every (left,
#   right) in zip(result.values(), arguments.value.elts, strict=True), left is
#   identical to right).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_identity)
# Contract: Input/output relation: (record is an instance of ast.ClassDef; and
#   arguments is an instance of ast.AnnAssign; and arguments.annotation is an
#   instance of ast.Subscript; and arguments.annotation.slice is an instance of
#   ast.Subscript; and arguments.annotation.slice.slice is an instance of
#   ast.Tuple; and tuple((ast.dump(field.annotation) for field in record.body
#   if isinstance(field, ast.AnnAssign))) equals tuple((ast.dump(item) for item
#   in arguments.annotation.slice.slice.elts))).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_annotations)
# Contract: Permit only these exception types to escape: ValueError, TypeError.
@deal.raises(ValueError, TypeError)
# Contract: Allow only these declared Deal effects: import.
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

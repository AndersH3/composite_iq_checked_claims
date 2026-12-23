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
from verification import policy_record_ast

# Preserve the public AST inspection entry points without wrapping them.
policy_members = policy_record_ast.policy_members
tuple_policy_members = policy_record_ast.tuple_policy_members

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

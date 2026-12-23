"""Adapt Deal 4.24.6 source resolution and synthetic AST range metadata.

The upstream Deal linter constructs a compilation AST that can retain an
end-column offset earlier than its start-column offset on Python 3.12/3.13.
Only invalid location metadata is repaired. Resolve immutable policy fields to
their exact lambda nodes; all native mathematical/effect rules still run.
Requesting researcher: Anders Hellström. AI-assisted implementation.
"""

import ast
from collections.abc import Callable, Mapping
from importlib import import_module
from types import CodeType, MappingProxyType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable

import deal
from deal.linter._contract import Category, Contract

from verification.check_contract_coverage import (
    default_policy_members,
    policy_members,
    tuple_policy_members,
)


# AST location attributes are present only on locatable node subclasses.
# Check the writable structural boundary before updating a single endpoint.
@runtime_checkable
class _LineEndpoint(Protocol):
    """Writable end-line metadata of a located Python AST node."""

    end_lineno: int | None


@runtime_checkable
class _ColumnEndpoint(Protocol):
    """Writable end-column metadata of a located Python AST node."""

    end_col_offset: int | None


# Typed predicates for compile_fixed_locations; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
# Runtime return-class validation must be able to inspect an arbitrary
# object.
type _CompileFixedLocationsCombinedCheck1 = Callable[[object], bool | str]
type _CompileFixedLocationsCombinedCheck2 = Callable[[Contract], bool | str]
type _CompileFixedLocationsCombinedCheck3 = Callable[[CodeType], bool | str]


class DealPolicyCompileFixedLocationsCombined(NamedTuple):
    """Typed immutable validators for compile fixed locations."""

    pre_01: _CompileFixedLocationsCombinedCheck1
    pre_02: _CompileFixedLocationsCombinedCheck2
    pre_03: _CompileFixedLocationsCombinedCheck2
    pre_04: _CompileFixedLocationsCombinedCheck2
    pre_05: _CompileFixedLocationsCombinedCheck2
    pre_06: _CompileFixedLocationsCombinedCheck2
    pre_07: _CompileFixedLocationsCombinedCheck2
    pre_08: _CompileFixedLocationsCombinedCheck2
    pre_09: _CompileFixedLocationsCombinedCheck2
    pre_10: _CompileFixedLocationsCombinedCheck2
    pre_11: _CompileFixedLocationsCombinedCheck2
    post_12: _CompileFixedLocationsCombinedCheck1
    post_13: _CompileFixedLocationsCombinedCheck3
    post_14: _CompileFixedLocationsCombinedCheck3
    post_15: _CompileFixedLocationsCombinedCheck3
    post_16: _CompileFixedLocationsCombinedCheck3
    post_17: _CompileFixedLocationsCombinedCheck3
    post_18: _CompileFixedLocationsCombinedCheck3
    post_19: _CompileFixedLocationsCombinedCheck3


_DEAL_ARGS_COMPAT_01_COMBINED: Final[
    tuple[
        _CompileFixedLocationsCombinedCheck1,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck2,
        _CompileFixedLocationsCombinedCheck1,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
        _CompileFixedLocationsCombinedCheck3,
    ]
] = (
    # pre_01
    lambda contract: isinstance(contract, Contract),
    # pre_02
    lambda contract: isinstance(cast(object, contract.category), Category),
    # pre_03
    lambda contract: isinstance(cast(object, contract.args), tuple),
    # pre_04
    lambda contract: isinstance(cast(object, contract.kwargs), tuple),
    # pre_05
    lambda contract: isinstance(cast(object, contract.context), dict),
    # pre_06
    lambda contract: isinstance(
        cast(object, contract.func_args), ast.arguments,
    ),
    # pre_07
    lambda contract: isinstance(cast(object, contract.line), int),
    # pre_08
    lambda contract: contract.line >= 0,
    # pre_09
    lambda contract: isinstance(cast(object, contract.module), ast.Module),
    # pre_10
    lambda contract: isinstance(cast(object, contract.module.body), list),
    # pre_11
    lambda contract: bool(contract.module.body),
    # post_12
    lambda result: isinstance(result, CodeType),
    # post_13
    lambda result: result.co_filename == '<ast>',
    # post_14
    lambda result: result.co_name == '<module>',
    # post_15
    lambda result: result.co_argcount == 0,
    # post_16
    lambda result: result.co_posonlyargcount == 0,
    # post_17
    lambda result: result.co_kwonlyargcount == 0,
    # post_18
    lambda result: result.co_nlocals == 0,
    # post_19
    lambda result: bool(result.co_code),
)


_DEAL_POLICY_COMPAT_01: Final[DealPolicyCompileFixedLocationsCombined] = (
    DealPolicyCompileFixedLocationsCombined(*_DEAL_ARGS_COMPAT_01_COMBINED)
)


# Contract: Before call: contract is an instance of Contract.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_01)
# Contract: Before call: contract.category is an instance of Category.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_02)
# Contract: Before call: contract.args is an instance of tuple.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_03)
# Contract: Before call: contract.kwargs is an instance of tuple.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_04)
# Contract: Before call: contract.context is an instance of dict.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_05)
# Contract: Before call: contract.func_args is an instance of ast.arguments.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_06)
# Contract: Before call: contract.line is an instance of int.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_07)
# Contract: Before call: contract.line is at least 0.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_08)
# Contract: Before call: contract.module is an instance of ast.Module.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_09)
# Contract: Before call: contract.module.body is an instance of list.
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_10)
# Contract: Before call: contract.module.body is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_11)
# Contract: On return: result is an instance of CodeType.
@deal.post(_DEAL_POLICY_COMPAT_01.post_12)
# Contract: On return: result.co_filename equals '<ast>'.
@deal.post(_DEAL_POLICY_COMPAT_01.post_13)
# Contract: On return: result.co_name equals '<module>'.
@deal.post(_DEAL_POLICY_COMPAT_01.post_14)
# Contract: On return: result.co_argcount equals 0.
@deal.post(_DEAL_POLICY_COMPAT_01.post_15)
# Contract: On return: result.co_posonlyargcount equals 0.
@deal.post(_DEAL_POLICY_COMPAT_01.post_16)
# Contract: On return: result.co_kwonlyargcount equals 0.
@deal.post(_DEAL_POLICY_COMPAT_01.post_17)
# Contract: On return: result.co_nlocals equals 0.
@deal.post(_DEAL_POLICY_COMPAT_01.post_18)
# Contract: On return: result.co_code is truthy (nonempty or nonzero).
@deal.post(_DEAL_POLICY_COMPAT_01.post_19)
# Contract: Permit only these exception types to escape: SyntaxError,
#   ValueError, TypeError.
@deal.raises(SyntaxError, ValueError, TypeError)
# Contract: Allow only these declared Deal effects: import.
@deal.has('import')
def compile_fixed_locations(contract: Contract) -> CodeType:
    """Compile full Deal contract AST, repairing source-location ranges only.

    Invariant: all executable AST nodes, lambda argument annotations, external
    dependencies, effect contracts and computed validator expressions are
    preserved unchanged. Only impossible location end markers are corrected.
    The compiled module is ordinary top-level Python bytecode.
    """
    module = ast.fix_missing_locations(contract.module)
    for node in ast.walk(module):
        start_line = cast(object, getattr(node, 'lineno', None))
        end_line = cast(object, getattr(node, 'end_lineno', None))
        if start_line is None or end_line is None:
            continue
        if not isinstance(start_line, int) or not isinstance(end_line, int):
            raise TypeError('AST line locations must be integers')
        if end_line < start_line:
            # AST declares location attributes only on some subclasses.
            # The preceding getattr checks establish the attribute exists.
            if not isinstance(node, _LineEndpoint):
                raise TypeError('Expected writable AST end-line metadata')
            node.end_lineno = start_line
            end_line = start_line
        start_col = cast(object, getattr(node, 'col_offset', None))
        end_col = cast(object, getattr(node, 'end_col_offset', None))
        if (
            start_line == end_line
            and start_col is not None
            and end_col is not None
        ):
            if not isinstance(start_col, int) or not isinstance(end_col, int):
                raise TypeError('AST column locations must be integers')
            if end_col < start_col:
                if not isinstance(node, _ColumnEndpoint):
                    raise TypeError(
                        'Expected writable AST end-column metadata',
                    )
                node.end_col_offset = start_col
    return compile(module, filename='<ast>', mode='exec')


# Astroid 3.3.11 does not publish a PEP 561 typed distribution. Expose
# only the source-node operations used by the pinned resolution hook.
# The runtime checks below retain actual nominal class identities.
@runtime_checkable
class SourceNode(Protocol):
    """Pinned source node metadata and its exact text rendering operation."""

    parent: object
    lineno: int | None
    col_offset: int | None
    end_lineno: int | None
    end_col_offset: int | None
    as_string: Callable[[], str]


@runtime_checkable
class _AttributeNode(Protocol):
    """An attribute expression exposes its base and unqualified field."""

    expr: object
    attrname: str


@runtime_checkable
class _NameNode(Protocol):
    """Name references support source-level lexical definition lookup."""

    name: str
    lookup: Callable[[str], tuple[object, list[object]]]


@runtime_checkable
class _ValueNode(Protocol):
    """Assignment or keyword node carrying one original value expression."""

    value: object


@runtime_checkable
class _CallNode(Protocol):
    """Constructor call provides its ordered keyword expression nodes."""

    keywords: list[object]
    args: list[object]


@runtime_checkable
class _BodyNode(Protocol):
    """Source statement sequence retaining the original lexical order."""

    body: list[object]


@runtime_checkable
class _TupleNode(Protocol):
    """Original tuple value nodes in the declared positional order."""

    elts: list[object]


@runtime_checkable
class _KeywordNode(Protocol):
    """A constructor keyword retains its exact name and value expression."""

    arg: str | None
    value: object


# The dynamic module namespace contains unrelated objects. Select exactly
# the nominal classes required by the resolver and validate every
# value before exposing the read-only, class-typed registry. This ensures
# exact class identity checks are meaningful to strict type checkers.
_NODE_CLASS_NAMES = (
    'Attribute', 'Name', 'AssignName', 'AnnAssign',
    'Call', 'Keyword', 'Lambda', 'Tuple', 'ClassDef',
)
_raw_node_namespace: Mapping[str, object] = cast(
    Mapping[str, object], vars(import_module('astroid.nodes')),
)
_selected_node_types = {
    name: _raw_node_namespace.get(name) for name in _NODE_CLASS_NAMES
}
if not all(isinstance(value, type) for value in _selected_node_types.values()):
    raise TypeError('Expected pinned astroid source node classes')
_NODE_TYPES: Final[Mapping[str, type[object]]] = MappingProxyType(
    cast(Mapping[str, type[object]], _selected_node_types),
)
# Classify the pinned node types by object identity, not by spelling,
# inheritance, or a metaclass-defined equality/hash operation. The forward
# registry keeps those class objects alive, making their identities stable.
# A reverse registry gives the resolver one nominal vocabulary for both
# source and result nodes, without widening acceptance to subclasses.
_NODE_KINDS: Final[Mapping[int, str]] = MappingProxyType(
    {id(node_class): name for name, node_class in _NODE_TYPES.items()},
)
if len(_NODE_KINDS) != len(_NODE_CLASS_NAMES):
    raise TypeError('Expected distinct pinned astroid node classes')

# The pinned private hook already resolves a direct named lambda into its
# definition. The original implementation handles every non-policy node.
# Read the exact pinned staticmethod descriptor rather than invoking general
# attribute lookup (which could instead bind an inherited or dynamic hook).
_contract_namespace = cast(Mapping[str, object], vars(Contract))
_resolver_descriptor = _contract_namespace.get('_resolve_name')
if not isinstance(_resolver_descriptor, staticmethod):
    raise TypeError('Expected the pinned Deal static resolver descriptor')
_raw_resolver: object = cast(object, _resolver_descriptor.__func__)
if not callable(_raw_resolver):
    raise TypeError('Expected the pinned Deal source resolver')
_UPSTREAM_RESOLVER: Final[Callable[[SourceNode], object]] = cast(
    Callable[[SourceNode], object], _raw_resolver,
)


type _ResolveTupleMemberCombinedCheck1 = Callable[
    [SourceNode, str, ast.AnnAssign], bool | str,
]
type _ResolveTupleMemberCombinedCheck2 = Callable[[SourceNode], bool | str]


class DealPolicyResolveTupleMemberCombined(NamedTuple):
    """Guard the typed boundary between astroid and the source audit.

    Preserve the defining tuple, source positions and original member.
    """

    pre_assignment: Callable[[object, str, ast.AnnAssign], bool | str]
    pre_name: _ResolveTupleMemberCombinedCheck1
    pre_parent: _ResolveTupleMemberCombinedCheck1
    pre_location: _ResolveTupleMemberCombinedCheck1
    pre_parsed_target: _ResolveTupleMemberCombinedCheck1
    pre_parsed_call: _ResolveTupleMemberCombinedCheck1
    post_node: Callable[[object], bool | str]
    post_parent: _ResolveTupleMemberCombinedCheck2
    post_identity: _ResolveTupleMemberCombinedCheck2
    post_line: _ResolveTupleMemberCombinedCheck2
    post_column: _ResolveTupleMemberCombinedCheck2
    post_text: _ResolveTupleMemberCombinedCheck2
    ensure_preceding: Callable[
        [SourceNode, str, ast.AnnAssign, SourceNode], bool | str,
    ]


_DEAL_ARGS_TUPLE_RESOLUTION_COMBINED: Final[
    tuple[
        Callable[[object, str, ast.AnnAssign], bool | str],
        _ResolveTupleMemberCombinedCheck1,
        _ResolveTupleMemberCombinedCheck1,
        _ResolveTupleMemberCombinedCheck1,
        _ResolveTupleMemberCombinedCheck1,
        _ResolveTupleMemberCombinedCheck1,
        Callable[[object], bool | str],
        _ResolveTupleMemberCombinedCheck2,
        _ResolveTupleMemberCombinedCheck2,
        _ResolveTupleMemberCombinedCheck2,
        _ResolveTupleMemberCombinedCheck2,
        _ResolveTupleMemberCombinedCheck2,
        Callable[[SourceNode, str, ast.AnnAssign, SourceNode], bool | str],
    ]
] = (
    # pre_assignment
    lambda assignment, name, parsed: (
        isinstance(assignment, SourceNode)
        and _NODE_KINDS.get(id(type(assignment))) == 'AnnAssign'
    ),
    # pre_name
    lambda assignment, name, parsed: (
        name.isidentifier() and (not name.startswith('_'))
    ),
    # pre_parent
    lambda assignment, name, parsed: isinstance(assignment.parent, _BodyNode),
    # pre_location
    lambda assignment, name, parsed: (
        assignment.lineno is not None and assignment.lineno > 0
    ),
    # pre_parsed_target
    lambda assignment, name, parsed: (
        isinstance(parsed.target, ast.Name)
        and parsed.target.id.startswith('_DEAL_POLICY_')
    ),
    # pre_parsed_call
    lambda assignment, name, parsed: (
        isinstance(parsed.value, ast.Call) and len(parsed.value.args) == 1
    ),
    # post_node
    lambda result: (
        isinstance(result, SourceNode)
        and _NODE_KINDS.get(id(type(result))) == 'Lambda'
    ),
    # post_parent
    lambda result: _NODE_KINDS.get(id(type(result.parent))) == 'Tuple',
    # post_identity
    lambda result: (
        isinstance(result.parent, _TupleNode)
        and any(item is result for item in result.parent.elts)
    ),
    # post_line
    lambda result: result.lineno is not None and result.lineno > 0,
    # post_column
    lambda result: result.col_offset is not None and result.col_offset >= 0,
    # post_text
    lambda result: result.as_string().startswith('lambda '),
    # ensure_preceding
    lambda assignment, name, parsed, result: (
        result.lineno is not None
        and assignment.lineno is not None
        and (result.lineno < assignment.lineno)
    ),
)


_DEAL_POLICY_TUPLE_RESOLUTION: Final[DealPolicyResolveTupleMemberCombined] = (
    DealPolicyResolveTupleMemberCombined(*_DEAL_ARGS_TUPLE_RESOLUTION_COMBINED)
)


# Contract: Before call: (assignment is an instance of SourceNode; and
#   _NODE_KINDS.get(id(type(assignment))) equals 'AnnAssign').
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_assignment)
# Contract: Before call: (name is a valid identifier; and it is not the case
#   that name starts with '_').
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_name)
# Contract: Before call: assignment.parent is an instance of _BodyNode.
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_parent)
# Contract: Before call: (assignment.lineno is not identical to None; and
#   assignment.lineno is greater than 0).
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_location)
# Contract: Before call: (parsed.target is an instance of ast.Name; and
#   parsed.target.id starts with '_DEAL_POLICY_').
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_parsed_target)
# Contract: Before call: (parsed.value is an instance of ast.Call; and the
#   number of items in parsed.value.args equals 1).
@deal.pre(_DEAL_POLICY_TUPLE_RESOLUTION.pre_parsed_call)
# Contract: On return: (result is an instance of SourceNode; and
#   _NODE_KINDS.get(id(type(result))) equals 'Lambda').
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_node)
# Contract: On return: _NODE_KINDS.get(id(type(result.parent))) equals 'Tuple'.
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_parent)
# Contract: On return: (result.parent is an instance of _TupleNode; and for at
#   least one item in result.parent.elts, item is identical to result).
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_identity)
# Contract: On return: (result.lineno is not identical to None; and
#   result.lineno is greater than 0).
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_line)
# Contract: On return: (result.col_offset is not identical to None; and
#   result.col_offset is at least 0).
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_column)
# Contract: On return: result.as_string() starts with 'lambda '.
@deal.post(_DEAL_POLICY_TUPLE_RESOLUTION.post_text)
# Contract: Input/output relation: (result.lineno is not identical to None; and
#   assignment.lineno is not identical to None; and result.lineno is less than
#   assignment.lineno).
@deal.ensure(_DEAL_POLICY_TUPLE_RESOLUTION.ensure_preceding)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   SyntaxError, AttributeError.
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError)
# Contract: Allow only these declared Deal effects: read, import, global.
@deal.has('read', 'import', 'global')
def resolve_tuple_member(
    assignment: SourceNode, name: str, parsed: ast.AnnAssign,
) -> SourceNode:
    """Return the original validator in the defining immutable tuple.

    The preceding statements must match the same schema as the AST auditor.
    Lexical source positions and parent links remain intact; failures never
    silently bypass the native Deal linter.
    """
    # The class and typed tuple immediately precede the binding.
    # Keep the exact original astroid lambda rather than reparsing it
    # into a detached node with a changed lexical scope.
    if not isinstance(assignment.parent, _BodyNode):
        raise ValueError('Missing tuple policy statement scope')
    body = assignment.parent.body
    index = body.index(assignment)
    if index < 2:
        raise ValueError('Missing preceding tuple policy declarations')
    record, arguments = body[index - 2], body[index - 1]
    if not (
        isinstance(record, SourceNode)
        and isinstance(arguments, SourceNode)
        and isinstance(arguments, _ValueNode)
        and isinstance(arguments.value, _TupleNode)
        and _NODE_KINDS.get(id(type(arguments.value))) == 'Tuple'
    ):
        raise ValueError('Missing tuple policy schema or arguments')
    schema_nodes = ast.parse(record.as_string()).body
    argument_nodes = ast.parse(arguments.as_string()).body
    if len(schema_nodes) != 1 or len(argument_nodes) != 1:
        raise ValueError('Invalid tuple policy source declarations')
    members = tuple_policy_members(
        schema_nodes[0], argument_nodes[0], parsed,
    )
    if name not in members:
        raise ValueError('Unresolved Deal tuple policy field')
    validators = arguments.value.elts
    original = validators[tuple(members).index(name)]
    if _NODE_KINDS.get(id(type(original))) == 'Lambda' and isinstance(
        original, SourceNode,
    ):
        return original
    raise ValueError('Missing original Deal tuple policy lambda')


class DealPolicyDefaultResolution(NamedTuple):
    """Ensure native lint uses the original class-field lambda."""

    source_assignment: Callable[[object, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: isinstance(assignment, SourceNode)
    )
    field_name: Callable[[SourceNode, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: name.isidentifier()
    )
    public_name: Callable[[SourceNode, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: not name.startswith('_')
    )
    constructor: Callable[[SourceNode, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: isinstance(parsed.value, ast.Call)
    )
    source_scope: Callable[[SourceNode, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: isinstance(
            assignment.parent, _BodyNode,
        )
    )
    source_line: Callable[[SourceNode, str, ast.AnnAssign], bool | str] = (
        lambda assignment, name, parsed: (
            assignment.lineno is not None and assignment.lineno > 0
        )
    )
    result_node: Callable[[object], bool | str] = lambda result: isinstance(
        result, SourceNode,
    )
    lambda_kind: Callable[[SourceNode], bool | str] = lambda result: (
        _NODE_KINDS.get(id(type(result))) == 'Lambda'
    )
    field_parent: Callable[[SourceNode], bool | str] = lambda result: (
        _NODE_KINDS.get(id(type(result.parent))) == 'AnnAssign'
    )
    original_value: Callable[[SourceNode], bool | str] = lambda result: (
        isinstance(result.parent, _ValueNode) and result.parent.value is result
    )
    result_line: Callable[[SourceNode], bool | str] = lambda result: (
        result.lineno is not None and result.lineno > 0
    )
    result_column: Callable[[SourceNode], bool | str] = lambda result: (
        result.col_offset is not None and result.col_offset >= 0
    )
    precedes_instance: Callable[
        [SourceNode, str, ast.AnnAssign, SourceNode], bool | str,
    ] = lambda assignment, name, parsed, result: (
        assignment.lineno is not None
        and result.lineno is not None
        and result.lineno < assignment.lineno
    )


_DEAL_POLICY_DEFAULT_RESOLUTION: Final[DealPolicyDefaultResolution] = (
    DealPolicyDefaultResolution()
)


# Contract: Before call: assignment is an instance of SourceNode.
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.source_assignment)
# Contract: Before call: name is a valid identifier.
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.field_name)
# Contract: Before call: it is not the case that name starts with '_'.
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.public_name)
# Contract: Before call: parsed.value is an instance of ast.Call.
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.constructor)
# Contract: Before call: assignment.parent is an instance of _BodyNode.
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.source_scope)
# Contract: Before call: (assignment.lineno is not identical to None; and
#   assignment.lineno is greater than 0).
@deal.pre(_DEAL_POLICY_DEFAULT_RESOLUTION.source_line)
# Contract: On return: result is an instance of SourceNode.
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.result_node)
# Contract: On return: _NODE_KINDS.get(id(type(result))) equals 'Lambda'.
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.lambda_kind)
# Contract: On return: _NODE_KINDS.get(id(type(result.parent))) equals
#   'AnnAssign'.
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.field_parent)
# Contract: On return: (result.parent is an instance of _ValueNode; and
#   result.parent.value is identical to result).
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.original_value)
# Contract: On return: (result.lineno is not identical to None; and
#   result.lineno is greater than 0).
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.result_line)
# Contract: On return: (result.col_offset is not identical to None; and
#   result.col_offset is at least 0).
@deal.post(_DEAL_POLICY_DEFAULT_RESOLUTION.result_column)
# Contract: Input/output relation: (assignment.lineno is not identical to None;
#   and result.lineno is not identical to None; and result.lineno is less than
#   assignment.lineno).
@deal.ensure(_DEAL_POLICY_DEFAULT_RESOLUTION.precedes_instance)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   SyntaxError, AttributeError.
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError)
# Contract: Allow only these declared Deal effects: read, import, global.
@deal.has('read', 'import', 'global')
def resolve_default_member(
    assignment: SourceNode, name: str, parsed: ast.AnnAssign,
) -> SourceNode:
    """Return the original astroid lambda from a defaulted policy field.

    The immediately preceding class must pass the same structural checker
    used for coverage. Retain the defining node and its lexical scope for
    native mathematical and effect checks.
    """
    if not isinstance(assignment.parent, _BodyNode):
        raise ValueError('Missing default policy statement scope')
    body = assignment.parent.body
    index = body.index(assignment)
    if index == 0:
        raise ValueError('Missing preceding default policy class')
    record = body[index - 1]
    if not isinstance(record, SourceNode) or not isinstance(record, _BodyNode):
        raise ValueError('Missing original class field nodes')
    schema = ast.parse(record.as_string()).body
    if len(schema) != 1:
        raise ValueError('Invalid default policy source declarations')
    members = default_policy_members(schema[0], parsed)
    if name not in members:
        raise ValueError('Unresolved Deal default policy field')
    # Astroid stores the class docstring separately from its body.
    # The validated default fields must match its original statement order.
    if len(record.body) != len(members):
        raise ValueError('Default policy source field inventory differs')
    field = record.body[tuple(members).index(name)]
    if (
        isinstance(field, _ValueNode)
        and isinstance(field.value, SourceNode)
        and _NODE_KINDS.get(id(type(field.value))) == 'Lambda'
    ):
        return field.value
    raise ValueError('Missing original Deal default policy lambda')


type _ResolvePolicyMemberCombinedCheck1 = Callable[[object], bool | str]
type _ResolvePolicyMemberCombinedCheck2 = Callable[[SourceNode], bool | str]
type _ResolvePolicyMemberCombinedCheck3 = Callable[
    [SourceNode, SourceNode], bool | str,
]


class DealPolicyResolvePolicyMemberCombined(NamedTuple):
    """Typed immutable validators for resolve."""

    pre_node: _ResolvePolicyMemberCombinedCheck1
    pre_parent: _ResolvePolicyMemberCombinedCheck2
    pre_line: _ResolvePolicyMemberCombinedCheck2
    pre_column: _ResolvePolicyMemberCombinedCheck2
    pre_end_line: _ResolvePolicyMemberCombinedCheck2
    pre_end_column: _ResolvePolicyMemberCombinedCheck2
    pre_attribute: _ResolvePolicyMemberCombinedCheck2
    pre_attr_base: _ResolvePolicyMemberCombinedCheck2
    pre_name: _ResolvePolicyMemberCombinedCheck2
    post_node: _ResolvePolicyMemberCombinedCheck1
    ensure_unchanged: _ResolvePolicyMemberCombinedCheck3
    ensure_policy_lambda: _ResolvePolicyMemberCombinedCheck3
    ensure_policy_field: _ResolvePolicyMemberCombinedCheck3
    ensure_other_attribute: _ResolvePolicyMemberCombinedCheck3


_DEAL_ARGS_COMPAT_04_COMBINED: Final[
    tuple[
        _ResolvePolicyMemberCombinedCheck1,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck2,
        _ResolvePolicyMemberCombinedCheck1,
        _ResolvePolicyMemberCombinedCheck3,
        _ResolvePolicyMemberCombinedCheck3,
        _ResolvePolicyMemberCombinedCheck3,
        _ResolvePolicyMemberCombinedCheck3,
    ]
] = (
    # pre_node
    lambda node: (
        isinstance(node, SourceNode)
        and type(node).__module__.startswith('astroid.')
    ),
    # pre_parent
    lambda node: node.parent is None or isinstance(node.parent, SourceNode),
    # pre_line
    lambda node: node.lineno is None or node.lineno >= 0,
    # pre_column
    lambda node: node.col_offset is None or node.col_offset >= 0,
    # pre_end_line
    lambda node: node.end_lineno is None or node.end_lineno >= 0,
    # pre_end_column
    lambda node: node.end_col_offset is None or node.end_col_offset >= 0,
    # pre_attribute
    lambda node: (
        _NODE_KINDS.get(id(type(node))) != 'Attribute'
        or (isinstance(node, _AttributeNode) and node.attrname.isidentifier())
    ),
    # pre_attr_base
    lambda node: (
        _NODE_KINDS.get(id(type(node))) != 'Attribute'
        or (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, SourceNode)
        )
    ),
    # pre_name
    lambda node: (
        _NODE_KINDS.get(id(type(node))) != 'Name'
        or (isinstance(node, _NameNode) and node.name.isidentifier())
    ),
    # post_node
    lambda result: (
        isinstance(result, SourceNode)
        and type(result).__module__.startswith('astroid.')
    ),
    # ensure_unchanged
    lambda node, result: (
        _NODE_KINDS.get(id(type(node))) in ('Name', 'Attribute')
        or result is node
    ),
    # ensure_policy_lambda
    lambda node, result: (
        not (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or _NODE_KINDS.get(id(type(result))) == 'Lambda'
    ),
    # ensure_policy_field
    lambda node, result: (
        not (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or (
            _NODE_KINDS.get(id(type(result.parent))) == 'Keyword'
            and isinstance(result.parent, _KeywordNode)
            and (result.parent.arg == node.attrname)
            and (result.parent.value is result)
        )
        or (
            _NODE_KINDS.get(id(type(result.parent))) == 'Tuple'
            and isinstance(result.parent, _TupleNode)
            and any(item is result for item in result.parent.elts)
        )
        or (
            _NODE_KINDS.get(id(type(result.parent))) == 'AnnAssign'
            and isinstance(result.parent, SourceNode)
            and isinstance(result.parent, _ValueNode)
            and result.parent.value is result
            and result.parent.as_string().startswith(f'{node.attrname}:')
        )
    ),
    # ensure_other_attribute
    lambda node, result: (
        _NODE_KINDS.get(id(type(node))) != 'Attribute'
        or (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or result is node
    ),
)


_DEAL_POLICY_COMPAT_04: Final[DealPolicyResolvePolicyMemberCombined] = (
    DealPolicyResolvePolicyMemberCombined(*_DEAL_ARGS_COMPAT_04_COMBINED)
)


# Contract: Before call: (node is an instance of SourceNode; and
#   type(node).__module__ starts with 'astroid.').
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_node)
# Contract: Before call: if node.parent is not identical to None, then
#   node.parent is an instance of SourceNode.
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_parent)
# Contract: Before call: if node.lineno is not identical to None, then
#   node.lineno is at least 0.
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_line)
# Contract: Before call: if node.col_offset is not identical to None, then
#   node.col_offset is at least 0.
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_column)
# Contract: Before call: if node.end_lineno is not identical to None, then
#   node.end_lineno is at least 0.
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_end_line)
# Contract: Before call: if node.end_col_offset is not identical to None, then
#   node.end_col_offset is at least 0.
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_end_column)
# Contract: Before call: if _NODE_KINDS.get(id(type(node))) equals 'Attribute',
#   then (node is an instance of _AttributeNode; and node.attrname is a valid
#   identifier).
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_attribute)
# Contract: Before call: if _NODE_KINDS.get(id(type(node))) equals 'Attribute',
#   then (node is an instance of _AttributeNode; and node.expr is an instance
#   of SourceNode).
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_attr_base)
# Contract: Before call: if _NODE_KINDS.get(id(type(node))) equals 'Name', then
#   (node is an instance of _NameNode; and node.name is a valid identifier).
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_name)
# Contract: On return: (result is an instance of SourceNode; and
#   type(result).__module__ starts with 'astroid.').
@deal.post(_DEAL_POLICY_COMPAT_04.post_node)
# Contract: Input/output relation: (_NODE_KINDS.get(id(type(node))) belongs to
#   ('Name', 'Attribute'); or result is identical to node).
@deal.ensure(_DEAL_POLICY_COMPAT_04.ensure_unchanged)
# Contract: Input/output relation: if (node is an instance of _AttributeNode;
#   and node.expr is an instance of _NameNode; and node.expr.name starts with
#   '_DEAL_POLICY_'), then _NODE_KINDS.get(id(type(result))) equals 'Lambda'.
@deal.ensure(_DEAL_POLICY_COMPAT_04.ensure_policy_lambda)
# Contract: Input/output relation: if (node is an instance of _AttributeNode;
#   and node.expr is an instance of _NameNode; and node.expr.name starts with
#   '_DEAL_POLICY_'), then (_NODE_KINDS.get(id(type(result.parent))) equals
#   'Keyword'; and result.parent is an instance of _KeywordNode; and
#   result.parent.arg equals node.attrname; and result.parent.value is
#   identical to result) or (_NODE_KINDS.get(id(type(result.parent))) equals
#   'Tuple'; and result.parent is an instance of _TupleNode; and for at least
#   one item in result.parent.elts, item is identical to result) or
#   (_NODE_KINDS.get(id(type(result.parent))) equals 'AnnAssign'; and
#   result.parent is an instance of SourceNode; and result.parent is an
#   instance of _ValueNode; and result.parent.value is identical to result; and
#   result.parent.as_string() starts with f'{node.attrname}:').
@deal.ensure(_DEAL_POLICY_COMPAT_04.ensure_policy_field)
# Contract: Input/output relation: if _NODE_KINDS.get(id(type(node))) equals
#   'Attribute', then (node is an instance of _AttributeNode; and node.expr is
#   an instance of _NameNode; and node.expr.name starts with '_DEAL_POLICY_')
#   or result is identical to node.
@deal.ensure(_DEAL_POLICY_COMPAT_04.ensure_other_attribute)
# Contract: Permit only these exception types to escape: ValueError, TypeError,
#   SyntaxError, AttributeError.
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError)
# Contract: Allow only these declared Deal effects: read, import, global.
@deal.has('read', 'import', 'global')
def resolve_policy_member(node: SourceNode) -> SourceNode:
    """Resolve an immutable named policy's field for the actual Deal linter.

    Direct names and unrelated AST nodes retain the upstream resolution.
    Resolve a grouped field in the defining lexical scope, not the caller
    context of a precondition probe. Validate the canonical constructor
    with the structural audit's parser and return the original astroid
    lambda. Missing or ambiguous source definitions fail closed.
    """
    if not (
        _NODE_KINDS.get(id(type(node))) == 'Attribute'
        and isinstance(node, _AttributeNode)
        and _NODE_KINDS.get(id(type(node.expr))) == 'Name'
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ):
        resolved = _UPSTREAM_RESOLVER(node)
        if not isinstance(resolved, SourceNode):
            raise TypeError('Expected the original astroid node')
        return resolved
    _, definitions = node.expr.lookup(node.expr.name)
    if len(definitions) != 1 or not (
        _NODE_KINDS.get(id(type(definitions[0]))) == 'AssignName'
        and isinstance(definitions[0], SourceNode)
    ):
        raise ValueError('Ambiguous Deal policy binding')
    assignment = definitions[0].parent
    if not (
        _NODE_KINDS.get(id(type(assignment))) == 'AnnAssign'
        and isinstance(assignment, SourceNode)
        and isinstance(assignment, _ValueNode)
        and _NODE_KINDS.get(id(type(assignment.value))) == 'Call'
        and isinstance(assignment.value, _CallNode)
    ):
        raise ValueError('Expected an annotated Deal policy constructor')
    parsed = ast.parse(assignment.as_string()).body
    if len(parsed) != 1 or not isinstance(parsed[0], ast.AnnAssign):
        raise ValueError('Invalid Deal policy source assignment')
    # Check a preceding class even for a nonempty constructor. Otherwise
    # an explicit override could evade the zero-argument default policy gate.
    preceding = (
        assignment.parent.body[assignment.parent.body.index(assignment) - 1]
        if isinstance(assignment.parent, _BodyNode)
        and assignment.parent.body.index(assignment) > 0 else None
    )
    declared = (
        ast.parse(preceding.as_string()).body
        if _NODE_KINDS.get(id(type(preceding))) == 'ClassDef'
        and isinstance(preceding, SourceNode) else []
    )
    defaulted = (
        len(declared) == 1 and isinstance(declared[0], ast.ClassDef)
        and any(
            isinstance(field, ast.AnnAssign) and field.value is not None
            for field in declared[0].body
        )
    )
    if defaulted or assignment.value.args or not assignment.value.keywords:
        resolve_record = (
            resolve_default_member if defaulted or not assignment.value.args
            else resolve_tuple_member
        )
        return resolve_record(assignment, node.attrname, parsed[0])
    if node.attrname not in policy_members(parsed[0]):
        raise ValueError('Unresolved Deal policy field')
    for keyword in assignment.value.keywords:
        if (
            isinstance(keyword, _KeywordNode)
            and keyword.arg == node.attrname
            and _NODE_KINDS.get(id(type(keyword.value))) == 'Lambda'
            and isinstance(keyword.value, SourceNode)
        ):
            return keyword.value
    raise ValueError('Missing original Deal policy lambda')

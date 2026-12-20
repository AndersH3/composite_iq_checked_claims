"""Adapt Deal 4.24.6 source resolution and synthetic AST range metadata.

The upstream Deal linter constructs a compilation AST that can retain an
end-column offset earlier than its start-column offset on Python 3.12/3.13.
Only invalid location metadata is repaired. Resolve immutable policy fields to
their exact lambda nodes; all native mathematical/effect rules still run.
Requesting researcher: Anders Hellström. AI-assisted implementation.
"""

from collections.abc import Callable, Mapping
from typing import Final, Protocol, cast, runtime_checkable
import ast
from importlib import import_module
from types import CodeType

import deal
from deal.linter._contract import Category, Contract

from verification.check_contract_coverage import policy_members


# Typed predicates for compile_fixed_locations; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
_CHECK_COMPILE_FIXED_LOCATIONS_PRE_01: Final[
    Callable[[object], bool | str]
] = lambda contract: isinstance(contract, Contract)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_CHECK_COMPILE_FIXED_LOCATIONS_PRE_02: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.category), Category)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_03: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.args), tuple)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_04: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.kwargs), tuple)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_05: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.context), dict)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_06: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(
    cast(object, contract.func_args), ast.arguments,
)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_07: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.line), int)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_08: Final[
    Callable[[Contract], bool | str]
] = (lambda contract: contract.line >= 0)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_09: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.module), ast.Module)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_10: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.module.body), list)

_CHECK_COMPILE_FIXED_LOCATIONS_PRE_11: Final[
    Callable[[Contract], bool | str]
] = lambda contract: bool(contract.module.body)

# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_COMPILE_FIXED_LOCATIONS_POST_12: Final[
    Callable[[object], bool | str]
] = lambda result: isinstance(result, CodeType)

_CHECK_COMPILE_FIXED_LOCATIONS_POST_13: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_filename == '<ast>')

_CHECK_COMPILE_FIXED_LOCATIONS_POST_14: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_name == '<module>')

_CHECK_COMPILE_FIXED_LOCATIONS_POST_15: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_argcount == 0)

_CHECK_COMPILE_FIXED_LOCATIONS_POST_16: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_posonlyargcount == 0)

_CHECK_COMPILE_FIXED_LOCATIONS_POST_17: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_kwonlyargcount == 0)

_CHECK_COMPILE_FIXED_LOCATIONS_POST_18: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_nlocals == 0)

_CHECK_COMPILE_FIXED_LOCATIONS_POST_19: Final[
    Callable[[CodeType], bool | str]
] = lambda result: bool(result.co_code)


@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_01)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_02)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_03)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_04)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_05)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_06)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_07)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_08)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_09)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_10)
@deal.pre(_CHECK_COMPILE_FIXED_LOCATIONS_PRE_11)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_12)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_13)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_14)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_15)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_16)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_17)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_18)
@deal.post(_CHECK_COMPILE_FIXED_LOCATIONS_POST_19)
@deal.raises(SyntaxError, ValueError, TypeError)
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
            setattr(node, 'end_lineno', start_line)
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
                setattr(node, 'end_col_offset', start_col)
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


@runtime_checkable
class _KeywordNode(Protocol):

    """A constructor keyword retains its exact name and value expression."""

    arg: str | None
    value: object


# Widen the dynamic module namespace to objects, and verify the nominal
# node classes before using them. No type-ignore or unchecked narrowing
# of an arbitrary AST expression is needed.
_NODE_TYPES: Final[Mapping[str, object]] = cast(
    Mapping[str, object], vars(import_module('astroid.nodes')),
)
if not all(
    isinstance(_NODE_TYPES.get(name), type)
    for name in ('Attribute', 'Name', 'AssignName', 'AnnAssign',
                 'Call', 'Keyword', 'Lambda')
):
    raise TypeError('Expected pinned astroid source node classes')

# The pinned private hook already resolves a direct named lambda into its
# definition. The original implementation handles every non-policy node.
_raw_resolver: object = cast(object, getattr(Contract, '_resolve_name'))
if not callable(_raw_resolver):
    raise TypeError('Expected the pinned Deal source resolver')
_UPSTREAM_RESOLVER: Final[Callable[[SourceNode], object]] = cast(
    Callable[[SourceNode], object], _raw_resolver,
)

_RESOLVE_PRE_NODE: Final[Callable[[object], bool | str]] = (
    lambda node: isinstance(node, SourceNode)
    and type(node).__module__.startswith('astroid.')
)
_RESOLVE_PRE_PARENT: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: node.parent is None
    or isinstance(node.parent, SourceNode)
)
_RESOLVE_PRE_LINE: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: node.lineno is None or node.lineno >= 0
)
_RESOLVE_PRE_COLUMN: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: node.col_offset is None or node.col_offset >= 0
)
_RESOLVE_PRE_END_LINE: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: node.end_lineno is None or node.end_lineno >= 0
)
_RESOLVE_PRE_END_COLUMN: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: node.end_col_offset is None or node.end_col_offset >= 0
)
_RESOLVE_PRE_ATTRIBUTE: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: type(node) is not _NODE_TYPES['Attribute']
    or isinstance(node, _AttributeNode) and node.attrname.isidentifier()
)
_RESOLVE_PRE_ATTR_BASE: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: type(node) is not _NODE_TYPES['Attribute']
    or isinstance(node, _AttributeNode) and isinstance(node.expr, SourceNode)
)
_RESOLVE_PRE_NAME: Final[Callable[[SourceNode], bool | str]] = (
    lambda node: type(node) is not _NODE_TYPES['Name']
    or isinstance(node, _NameNode) and node.name.isidentifier()
)
_RESOLVE_POST_NODE: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, SourceNode)
    and type(result).__module__.startswith('astroid.')
)
_RESOLVE_ENSURE_UNCHANGED: Final[
    Callable[[SourceNode, SourceNode], bool | str]
] = (
    lambda node, result: type(node) in (
        _NODE_TYPES['Name'], _NODE_TYPES['Attribute'],
    ) or result is node
)
_RESOLVE_ENSURE_POLICY_LAMBDA: Final[
    Callable[[SourceNode, SourceNode], bool | str]
] = (
    lambda node, result: not (
        isinstance(node, _AttributeNode)
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ) or type(result) is _NODE_TYPES['Lambda']
)
_RESOLVE_ENSURE_POLICY_FIELD: Final[
    Callable[[SourceNode, SourceNode], bool | str]
] = (
    lambda node, result: not (
        isinstance(node, _AttributeNode)
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ) or (
        type(result.parent) is _NODE_TYPES['Keyword']
        and isinstance(result.parent, _KeywordNode)
        and result.parent.arg == node.attrname
        and result.parent.value is result
    )
)
_RESOLVE_ENSURE_OTHER_ATTRIBUTE: Final[
    Callable[[SourceNode, SourceNode], bool | str]
] = (
    lambda node, result: type(node) is not _NODE_TYPES['Attribute']
    or (
        isinstance(node, _AttributeNode)
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ) or result is node
)


@deal.pre(_RESOLVE_PRE_NODE)
@deal.pre(_RESOLVE_PRE_PARENT)
@deal.pre(_RESOLVE_PRE_LINE)
@deal.pre(_RESOLVE_PRE_COLUMN)
@deal.pre(_RESOLVE_PRE_END_LINE)
@deal.pre(_RESOLVE_PRE_END_COLUMN)
@deal.pre(_RESOLVE_PRE_ATTRIBUTE)
@deal.pre(_RESOLVE_PRE_ATTR_BASE)
@deal.pre(_RESOLVE_PRE_NAME)
@deal.post(_RESOLVE_POST_NODE)
@deal.ensure(_RESOLVE_ENSURE_UNCHANGED)
@deal.ensure(_RESOLVE_ENSURE_POLICY_LAMBDA)
@deal.ensure(_RESOLVE_ENSURE_POLICY_FIELD)
@deal.ensure(_RESOLVE_ENSURE_OTHER_ATTRIBUTE)
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError)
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
        type(node) is _NODE_TYPES['Attribute']
        and isinstance(node, _AttributeNode)
        and type(node.expr) is _NODE_TYPES['Name']
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ):
        resolved = _UPSTREAM_RESOLVER(node)
        if not isinstance(resolved, SourceNode):
            raise TypeError('Expected the original astroid node')
        return resolved
    _, definitions = node.expr.lookup(node.expr.name)
    if len(definitions) != 1 or not (
        type(definitions[0]) is _NODE_TYPES['AssignName']
        and isinstance(definitions[0], SourceNode)
    ):
        raise ValueError('Ambiguous Deal policy binding')
    assignment = definitions[0].parent
    if not (
        type(assignment) is _NODE_TYPES['AnnAssign']
        and isinstance(assignment, SourceNode)
        and isinstance(assignment, _ValueNode)
        and type(assignment.value) is _NODE_TYPES['Call']
        and isinstance(assignment.value, _CallNode)
    ):
        raise ValueError('Expected an annotated Deal policy constructor')
    parsed = ast.parse(assignment.as_string()).body
    if len(parsed) != 1 or not isinstance(parsed[0], ast.AnnAssign):
        raise ValueError('Invalid Deal policy source assignment')
    if node.attrname not in policy_members(parsed[0]):
        raise ValueError('Unresolved Deal policy field')
    for keyword in assignment.value.keywords:
        if (
            isinstance(keyword, _KeywordNode)
            and keyword.arg == node.attrname
            and type(keyword.value) is _NODE_TYPES['Lambda']
            and isinstance(keyword.value, SourceNode)
        ):
            return keyword.value
    raise ValueError('Missing original Deal policy lambda')

"""Adapt Deal 4.24.6 source resolution and synthetic AST range metadata.

The upstream Deal linter constructs a compilation AST that can retain an
end-column offset earlier than its start-column offset on Python 3.12/3.13.
Only invalid location metadata is repaired. Resolve immutable policy fields to
their exact lambda nodes; all native mathematical/effect rules still run.
Requesting researcher: Anders Hellström. AI-assisted implementation.
"""

from dataclasses import dataclass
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
@dataclass(frozen=True, slots=True)
class DealPolicyCompileFixedLocations1:
    """Typed immutable validators for compile fixed locations."""

    pre_01: Callable[[object], bool | str]
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    pre_02: Callable[[Contract], bool | str]
    pre_03: Callable[[Contract], bool | str]
    pre_04: Callable[[Contract], bool | str]
    pre_05: Callable[[Contract], bool | str]
    pre_06: Callable[[Contract], bool | str]
    pre_07: Callable[[Contract], bool | str]


_DEAL_POLICY_COMPAT_01: Final[DealPolicyCompileFixedLocations1] = (
    DealPolicyCompileFixedLocations1(
        pre_01=(lambda contract: isinstance(contract, Contract)),
        pre_02=(
            lambda contract: isinstance(
                cast(object, contract.category), Category,
            )
        ),
        pre_03=(
            lambda contract: isinstance(
                cast(object, contract.args), tuple,
            )
        ),
        pre_04=(
            lambda contract: isinstance(
                cast(object, contract.kwargs), tuple,
            )
        ),
        pre_05=(
            lambda contract: isinstance(
                cast(object, contract.context), dict,
            )
        ),
        pre_06=(
            lambda contract: isinstance(
                cast(object, contract.func_args), ast.arguments,
            )
        ),
        pre_07=(
            lambda contract: isinstance(cast(object, contract.line), int)
        ),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyCompileFixedLocations2:
    """Typed immutable validators for compile fixed locations."""

    pre_08: Callable[[Contract], bool | str]
    pre_09: Callable[[Contract], bool | str]
    pre_10: Callable[[Contract], bool | str]
    pre_11: Callable[[Contract], bool | str]
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    post_12: Callable[[object], bool | str]
    post_13: Callable[[CodeType], bool | str]
    post_14: Callable[[CodeType], bool | str]


_DEAL_POLICY_COMPAT_02: Final[DealPolicyCompileFixedLocations2] = (
    DealPolicyCompileFixedLocations2(
        pre_08=(lambda contract: contract.line >= 0),
        pre_09=(
            lambda contract: isinstance(
                cast(object, contract.module), ast.Module,
            )
        ),
        pre_10=(
            lambda contract: isinstance(
                cast(object, contract.module.body), list,
            )
        ),
        pre_11=(lambda contract: bool(contract.module.body)),
        post_12=(lambda result: isinstance(result, CodeType)),
        post_13=(lambda result: result.co_filename == '<ast>'),
        post_14=(lambda result: result.co_name == '<module>'),
    )
)


@dataclass(frozen=True, slots=True)
class DealPolicyCompileFixedLocations3:
    """Typed immutable validators for compile fixed locations."""

    post_15: Callable[[CodeType], bool | str]
    post_16: Callable[[CodeType], bool | str]
    post_17: Callable[[CodeType], bool | str]
    post_18: Callable[[CodeType], bool | str]
    post_19: Callable[[CodeType], bool | str]


_DEAL_POLICY_COMPAT_03: Final[DealPolicyCompileFixedLocations3] = (
    DealPolicyCompileFixedLocations3(
        post_15=(lambda result: result.co_argcount == 0),
        post_16=(lambda result: result.co_posonlyargcount == 0),
        post_17=(lambda result: result.co_kwonlyargcount == 0),
        post_18=(lambda result: result.co_nlocals == 0),
        post_19=(lambda result: bool(result.co_code)),
    )
)


@deal.pre(_DEAL_POLICY_COMPAT_01.pre_01)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_02)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_03)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_04)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_05)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_06)
@deal.pre(_DEAL_POLICY_COMPAT_01.pre_07)
@deal.pre(_DEAL_POLICY_COMPAT_02.pre_08)
@deal.pre(_DEAL_POLICY_COMPAT_02.pre_09)
@deal.pre(_DEAL_POLICY_COMPAT_02.pre_10)
@deal.pre(_DEAL_POLICY_COMPAT_02.pre_11)
@deal.post(_DEAL_POLICY_COMPAT_02.post_12)
@deal.post(_DEAL_POLICY_COMPAT_02.post_13)
@deal.post(_DEAL_POLICY_COMPAT_02.post_14)
@deal.post(_DEAL_POLICY_COMPAT_03.post_15)
@deal.post(_DEAL_POLICY_COMPAT_03.post_16)
@deal.post(_DEAL_POLICY_COMPAT_03.post_17)
@deal.post(_DEAL_POLICY_COMPAT_03.post_18)
@deal.post(_DEAL_POLICY_COMPAT_03.post_19)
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


# The dynamic module namespace contains unrelated objects. Select exactly
# the seven nominal classes required by the resolver and validate every
# value before exposing the read-only, class-typed registry. This ensures
# exact class identity checks are meaningful to strict type checkers.
_NODE_CLASS_NAMES = (
    'Attribute', 'Name', 'AssignName', 'AnnAssign',
    'Call', 'Keyword', 'Lambda',
)
_raw_node_namespace: Mapping[str, object] = cast(
    Mapping[str, object], vars(import_module('astroid.nodes')),
)
_selected_node_types = {
    name: _raw_node_namespace.get(name) for name in _NODE_CLASS_NAMES
}
if not all(isinstance(value, type) for value in _selected_node_types.values()):
    raise TypeError('Expected pinned astroid source node classes')
_NODE_TYPES: Final[Mapping[str, type[object]]] = cast(
    Mapping[str, type[object]], _selected_node_types,
)

# The pinned private hook already resolves a direct named lambda into its
# definition. The original implementation handles every non-policy node.
_raw_resolver: object = cast(object, getattr(Contract, '_resolve_name'))
if not callable(_raw_resolver):
    raise TypeError('Expected the pinned Deal source resolver')
_UPSTREAM_RESOLVER: Final[Callable[[SourceNode], object]] = cast(
    Callable[[SourceNode], object], _raw_resolver,
)


@dataclass(frozen=True, slots=True)
class DealPolicyResolve4:
    """Typed immutable validators for resolve."""

    pre_node: Callable[[object], bool | str]
    pre_parent: Callable[[SourceNode], bool | str]
    pre_line: Callable[[SourceNode], bool | str]
    pre_column: Callable[[SourceNode], bool | str]
    pre_end_line: Callable[[SourceNode], bool | str]
    pre_end_column: Callable[[SourceNode], bool | str]
    pre_attribute: Callable[[SourceNode], bool | str]


_DEAL_POLICY_COMPAT_04: Final[DealPolicyResolve4] = DealPolicyResolve4(
    pre_node=(
        lambda node: isinstance(node, SourceNode)
        and type(node).__module__.startswith('astroid.')
    ),
    pre_parent=(
        lambda node: node.parent is None
        or isinstance(node.parent, SourceNode)
    ),
    pre_line=(lambda node: node.lineno is None or node.lineno >= 0),
    pre_column=(
        lambda node: node.col_offset is None or node.col_offset >= 0
    ),
    pre_end_line=(
        lambda node: node.end_lineno is None or node.end_lineno >= 0
    ),
    pre_end_column=(
        lambda node: node.end_col_offset is None
        or node.end_col_offset >= 0
    ),
    pre_attribute=(
        lambda node: type(node) is not _NODE_TYPES['Attribute']
        or (
            isinstance(node, _AttributeNode)
            and node.attrname.isidentifier()
        )
    ),
)


@dataclass(frozen=True, slots=True)
class DealPolicyResolve5:
    """Typed immutable validators for resolve."""

    pre_attr_base: Callable[[SourceNode], bool | str]
    pre_name: Callable[[SourceNode], bool | str]
    post_node: Callable[[object], bool | str]
    ensure_unchanged: Callable[[SourceNode, SourceNode], bool | str]
    ensure_policy_lambda: Callable[[SourceNode, SourceNode], bool | str]
    ensure_policy_field: Callable[[SourceNode, SourceNode], bool | str]
    ensure_other_attribute: Callable[[SourceNode, SourceNode], bool | str]


_DEAL_POLICY_COMPAT_05: Final[DealPolicyResolve5] = DealPolicyResolve5(
    pre_attr_base=(
        lambda node: type(node) is not _NODE_TYPES['Attribute']
        or (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, SourceNode)
        )
    ),
    pre_name=(
        lambda node: type(node) is not _NODE_TYPES['Name']
        or (isinstance(node, _NameNode) and node.name.isidentifier())
    ),
    post_node=(
        lambda result: isinstance(result, SourceNode)
        and type(result).__module__.startswith('astroid.')
    ),
    ensure_unchanged=(
        lambda node, result: type(node)
        in (_NODE_TYPES['Name'], _NODE_TYPES['Attribute'])
        or result is node
    ),
    ensure_policy_lambda=(
        lambda node, result: not (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or type(result) is _NODE_TYPES['Lambda']
    ),
    ensure_policy_field=(
        lambda node, result: not (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or (
            type(result.parent) is _NODE_TYPES['Keyword']
            and isinstance(result.parent, _KeywordNode)
            and (result.parent.arg == node.attrname)
            and (result.parent.value is result)
        )
    ),
    ensure_other_attribute=(
        lambda node, result: type(node) is not _NODE_TYPES['Attribute']
        or (
            isinstance(node, _AttributeNode)
            and isinstance(node.expr, _NameNode)
            and node.expr.name.startswith('_DEAL_POLICY_')
        )
        or result is node
    ),
)


@deal.pre(_DEAL_POLICY_COMPAT_04.pre_node)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_parent)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_line)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_column)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_end_line)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_end_column)
@deal.pre(_DEAL_POLICY_COMPAT_04.pre_attribute)
@deal.pre(_DEAL_POLICY_COMPAT_05.pre_attr_base)
@deal.pre(_DEAL_POLICY_COMPAT_05.pre_name)
@deal.post(_DEAL_POLICY_COMPAT_05.post_node)
@deal.ensure(_DEAL_POLICY_COMPAT_05.ensure_unchanged)
@deal.ensure(_DEAL_POLICY_COMPAT_05.ensure_policy_lambda)
@deal.ensure(_DEAL_POLICY_COMPAT_05.ensure_policy_field)
@deal.ensure(_DEAL_POLICY_COMPAT_05.ensure_other_attribute)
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

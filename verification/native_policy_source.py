"""Resolve the exact native Astroid node of a repository-owned Deal policy.

Preserve the owning module's source, declaration order, and original
predicate. Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import ast
from collections.abc import Callable, Mapping
from importlib import import_module
from types import MappingProxyType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable

import deal

from verification.imported_policy_ast import ImportedPolicy, imported_policy

__all__ = [
    'SourceNode',
    '_AttributeNode',
    '_NameNode',
    '_ValueNode',
    '_CallNode',
    '_BodyNode',
    '_TupleNode',
    '_KeywordNode',
    '_NODE_KINDS',
    'imported_source_for',
    'native_policy_reference',
]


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
    'Attribute',
    'Name',
    'AssignName',
    'AnnAssign',
    'Call',
    'Keyword',
    'Lambda',
    'Tuple',
    'ClassDef',
    'ImportFrom',
    'Expr',
)
_raw_node_namespace: Mapping[str, object] = cast(
    Mapping[str, object],
    vars(import_module('astroid.nodes')),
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

type _SourceResult = ImportedPolicy | None
type _SourceCheck = Callable[[_SourceResult], bool]
type _SourceRelation = Callable[[object, _SourceResult], bool]


class DealPolicyNativeImport(NamedTuple):
    """Prove the defining source is an owned, exact, immutable binding."""

    input_kind: Callable[[object], bool]
    outcome: _SourceCheck
    source: _SourceCheck
    module: _SourceCheck
    policy: _SourceCheck
    tree: _SourceCheck
    binding_index: _SourceCheck
    fields: _SourceCheck
    field_names: _SourceCheck
    field_nodes: _SourceCheck
    source_member: _SourceRelation
    source_name: _SourceRelation
    no_ast: _SourceRelation


_DEAL_ARGS_NATIVE_IMPORT: Final[
    tuple[
        Callable[[object], bool],
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceCheck,
        _SourceRelation,
        _SourceRelation,
        _SourceRelation,
    ]
] = (
    # input_kind
    (lambda node: isinstance(node, (ast.AST, SourceNode))),
    # outcome
    (
        lambda result: (
            result is None or isinstance(cast(object, result), ImportedPolicy)
        )
    ),
    # source
    (lambda result: result is None or bool(result.source)),
    # module
    (lambda result: result is None or bool(result.module)),
    # policy
    (lambda result: result is None or result.name.startswith('_DEAL_POLICY_')),
    # tree
    (
        lambda result: (
            result is None or isinstance(cast(object, result.tree), ast.Module)
        )
    ),
    # binding_index
    (
        lambda result: (
            result is None or 0 <= result.position < len(result.tree.body)
        )
    ),
    # fields
    (lambda result: result is None or bool(result.members)),
    # field_names
    (
        lambda result: (
            result is None or all(n.isidentifier() for n in result.members)
        )
    ),
    # field_nodes
    (
        lambda result: (
            result is None
            or all(
                isinstance(cast(object, n), ast.Lambda)
                for n in result.members.values()
            )
        )
    ),
    # source_member
    (
        lambda node, result: (
            result is None
            or (
                isinstance(node, _AttributeNode)
                and node.attrname in result.members
            )
        )
    ),
    # source_name
    (
        lambda node, result: (
            result is None
            or (
                isinstance(node, _AttributeNode)
                and isinstance(node.expr, _NameNode)
                and (node.expr.name == result.name)
            )
        )
    ),
    # no_ast
    (lambda node, result: not isinstance(node, ast.AST) or result is None),
)


_DEAL_POLICY_NATIVE_IMPORT: Final[DealPolicyNativeImport] = (
    DealPolicyNativeImport(*_DEAL_ARGS_NATIVE_IMPORT)
)


# Contract: Accept only a native AST or a pinned source node.
@deal.pre(_DEAL_POLICY_NATIVE_IMPORT.input_kind)
# Contract: The optional source is a defined imported policy record.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.outcome)
# Contract: A resolved record retains its complete defining source.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.source)
# Contract: A resolved record identifies its owner module.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.module)
# Contract: Only the named immutable Deal policy convention is supported.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.policy)
# Contract: The source is represented by a parsed Python module.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.tree)
# Contract: The binding index lies within that original module.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.binding_index)
# Contract: A resolved record contains its original predicates.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.fields)
# Contract: Every predicate field has a valid Python identifier.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.field_names)
# Contract: All resolved predicates are original lambda AST nodes.
@deal.post(_DEAL_POLICY_NATIVE_IMPORT.field_nodes)
# Contract: The requested member exists in the resolved original record.
@deal.ensure(_DEAL_POLICY_NATIVE_IMPORT.source_member)
# Contract: The original policy name matches the consumer reference.
@deal.ensure(_DEAL_POLICY_NATIVE_IMPORT.source_name)
# Contract: Do not reinterpret ordinary stdlib AST validators.
@deal.ensure(_DEAL_POLICY_NATIVE_IMPORT.no_ast)
# Contract: Preserve invalid, missing, or unreadable source failures.
@deal.raises(ValueError, TypeError, OSError, SyntaxError, AttributeError)
# Contract: Only owned source reads and lookup imports are permitted.
@deal.has('read', 'import', 'global')
def imported_source_for(node: object) -> _SourceResult:
    """Resolve a native attribute lookup to its explicitly owned source."""
    if not (
        _NODE_KINDS.get(id(type(node))) == 'Attribute'
        and isinstance(node, _AttributeNode)
        and isinstance(node.expr, _NameNode)
        and node.expr.name.startswith('_DEAL_POLICY_')
    ):
        return None
    _, definitions = node.expr.lookup(node.expr.name)
    if len(definitions) != 1:
        raise ValueError('Ambiguous Deal policy binding')
    definition = definitions[0]
    if _NODE_KINDS.get(id(type(definition))) != 'ImportFrom':
        return None
    if not isinstance(definition, SourceNode):
        raise TypeError('Expected native import source')
    statements = ast.parse(definition.as_string()).body
    if len(statements) != 1 or not isinstance(statements[0], ast.ImportFrom):
        raise ValueError('Expected an original from-import statement')
    source = imported_policy(statements[0], node.expr.name)
    if node.attrname not in source.members:
        raise ValueError('Unresolved imported Deal policy field')
    return source


type _ReferenceInput = Callable[[ImportedPolicy, str], bool]
type _ReferenceResult = Callable[[SourceNode], bool]
type _ReferenceRelation = Callable[[ImportedPolicy, str, SourceNode], bool]


class DealPolicyNativeReference(NamedTuple):
    """Retain a real native reference in the exact owner lexical scope."""

    source: Callable[[object, str], bool]
    name: _ReferenceInput
    attribute: _ReferenceInput
    known: _ReferenceInput
    source_text: _ReferenceInput
    position: _ReferenceInput
    result: Callable[[object], bool]
    kind: _ReferenceResult
    line: _ReferenceResult
    column: _ReferenceResult
    parent: _ReferenceResult
    text: _ReferenceRelation
    end: _ReferenceResult


_DEAL_ARGS_NATIVE_REFERENCE: Final[
    tuple[
        Callable[[object, str], bool],
        _ReferenceInput,
        _ReferenceInput,
        _ReferenceInput,
        _ReferenceInput,
        _ReferenceInput,
        Callable[[object], bool],
        _ReferenceResult,
        _ReferenceResult,
        _ReferenceResult,
        _ReferenceResult,
        _ReferenceRelation,
        _ReferenceResult,
    ]
] = (
    # source
    (lambda source, member: isinstance(source, ImportedPolicy)),
    # name
    (lambda source, member: source.name.isidentifier()),
    # attribute
    (lambda source, member: member.isidentifier()),
    # known
    (lambda source, member: member in source.members),
    # source_text
    (lambda source, member: bool(source.source)),
    # position
    (lambda source, member: 0 <= source.position < len(source.tree.body)),
    # result
    (lambda result: isinstance(result, SourceNode)),
    # kind
    (lambda result: _NODE_KINDS.get(id(type(result))) == 'Attribute'),
    # line
    (lambda result: result.lineno is not None and result.lineno > 0),
    # column
    (lambda result: result.col_offset == 0),
    # parent
    (lambda result: _NODE_KINDS.get(id(type(result.parent))) == 'Expr'),
    # text
    (
        lambda source, member, result: (
            result.as_string() == f'{source.name}.{member}'
        )
    ),
    # end
    (lambda result: result.end_lineno == result.lineno),
)


_DEAL_POLICY_NATIVE_REFERENCE: Final[DealPolicyNativeReference] = (
    DealPolicyNativeReference(*_DEAL_ARGS_NATIVE_REFERENCE)
)


# Contract: The source must be an audited immutable policy record.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.source)
# Contract: The policy name is a valid identifier.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.name)
# Contract: The field name is a valid identifier.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.attribute)
# Contract: The requested field must occur in the exact source binding.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.known)
# Contract: Parse the complete nonempty source, not a substitute predicate.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.source_text)
# Contract: The original definition position is valid.
@deal.pre(_DEAL_POLICY_NATIVE_REFERENCE.position)
# Contract: Return a pinned native source node.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.result)
# Contract: The native reference must be an attribute.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.kind)
# Contract: The reference has a valid source line.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.line)
# Contract: The reference starts at its module-level column.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.column)
# Contract: The reference is contained in an expression statement.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.parent)
# Contract: The only appended expression is the exact policy field name.
@deal.ensure(_DEAL_POLICY_NATIVE_REFERENCE.text)
# Contract: The reference expression spans one line.
@deal.post(_DEAL_POLICY_NATIVE_REFERENCE.end)
# Contract: Preserve parser and reference shape errors.
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError)
# Contract: Allow the pinned parser import and its internal cache.
@deal.has('import', 'global')
def native_policy_reference(source: ImportedPolicy, member: str) -> SourceNode:
    """Create a lookup expression after the unchanged defining source."""
    parser: object = cast(object, import_module('astroid').parse)
    if not callable(parser):
        raise TypeError('Expected pinned native source parser')
    parse = cast(Callable[[str], object], parser)
    module = parse(f'{source.source}\n{source.name}.{member}\n')
    if not isinstance(module, _BodyNode) or not module.body:
        raise TypeError('Expected parsed defining module')
    statement = module.body[-1]
    if not isinstance(statement, _ValueNode):
        raise TypeError('Expected native reference expression')
    if not isinstance(statement.value, SourceNode):
        raise TypeError('Expected native policy reference')
    return statement.value

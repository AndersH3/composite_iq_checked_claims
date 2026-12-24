"""Resolve explicitly owned immutable Deal records from their defining source.

Only named, repository-owned modules may supply imported policies. Parse their
actual source rather than importing or evaluating it; retain the original
lambda nodes and the exact defining tree for the native Deal linter.
Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple, cast

import deal

from verification.contract_ast import is_contract
from verification.default_policy_ast import default_policy_members
from verification.policy_record_ast import policy_members, tuple_policy_members

_ROOT = Path(__file__).resolve().parents[1]
# Explicit ownership prevents accidentally resolving a same-named installed
# package or following an arbitrary import from a disposable negative fixture.
_POLICY_MODULES: Final = {
    'test_contract_coverage': 'tests/test_contract_coverage.py',
    'test_numeric_contracts': 'tests/test_numeric_contracts.py',
    'test_static_lint_contracts': 'tests/test_static_lint_contracts.py',
    'test_dask_block_scale': 'tests/test_dask_block_scale.py',
    'test_dask_cli': 'tests/test_dask_cli.py',
    'test_dask_report_moments': 'tests/test_dask_report_moments.py',
    'test_dask_report_events': 'tests/test_dask_report_events.py',
    'test_dask_simulations': 'tests/test_dask_simulations.py',
    'library.python.towers_analytic': 'library/python/towers_analytic.py',
    'library.python.towers_row_schema': 'library/python/towers_row_schema.py',
    # Explicit owners of the original, shared simulation graph predicates.
    'reporting.simulation_arguments': 'reporting/simulation_arguments.py',
    'library.python.statistics_events': 'library/python/statistics_events.py',
    'dask_reference_fixture': 'tests/dask_reference_fixture.py',
    'reporting.simulation_hoeflin_array': (
        'reporting/simulation_hoeflin_array.py'
    ),
    'reporting.simulation_sequential_array': (
        'reporting/simulation_sequential_array.py'
    ),
    'reporting.simulation_towers_array': (
        'reporting/simulation_towers_array.py'
    ),
}


class ImportedPolicy(NamedTuple):
    """The source, declaration location and original immutable field nodes."""

    module: str
    name: str
    source: str
    tree: ast.Module
    position: int
    members: dict[str, ast.Lambda]


type _MembersInput = Callable[[ast.Module, int], bool]
type _MembersOutput = Callable[[dict[str, ast.Lambda]], bool]
type _MembersRelation = Callable[
    [ast.Module, int, dict[str, ast.Lambda]],
    bool,
]


class DealPolicyMembersAt(NamedTuple):
    """Validate the selected binding and preserve its original field nodes."""

    tree: Callable[[object, int], bool]
    index_type: Callable[[ast.Module, object], bool]
    in_range: _MembersInput
    mapping: Callable[[object], bool]
    nonempty: _MembersOutput
    names: _MembersOutput
    public_fields: _MembersOutput
    lambdas: _MembersOutput
    distinct_nodes: _MembersOutput
    binding: _MembersRelation
    original_nodes: _MembersRelation
    before_binding: _MembersRelation
    preceding: _MembersRelation


_DEAL_ARGS_MEMBERS_AT: Final[
    tuple[
        Callable[[object, int], bool],
        Callable[[ast.Module, object], bool],
        _MembersInput,
        Callable[[object], bool],
        _MembersOutput,
        _MembersOutput,
        _MembersOutput,
        _MembersOutput,
        _MembersOutput,
        _MembersRelation,
        _MembersRelation,
        _MembersRelation,
        _MembersRelation,
    ]
] = (
    # tree
    (lambda tree, index: isinstance(tree, ast.Module)),
    # index_type
    (lambda tree, index: isinstance(index, int)),
    # in_range
    (lambda tree, index: 0 <= index < len(tree.body)),
    # mapping
    (lambda result: isinstance(result, dict)),
    # nonempty
    (lambda result: len(result) > 0),
    # names
    (lambda result: all(n.isidentifier() for n in result)),
    # public_fields
    (lambda result: all(not n.startswith('_') for n in result)),
    # lambdas
    (
        lambda result: all(
            isinstance(cast(object, node), ast.Lambda)
            for node in result.values()
        )
    ),
    # distinct_nodes
    (
        lambda result: (
            len({id(node) for node in result.values()}) == len(result)
        )
    ),
    # binding
    (lambda tree, index, result: isinstance(tree.body[index], ast.AnnAssign)),
    # original_nodes
    (
        lambda tree, index, result: all(
            any(node is original for original in ast.walk(tree))
            for node in result.values()
        )
    ),
    # before_binding
    (
        lambda tree, index, result: all(
            node.lineno
            <= (tree.body[index].end_lineno or tree.body[index].lineno)
            for node in result.values()
        )
    ),
    # preceding
    (lambda tree, index, result: index > 0),
)


_DEAL_POLICY_MEMBERS_AT: Final[DealPolicyMembersAt] = DealPolicyMembersAt(
    *_DEAL_ARGS_MEMBERS_AT,
)


# Contract: The analyzed owner is a parsed Python module.
@deal.pre(_DEAL_POLICY_MEMBERS_AT.tree)
# Contract: The declaration position is an integer index.
@deal.pre(_DEAL_POLICY_MEMBERS_AT.index_type)
# Contract: The declaration is inside the top-level statement inventory.
@deal.pre(_DEAL_POLICY_MEMBERS_AT.in_range)
# Contract: Return an ordered dictionary of exact validator expressions.
@deal.post(_DEAL_POLICY_MEMBERS_AT.mapping)
# Contract: Every accepted policy has at least one field.
@deal.post(_DEAL_POLICY_MEMBERS_AT.nonempty)
# Contract: Every field name is a valid Python identifier.
@deal.post(_DEAL_POLICY_MEMBERS_AT.names)
# Contract: Validator fields have public, explicitly named identities.
@deal.post(_DEAL_POLICY_MEMBERS_AT.public_fields)
# Contract: All returned field values are original lambda expressions.
@deal.post(_DEAL_POLICY_MEMBERS_AT.lambdas)
# Contract: Different fields have independently represented syntax nodes.
@deal.post(_DEAL_POLICY_MEMBERS_AT.distinct_nodes)
# Contract: The selected declaration is an annotated immutable binding.
@deal.ensure(_DEAL_POLICY_MEMBERS_AT.binding)
# Contract: Every returned validator belongs to the actual parsed owner.
@deal.ensure(_DEAL_POLICY_MEMBERS_AT.original_nodes)
# Contract: Fields are defined at or before their policy construction.
@deal.ensure(_DEAL_POLICY_MEMBERS_AT.before_binding)
# Contract: A policy declaration has a preceding source declaration.
@deal.ensure(_DEAL_POLICY_MEMBERS_AT.preceding)
# Contract: Reject invalid policy syntax through the existing audit errors.
@deal.raises(ValueError, TypeError)
# Contract: Source inspection does not execute the inspected module.
@deal.has('import')
def policy_members_at(tree: ast.Module, index: int) -> dict[str, ast.Lambda]:
    """Resolve the existing default, keyword or positional policy forms."""
    binding = tree.body[index]
    if index < 1 or not isinstance(binding, ast.AnnAssign):
        raise ValueError('Expected a preceding immutable Deal policy record')
    preceding = tree.body[index - 1]
    call = binding.value
    if not isinstance(call, ast.Call):
        raise ValueError('Expected an immutable Deal policy constructor')
    # Preserve the existing rejection of overrides of defaulted policies.
    defaulted = (
        isinstance(preceding, ast.ClassDef)
        and isinstance(call.func, ast.Name)
        and call.func.id == preceding.name
        and any(
            isinstance(field, ast.AnnAssign) and field.value is not None
            for field in preceding.body
        )
    )
    if defaulted or (not call.args and not call.keywords):
        return default_policy_members(preceding, binding)
    if call.args:
        if index < 2:
            raise ValueError('Missing typed policy arguments')
        return tuple_policy_members(tree.body[index - 2], preceding, binding)
    return policy_members(binding)


type _ImportOutput = Callable[[ImportedPolicy], bool]
type _ImportRelation = Callable[[ast.ImportFrom, str, ImportedPolicy], bool]


class DealPolicyImportedSource(NamedTuple):
    """Bind a source import to its repository-owned immutable declaration."""

    statement: Callable[[object, str], bool]
    name: Callable[[ast.ImportFrom, object], bool]
    output: Callable[[object], bool]
    authorized: _ImportOutput
    predicate_name: _ImportOutput
    source: _ImportOutput
    tree: _ImportOutput
    declaration: _ImportOutput
    fields: _ImportOutput
    original_module: _ImportRelation
    exact_name: _ImportRelation
    absolute: _ImportRelation
    named_import: _ImportRelation
    original_lambdas: _ImportOutput


_DEAL_ARGS_IMPORTED_SOURCE: Final[
    tuple[
        Callable[[object, str], bool],
        Callable[[ast.ImportFrom, object], bool],
        Callable[[object], bool],
        _ImportOutput,
        _ImportOutput,
        _ImportOutput,
        _ImportOutput,
        _ImportOutput,
        _ImportOutput,
        _ImportRelation,
        _ImportRelation,
        _ImportRelation,
        _ImportRelation,
        _ImportOutput,
    ]
] = (
    # statement
    (lambda statement, name: isinstance(statement, ast.ImportFrom)),
    # name
    (lambda statement, name: isinstance(name, str)),
    # output
    (lambda result: isinstance(result, ImportedPolicy)),
    # authorized
    (lambda result: result.module in _POLICY_MODULES),
    # predicate_name
    (
        lambda result: (
            result.name.startswith('_DEAL_POLICY_')
            and result.name.isidentifier()
        )
    ),
    # source
    (lambda result: bool(result.source.strip())),
    # tree
    (lambda result: isinstance(cast(object, result.tree), ast.Module)),
    # declaration
    (lambda result: 0 < result.position < len(result.tree.body)),
    # fields
    (lambda result: bool(result.members)),
    # original_module
    (lambda statement, name, result: result.module == statement.module),
    # exact_name
    (lambda statement, name, result: result.name == name),
    # absolute
    (lambda statement, name, result: statement.level == 0),
    # named_import
    (
        lambda statement, name, result: any(
            alias.name == name and alias.asname is None
            for alias in statement.names
        )
    ),
    # original_lambdas
    (
        lambda result: all(
            any(node is original for original in ast.walk(result.tree))
            for node in result.members.values()
        )
    ),
)


_DEAL_POLICY_IMPORTED_SOURCE: Final[DealPolicyImportedSource] = (
    DealPolicyImportedSource(*_DEAL_ARGS_IMPORTED_SOURCE)
)


# Contract: The source request is an explicit from-import AST statement.
@deal.pre(_DEAL_POLICY_IMPORTED_SOURCE.statement)
# Contract: The requested policy binding has a textual identifier.
@deal.pre(_DEAL_POLICY_IMPORTED_SOURCE.name)
# Contract: Return the complete source-bound policy evidence record.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.output)
# Contract: The defining module is in the explicit repository inventory.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.authorized)
# Contract: The requested binding has the canonical private policy prefix.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.predicate_name)
# Contract: The defining source has substantive content.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.source)
# Contract: The owner is represented by a real parsed Python AST.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.tree)
# Contract: The binding appears at a valid top-level declaration location.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.declaration)
# Contract: The immutable record has at least one checked predicate.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.fields)
# Contract: The source module matches the explicit from-import request.
@deal.ensure(_DEAL_POLICY_IMPORTED_SOURCE.original_module)
# Contract: The source binding preserves the exact requested local name.
@deal.ensure(_DEAL_POLICY_IMPORTED_SOURCE.exact_name)
# Contract: Relative imports cannot resolve outside the owned inventory.
@deal.ensure(_DEAL_POLICY_IMPORTED_SOURCE.absolute)
# Contract: The imported name is explicitly present without an alias.
@deal.ensure(_DEAL_POLICY_IMPORTED_SOURCE.named_import)
# Contract: The validators preserve their original defining AST identities.
@deal.post(_DEAL_POLICY_IMPORTED_SOURCE.original_lambdas)
# Contract: Missing, malformed or unreadable owned declarations fail closed.
@deal.raises(ValueError, TypeError, OSError, SyntaxError)
# Contract: Read only repository source; do not import inspected modules.
@deal.has('read', 'import')
def imported_policy(statement: ast.ImportFrom, name: str) -> ImportedPolicy:
    """Resolve an unaliased policy from allowed repository source."""
    module = statement.module
    if (
        statement.level
        or module is None
        or module not in _POLICY_MODULES
        or not name.startswith('_DEAL_POLICY_')
        or not any(
            alias.name == name and alias.asname is None
            for alias in statement.names
        )
    ):
        raise ValueError('Unsupported imported Deal policy')
    path = _ROOT.joinpath(_POLICY_MODULES[module]).resolve()
    if not path.is_relative_to(_ROOT) or not path.is_file():
        raise ValueError('Missing repository-owned policy source')
    source = path.read_text(encoding='utf-8')
    tree = ast.parse(source, filename=str(path))
    indices = [
        index
        for index, node in enumerate(tree.body)
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == name
    ]
    # Reject any second assignment, including one in a conditional scope.
    stores = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id == name
        and isinstance(node.ctx, ast.Store)
    ]
    if len(indices) != 1 or len(stores) != 1:
        raise ValueError('Missing or ambiguous imported Deal policy binding')
    index = indices[0]
    return ImportedPolicy(
        module,
        name,
        source,
        tree,
        index,
        policy_members_at(tree, index),
    )


type _PolicyInventory = dict[str, dict[str, ast.Lambda]]
type _ImportInventoryRelation = Callable[
    [ast.ImportFrom, _PolicyInventory],
    bool,
]
type _ImportInventoryOutput = Callable[[_PolicyInventory], bool]


class DealPolicyImportInventory(NamedTuple):
    """Check the complete inventory of explicit imported policy bindings."""

    statement: Callable[[object], bool]
    names: Callable[[ast.ImportFrom], bool]
    result: Callable[[object], bool]
    inventory_count: _ImportInventoryRelation
    ordered: _ImportInventoryRelation
    prefix: _ImportInventoryOutput
    identifiers: _ImportInventoryOutput
    maps: _ImportInventoryOutput
    fields: _ImportInventoryOutput
    valid_fields: _ImportInventoryOutput
    predicates: _ImportInventoryOutput
    no_empty_import: _ImportInventoryRelation
    absolute: _ImportInventoryRelation


_DEAL_ARGS_IMPORT_INVENTORY: Final[
    tuple[
        Callable[[object], bool],
        Callable[[ast.ImportFrom], bool],
        Callable[[object], bool],
        _ImportInventoryRelation,
        _ImportInventoryRelation,
        _ImportInventoryOutput,
        _ImportInventoryOutput,
        _ImportInventoryOutput,
        _ImportInventoryOutput,
        _ImportInventoryOutput,
        _ImportInventoryOutput,
        _ImportInventoryRelation,
        _ImportInventoryRelation,
    ]
] = (
    # statement
    (lambda statement: isinstance(statement, ast.ImportFrom)),
    # names
    (lambda statement: bool(statement.names)),
    # result
    (lambda result: isinstance(result, dict)),
    # inventory_count
    (
        lambda statement, result: (
            len(result)
            == sum(
                (alias.asname or alias.name).startswith('_DEAL_POLICY_')
                for alias in statement.names
            )
        )
    ),
    # ordered
    (
        lambda statement, result: (
            tuple(result)
            == tuple(
                alias.asname or alias.name
                for alias in statement.names
                if (alias.asname or alias.name).startswith('_DEAL_POLICY_')
            )
        )
    ),
    # prefix
    (lambda result: all(n.startswith('_DEAL_POLICY_') for n in result)),
    # identifiers
    (lambda result: all(n.isidentifier() for n in result)),
    # maps
    (
        lambda result: all(
            isinstance(cast(object, fields), dict)
            for fields in result.values()
        )
    ),
    # fields
    (lambda result: all(bool(fields) for fields in result.values())),
    # valid_fields
    (
        lambda result: all(
            name.isidentifier()
            for fields in result.values()
            for name in fields
        )
    ),
    # predicates
    (
        lambda result: all(
            isinstance(cast(object, field), ast.Lambda)
            for fields in result.values()
            for field in fields.values()
        )
    ),
    # no_empty_import
    (lambda statement, result: not result or statement.module is not None),
    # absolute
    (lambda statement, result: not result or statement.level == 0),
)


_DEAL_POLICY_IMPORT_INVENTORY: Final[DealPolicyImportInventory] = (
    DealPolicyImportInventory(*_DEAL_ARGS_IMPORT_INVENTORY)
)


# Contract: Inspect one real Python from-import statement.
@deal.pre(_DEAL_POLICY_IMPORT_INVENTORY.statement)
# Contract: The source import declares at least one alias.
@deal.pre(_DEAL_POLICY_IMPORT_INVENTORY.names)
# Contract: Return a dictionary keyed by imported policy identifiers.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.result)
# Contract: Every explicit policy import has exactly one inventory entry.
@deal.ensure(_DEAL_POLICY_IMPORT_INVENTORY.inventory_count)
# Contract: Preserve the declaration order of policy imports.
@deal.ensure(_DEAL_POLICY_IMPORT_INVENTORY.ordered)
# Contract: All inventory keys have the canonical policy prefix.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.prefix)
# Contract: All local policy names are valid identifiers.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.identifiers)
# Contract: Each policy maps its fields to source expressions.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.maps)
# Contract: Every accepted imported record has nonempty fields.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.fields)
# Contract: Imported record field names are valid identifiers.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.valid_fields)
# Contract: Each field retains its original lambda validator.
@deal.post(_DEAL_POLICY_IMPORT_INVENTORY.predicates)
# Contract: A nonempty policy inventory requires an explicit owner module.
@deal.ensure(_DEAL_POLICY_IMPORT_INVENTORY.no_empty_import)
# Contract: Nonempty policy imports use absolute repository module names.
@deal.ensure(_DEAL_POLICY_IMPORT_INVENTORY.absolute)
# Contract: Ambiguous or missing imported declarations fail the source audit.
@deal.raises(ValueError, TypeError, SyntaxError, OSError)
# Contract: Inspect defining source without executing its module.
@deal.has('read', 'import')
def imported_policies(statement: ast.ImportFrom) -> _PolicyInventory:
    """Resolve each explicitly imported policy and reject duplicate aliases."""
    result: _PolicyInventory = {}
    for alias in statement.names:
        name = alias.asname or alias.name
        if alias.name.startswith('_DEAL_POLICY_') and alias.asname:
            raise ValueError('Aliased Deal policy import is unsupported')
        if not name.startswith('_DEAL_POLICY_'):
            continue
        if name in result:
            raise ValueError('Repeated imported policy name')
        result[name] = imported_policy(statement, name).members
    return result


type _FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
type _NamedValidators = dict[str, ast.Lambda]
type _ResolveInput = Callable[
    [_FunctionNode, set[str], _NamedValidators, _PolicyInventory],
    bool,
]
type _ResolveOutput = Callable[[_FunctionNode], bool]
type _ResolveRelation = Callable[
    [
        _FunctionNode,
        set[str],
        _NamedValidators,
        _PolicyInventory,
        _FunctionNode,
    ],
    bool,
]


class DealPolicyResolveFunction(NamedTuple):
    """Preserve the original callable while replacing recognized validators."""

    input: Callable[
        [object, set[str], _NamedValidators, _PolicyInventory], bool,
    ]
    aliases: _ResolveInput
    names: _ResolveInput
    policies: _ResolveInput
    fields: _ResolveInput
    output: Callable[[object], bool]
    name: _ResolveOutput
    line: _ResolveOutput
    body: _ResolveOutput
    decorators: _ResolveOutput
    arguments: _ResolveOutput
    identity: _ResolveRelation
    resolved: _ResolveRelation


_DEAL_ARGS_RESOLVE_FUNCTION: Final[
    tuple[
        Callable[[object, set[str], _NamedValidators, _PolicyInventory], bool],
        _ResolveInput,
        _ResolveInput,
        _ResolveInput,
        _ResolveInput,
        Callable[[object], bool],
        _ResolveOutput,
        _ResolveOutput,
        _ResolveOutput,
        _ResolveOutput,
        _ResolveOutput,
        _ResolveRelation,
        _ResolveRelation,
    ]
] = (
    # input
    (
        lambda function, aliases, named, policies: isinstance(
            function, (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    ),
    # aliases
    (
        lambda function, aliases, named, policies: all(
            name.isidentifier() for name in aliases
        )
    ),
    # names
    (
        lambda function, aliases, named, policies: all(
            name.isidentifier() for name in named
        )
    ),
    # policies
    (
        lambda function, aliases, named, policies: all(
            name.startswith('_DEAL_POLICY_') for name in policies
        )
    ),
    # fields
    (
        lambda function, aliases, named, policies: all(
            isinstance(cast(object, field), ast.Lambda)
            for fields in policies.values()
            for field in fields.values()
        )
    ),
    # output
    (
        lambda result: isinstance(
            result, (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    ),
    # name
    (lambda result: result.name.isidentifier()),
    # line
    (lambda result: result.lineno > 0),
    # body
    (lambda result: bool(result.body)),
    # decorators
    (
        lambda result: all(
            isinstance(cast(object, node), ast.expr)
            for node in result.decorator_list
        )
    ),
    # arguments
    (lambda result: isinstance(cast(object, result.args), ast.arguments)),
    # identity
    (lambda function, aliases, named, policies, result: result is function),
    # resolved
    (
        lambda function, aliases, named, policies, result: all(
            not (
                isinstance(decorator, ast.Call)
                and is_contract(decorator, aliases)
                and decorator.args
                and isinstance(decorator.args[0], ast.Attribute)
                and isinstance(decorator.args[0].value, ast.Name)
                and decorator.args[0].value.id.startswith('_DEAL_POLICY_')
            )
            for decorator in result.decorator_list
        )
    ),
)


_DEAL_POLICY_RESOLVE_FUNCTION: Final[DealPolicyResolveFunction] = (
    DealPolicyResolveFunction(*_DEAL_ARGS_RESOLVE_FUNCTION)
)


# Contract: Inspect the actual synchronous or asynchronous callable AST.
@deal.pre(_DEAL_POLICY_RESOLVE_FUNCTION.input)
# Contract: Deal module aliases have valid Python identifiers.
@deal.pre(_DEAL_POLICY_RESOLVE_FUNCTION.aliases)
# Contract: Direct named validators have valid Python identifiers.
@deal.pre(_DEAL_POLICY_RESOLVE_FUNCTION.names)
# Contract: Grouped policy bindings retain the canonical policy prefix.
@deal.pre(_DEAL_POLICY_RESOLVE_FUNCTION.policies)
# Contract: Grouped fields are original lambda validator expressions.
@deal.pre(_DEAL_POLICY_RESOLVE_FUNCTION.fields)
# Contract: Return the original kind of Python callable AST.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.output)
# Contract: The callable retains its original valid Python name.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.name)
# Contract: The callable retains a positive source line number.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.line)
# Contract: Preserve the nonempty original callable body.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.body)
# Contract: All resulting decorator nodes remain Python expressions.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.decorators)
# Contract: Keep the Python argument binding syntax intact.
@deal.post(_DEAL_POLICY_RESOLVE_FUNCTION.arguments)
# Contract: Modify only validator expressions on the original callable node.
@deal.ensure(_DEAL_POLICY_RESOLVE_FUNCTION.identity)
# Contract: No recognized grouped policy reference remains unexpanded.
@deal.ensure(_DEAL_POLICY_RESOLVE_FUNCTION.resolved)
# Contract: Missing or unknown grouped policy members fail closed.
@deal.raises(ValueError, TypeError)
# Contract: Inspect syntax without importing or executing inspected code.
@deal.has('import')
def resolve_function_decorators(
    function: _FunctionNode,
    aliases: set[str],
    named: _NamedValidators,
    policies: _PolicyInventory,
) -> _FunctionNode:
    """Resolve the exact recognized validator expressions on one callable."""
    for decorator in function.decorator_list:
        if not (
            isinstance(decorator, ast.Call)
            and is_contract(decorator, aliases)
            and decorator.args
        ):
            continue
        predicate = decorator.args[0]
        match predicate:
            case ast.Name(id=name) if name in named:
                decorator.args[0] = named[name]
            case ast.Attribute(
                value=ast.Name(id=name),
                attr=member,
            ) if name.startswith('_DEAL_POLICY_'):
                if member not in policies.get(name, {}):
                    raise ValueError('Unresolved Deal policy member')
                decorator.args[0] = policies[name][member]
            case _:
                pass
    return function


type _ImportStatements = tuple[ast.ImportFrom, ...]
type _ImportStatementCheck = Callable[[ast.ImportFrom | ast.Try], bool]
type _ImportStatementsCheck = Callable[[_ImportStatements], bool]
type _ImportStatementRelation = Callable[
    [ast.ImportFrom | ast.Try, _ImportStatements],
    bool,
]


class DealPolicyBootstrapImports(NamedTuple):
    """Identify only explicit statements in a fail-closed import boundary."""

    statement: Callable[[object], bool]
    line: _ImportStatementCheck
    column: _ImportStatementCheck
    result: Callable[[object], bool]
    items: _ImportStatementsCheck
    distinct: _ImportStatementsCheck
    ordered: _ImportStatementsCheck
    lines: _ImportStatementsCheck
    columns: _ImportStatementsCheck
    direct: _ImportStatementRelation
    retained: _ImportStatementRelation
    scope: _ImportStatementRelation
    complete: _ImportStatementRelation


_DEAL_ARGS_BOOTSTRAP_IMPORTS: Final[
    tuple[
        Callable[[object], bool],
        _ImportStatementCheck,
        _ImportStatementCheck,
        Callable[[object], bool],
        _ImportStatementsCheck,
        _ImportStatementsCheck,
        _ImportStatementsCheck,
        _ImportStatementsCheck,
        _ImportStatementsCheck,
        _ImportStatementRelation,
        _ImportStatementRelation,
        _ImportStatementRelation,
        _ImportStatementRelation,
    ]
] = (
    # statement
    (lambda statement: isinstance(statement, (ast.ImportFrom, ast.Try))),
    # line
    (lambda statement: statement.lineno > 0),
    # column
    (lambda statement: statement.col_offset == 0),
    # result
    (lambda result: isinstance(result, tuple)),
    # items
    (
        lambda result: all(
            isinstance(cast(object, n), ast.ImportFrom) for n in result
        )
    ),
    # distinct
    (lambda result: len(set(map(id, result))) == len(result)),
    # ordered
    (lambda result: list(result) == sorted(result, key=lambda n: n.lineno)),
    # lines
    (lambda result: all(n.lineno > 0 for n in result)),
    # columns
    (lambda result: all(n.col_offset >= 0 for n in result)),
    # direct
    (
        lambda statement, result: (
            not isinstance(statement, ast.ImportFrom) or result == (statement,)
        )
    ),
    # retained
    (lambda statement, result: all(n in ast.walk(statement) for n in result)),
    # scope
    (
        lambda statement, result: (
            not isinstance(statement, ast.Try)
            or all(n in statement.body for n in result)
        )
    ),
    # complete
    (
        lambda statement, result: (
            not isinstance(statement, ast.Try)
            or len(result)
            == sum(isinstance(n, ast.ImportFrom) for n in statement.body)
        )
    ),
)


_DEAL_POLICY_BOOTSTRAP_IMPORTS: Final[DealPolicyBootstrapImports] = (
    DealPolicyBootstrapImports(*_DEAL_ARGS_BOOTSTRAP_IMPORTS)
)


# Contract: Inspect a direct import or an explicit protected import boundary.
@deal.pre(_DEAL_POLICY_BOOTSTRAP_IMPORTS.statement)
# Contract: The source statement has a positive line number.
@deal.pre(_DEAL_POLICY_BOOTSTRAP_IMPORTS.line)
# Contract: The statement is at module scope.
@deal.pre(_DEAL_POLICY_BOOTSTRAP_IMPORTS.column)
# Contract: Preserve import order in an immutable tuple.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.result)
# Contract: Every returned statement is an exact original from-import.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.items)
# Contract: No source statement occurs twice.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.distinct)
# Contract: The tuple follows original source order.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.ordered)
# Contract: Retain the positive lines of the original imports.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.lines)
# Contract: Retain the original nonnegative column locations.
@deal.post(_DEAL_POLICY_BOOTSTRAP_IMPORTS.columns)
# Contract: A standalone from-import returns itself.
@deal.ensure(_DEAL_POLICY_BOOTSTRAP_IMPORTS.direct)
# Contract: Never synthesize or execute any import node.
@deal.ensure(_DEAL_POLICY_BOOTSTRAP_IMPORTS.retained)
# Contract: Only direct imports in the protected body are supported.
@deal.ensure(_DEAL_POLICY_BOOTSTRAP_IMPORTS.scope)
# Contract: Every direct import in the protected body is accounted for.
@deal.ensure(_DEAL_POLICY_BOOTSTRAP_IMPORTS.complete)
# Contract: Reject policy imports in non-fail-closed boundaries.
@deal.raises(ValueError)
# Contract: AST inspection requires no external effects.
@deal.has()
def policy_import_statements(
    statement: ast.ImportFrom | ast.Try,
) -> _ImportStatements:
    """Find explicit imports; a caught policy-import failure must raise."""
    if isinstance(statement, ast.ImportFrom):
        return (statement,)
    imports = tuple(n for n in statement.body if isinstance(n, ast.ImportFrom))
    if any(
        (alias.asname or alias.name).startswith('_DEAL_POLICY_')
        for node in imports
        for alias in node.names
    ) and (
        statement.orelse
        or statement.finalbody
        or not statement.handlers
        or not all(
            handler.body and isinstance(handler.body[-1], ast.Raise)
            for handler in statement.handlers
        )
    ):
        raise ValueError('Policy imports require a fail-closed boundary')
    return imports

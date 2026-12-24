"""Compile pinned Deal AST, preserving the defining policy dependencies.

Only invalid source locations and the defining context of imported immutable
policies are adapted. Researcher/requester: Anders Hellström.
"""

import ast
from collections.abc import Callable
from types import CodeType
from typing import Final, NamedTuple, Protocol, cast, runtime_checkable

import deal
from deal._cached_property import cached_property
from deal.linter._contract import Category, Contract
from deal.linter._extractors import get_definitions

from verification.native_policy_source import imported_source_for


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
        cast(object, contract.func_args),
        ast.arguments,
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


# Access the pinned cached property's original function before installing
# the wrapper. Native Deal still constructs the entire compilation AST.
_module_descriptor: object = cast(object, vars(Contract).get('module'))
if not isinstance(_module_descriptor, cached_property):
    raise TypeError('Expected pinned native module descriptor')
_native_module: object = cast(object, _module_descriptor.func)
if not callable(_native_module):
    raise TypeError('Expected pinned native compiler')
_UPSTREAM_MODULE: Final[Callable[[Contract], ast.Module]] = cast(
    Callable[[Contract], ast.Module], _native_module,
)
type _ModuleCheck = Callable[[ast.Module], bool]
type _ContractCheck = Callable[[Contract], bool]


class DealPolicyModuleContext(NamedTuple):
    """Retain native compiler shape and exact input contract metadata."""

    contract: Callable[[object], bool]
    category: _ContractCheck
    arguments: _ContractCheck
    keywords: _ContractCheck
    signature: _ContractCheck
    context: _ContractCheck
    context_keys: _ContractCheck
    context_values: _ContractCheck
    line: _ContractCheck
    module: Callable[[object], bool]
    body: _ModuleCheck
    statements: _ModuleCheck
    type_ignores: _ModuleCheck


_DEAL_ARGS_MODULE_CONTEXT: Final[
    tuple[
        Callable[[object], bool],
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        _ContractCheck,
        Callable[[object], bool],
        _ModuleCheck,
        _ModuleCheck,
        _ModuleCheck,
    ]
] = (
    # contract
    (lambda contract: isinstance(contract, Contract)),
    # category
    (lambda contract: contract.category in Category),
    # arguments
    (lambda contract: isinstance(cast(object, contract.args), tuple)),
    # keywords
    (lambda contract: isinstance(cast(object, contract.kwargs), tuple)),
    # signature
    (
        lambda contract: isinstance(
            cast(object, contract.func_args), ast.arguments,
        )
    ),
    # context
    (lambda contract: isinstance(cast(object, contract.context), dict)),
    # context_keys
    (
        lambda contract: all(
            isinstance(cast(object, key), str) for key in contract.context
        )
    ),
    # context_values
    (
        lambda contract: all(
            isinstance(cast(object, value), ast.stmt)
            for value in contract.context.values()
        )
    ),
    # line
    (lambda contract: contract.line >= 0),
    # module
    (lambda result: isinstance(result, ast.Module)),
    # body
    (lambda result: bool(result.body)),
    # statements
    (
        lambda result: all(
            isinstance(cast(object, n), ast.stmt) for n in result.body
        )
    ),
    # type_ignores
    (lambda result: isinstance(cast(object, result.type_ignores), list)),
)


_DEAL_POLICY_MODULE_CONTEXT: Final[DealPolicyModuleContext] = (
    DealPolicyModuleContext(*_DEAL_ARGS_MODULE_CONTEXT)
)


# Contract: Supply a pinned native Deal contract.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.contract)
# Contract: The contract has a recognized native category.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.category)
# Contract: The original positional arguments remain a tuple.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.arguments)
# Contract: The original keyword arguments remain a tuple.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.keywords)
# Contract: The original function signature is a Python AST argument list.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.signature)
# Contract: Definitions are supplied in the original native mapping.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.context)
# Contract: Each definition is identified by a string.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.context_keys)
# Contract: Every native definition is a Python statement.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.context_values)
# Contract: The original contract line is nonnegative.
@deal.pre(_DEAL_POLICY_MODULE_CONTEXT.line)
# Contract: The result is the native compilation module.
@deal.post(_DEAL_POLICY_MODULE_CONTEXT.module)
# Contract: The native compilation module has a nonempty body.
@deal.post(_DEAL_POLICY_MODULE_CONTEXT.body)
# Contract: Every body element is a Python statement.
@deal.post(_DEAL_POLICY_MODULE_CONTEXT.statements)
# Contract: Preserve the module's type-ignore collection.
@deal.post(_DEAL_POLICY_MODULE_CONTEXT.type_ignores)
# Contract: Preserve errors caused by malformed or unreadable source.
@deal.raises(ValueError, TypeError, SyntaxError, AttributeError, OSError)
# Contract: Permit only owned source reads and native compiler imports.
@deal.has('read', 'import', 'global')
def module_with_policy_context(contract: Contract) -> ast.Module:
    """Use the exact owner's native definitions for an imported validator."""
    source = imported_source_for(contract.raw_validator)
    if source is None:
        return _UPSTREAM_MODULE(contract)
    original = contract.context
    try:
        contract.context = get_definitions(source.tree)
        return _UPSTREAM_MODULE(contract)
    finally:
        contract.context = original

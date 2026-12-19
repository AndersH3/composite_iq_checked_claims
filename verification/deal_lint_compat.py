"""Repair Deal 4.24.6 synthetic AST range metadata before full static lint.

The upstream Deal linter constructs a compilation AST that can retain an
end-column offset earlier than its start-column offset on Python 3.12/3.13.
Only invalid location metadata is repaired. The contract validator and the
linter's mathematical/effect checks are not weakened or bypassed.
Requesting researcher: Anders Hellström. AI-assisted implementation.
"""

from collections.abc import Callable
from typing import Final, cast
import ast
from types import CodeType

import deal
from deal.linter._contract import Category, Contract


# Typed predicates for compile_fixed_locations; input and result types
# mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
_check_compile_fixed_locations_pre_01: Final[
    Callable[[object], bool | str]
] = lambda contract: isinstance(contract, Contract)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_check_compile_fixed_locations_pre_02: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.category), Category)

_check_compile_fixed_locations_pre_03: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.args), tuple)

_check_compile_fixed_locations_pre_04: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.kwargs), tuple)

_check_compile_fixed_locations_pre_05: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.context), dict)

_check_compile_fixed_locations_pre_06: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(
    cast(object, contract.func_args), ast.arguments,
)

_check_compile_fixed_locations_pre_07: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.line), int)

_check_compile_fixed_locations_pre_08: Final[
    Callable[[Contract], bool | str]
] = (lambda contract: contract.line >= 0)

_check_compile_fixed_locations_pre_09: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.module), ast.Module)

_check_compile_fixed_locations_pre_10: Final[
    Callable[[Contract], bool | str]
] = lambda contract: isinstance(cast(object, contract.module.body), list)

_check_compile_fixed_locations_pre_11: Final[
    Callable[[Contract], bool | str]
] = lambda contract: bool(contract.module.body)

# Runtime return-class validation must be able to inspect an arbitrary object.
_check_compile_fixed_locations_post_12: Final[
    Callable[[object], bool | str]
] = lambda result: isinstance(result, CodeType)

_check_compile_fixed_locations_post_13: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_filename == '<ast>')

_check_compile_fixed_locations_post_14: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_name == '<module>')

_check_compile_fixed_locations_post_15: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_argcount == 0)

_check_compile_fixed_locations_post_16: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_posonlyargcount == 0)

_check_compile_fixed_locations_post_17: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_kwonlyargcount == 0)

_check_compile_fixed_locations_post_18: Final[
    Callable[[CodeType], bool | str]
] = (lambda result: result.co_nlocals == 0)

_check_compile_fixed_locations_post_19: Final[
    Callable[[CodeType], bool | str]
] = lambda result: bool(result.co_code)


@deal.pre(_check_compile_fixed_locations_pre_01)
@deal.pre(_check_compile_fixed_locations_pre_02)
@deal.pre(_check_compile_fixed_locations_pre_03)
@deal.pre(_check_compile_fixed_locations_pre_04)
@deal.pre(_check_compile_fixed_locations_pre_05)
@deal.pre(_check_compile_fixed_locations_pre_06)
@deal.pre(_check_compile_fixed_locations_pre_07)
@deal.pre(_check_compile_fixed_locations_pre_08)
@deal.pre(_check_compile_fixed_locations_pre_09)
@deal.pre(_check_compile_fixed_locations_pre_10)
@deal.pre(_check_compile_fixed_locations_pre_11)
@deal.post(_check_compile_fixed_locations_post_12)
@deal.post(_check_compile_fixed_locations_post_13)
@deal.post(_check_compile_fixed_locations_post_14)
@deal.post(_check_compile_fixed_locations_post_15)
@deal.post(_check_compile_fixed_locations_post_16)
@deal.post(_check_compile_fixed_locations_post_17)
@deal.post(_check_compile_fixed_locations_post_18)
@deal.post(_check_compile_fixed_locations_post_19)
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

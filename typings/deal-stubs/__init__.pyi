"""Static interface for the maintained callable-validator subset of Deal 4.24.6.

Researcher/requester: Anders Hellström. AI-assisted interface annotation.
This partial PEP 561 stub supplies missing validator annotations only.
Runtime implementation, exceptions, effects, dispatch and introspection
continue to come from the installed library. Deal also supports VAA
schemas; the repository uses callable Boolean/string validators, not
that alternate API. Do not infer the protected function's input types
from this variadic validator annotation: the independent Deal Mypy
plugin and explicitly typed predicates retain that responsibility.

Upstream: https://github.com/life4/deal/blob/master/deal/_runtime/_decorators.py
"""
from collections.abc import Callable
from typing import Protocol, TypeVar

from . import introspection as introspection
from ._exceptions import (
    ContractError as ContractError,
    ExampleContractError as ExampleContractError,
    InvContractError as InvContractError,
    MarkerError as MarkerError,
    NoMatchError as NoMatchError,
    OfflineContractError as OfflineContractError,
    PostContractError as PostContractError,
    PreContractError as PreContractError,
    RaisesContractError as RaisesContractError,
    ReasonContractError as ReasonContractError,
    SilentContractError as SilentContractError,
)
from ._imports import activate as activate, module_load as module_load
from ._runtime import (
    catch as catch, chain as chain, dispatch as dispatch,
    example as example, has as has, implies as implies,
    inherit as inherit, pure as pure, raises as raises, safe as safe,
)
from ._schemes import Scheme as Scheme
from ._sphinx import autodoc as autodoc
from ._state import disable as disable, enable as enable, reset as reset
from ._testing import TestCase as TestCase, cases as cases

__title__: str
__version__: str
__author__: str
__license__: str
__all__: list[str]

# A validator is a callable returning a truth decision or error string.
# Its argument list varies by contract kind and the decorated callable.
# In particular, ensure supplies result by keyword and pre supports
# Deal's short form. Do not incorrectly require every validator to have
# a single fixed positional signature.
_Validator = Callable[..., bool | str]
_Exception = Exception | type[Exception]
_F = TypeVar("_F", bound=Callable[..., object])
_T = TypeVar("_T", bound=type)

class _FunctionDecorator(Protocol):
    """Preserve each decorated callable's full signature and return type."""

    def __call__(self, function: _F, /) -> _F: ...

class _ClassDecorator(Protocol):
    """Preserve the decorated class type for Deal's invariant interface."""

    def __call__(self, cls: _T, /) -> _T: ...

def pre(
    validator: _Validator, *,
    message: str | None = None, exception: _Exception | None = None,
) -> _FunctionDecorator:
    """Validate the actual arguments before executing the wrapped callable."""

def post(
    validator: _Validator, *,
    message: str | None = None, exception: _Exception | None = None,
) -> _FunctionDecorator:
    """Validate the returned value without altering its declared type."""

def ensure(
    validator: _Validator, *,
    message: str | None = None, exception: _Exception | None = None,
) -> _FunctionDecorator:
    """Validate the relationship between inputs and the normal return value."""

def reason(
    event: type[Exception], validator: _Validator, *,
    message: str | None = None, exception: _Exception | None = None,
) -> _FunctionDecorator:
    """Validate the input condition for a declared raised exception."""

def inv(
    validator: _Validator, *,
    message: str | None = None, exception: _Exception | None = None,
) -> _ClassDecorator:
    """Validate class invariants while retaining the original class type."""

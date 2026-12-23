"""Validate immutable defaulted Deal policy declarations without execution.

Map named typed lambda defaults to their original AST nodes. The structural
source audit and native Deal resolver share this checked boundary.
Researcher/requester: Anders Hellström. AI-assisted implementation.
"""

import ast
from collections.abc import Callable
from typing import Final, NamedTuple, cast

import deal

from verification.contract_ast import policy_members


# A defaulted NamedTuple field owns one annotation and its exact predicate.
# There is no parallel array of callable types or positional constructor
# arguments. The zero-argument instance may not override any default.
class DealPolicyDefaultSource(NamedTuple):
    """Protect syntax validation and the original predicate identities."""

    pre_record: Callable[[object, ast.stmt], bool | str]
    pre_binding: Callable[[ast.stmt, object], bool | str]
    result_mapping: Callable[[object], bool | str]
    field_names: Callable[[dict[str, ast.Lambda]], bool | str]
    public_fields: Callable[[dict[str, ast.Lambda]], bool | str]
    lambda_values: Callable[[dict[str, ast.Lambda]], bool | str]
    unique_nodes: Callable[[dict[str, ast.Lambda]], bool | str]
    ordered_fields: Callable[
        [ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
    ]
    original_nodes: Callable[
        [ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
    ]
    complete_schema: Callable[
        [ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
    ]
    no_overrides: Callable[
        [ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
    ]
    constructor_matches: Callable[
        [ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
    ]


_DEAL_ARGS_DEFAULT_SOURCE: Final[
    tuple[
        Callable[[object, ast.stmt], bool | str],
        Callable[[ast.stmt, object], bool | str],
        Callable[[object], bool | str],
        Callable[[dict[str, ast.Lambda]], bool | str],
        Callable[[dict[str, ast.Lambda]], bool | str],
        Callable[[dict[str, ast.Lambda]], bool | str],
        Callable[[dict[str, ast.Lambda]], bool | str],
        Callable[[ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str],
        Callable[[ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str],
        Callable[[ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str],
        Callable[[ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str],
        Callable[[ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str],
    ]
] = (
    # pre_record
    (lambda record, binding: isinstance(record, ast.stmt)),
    # pre_binding
    (lambda record, binding: isinstance(binding, ast.stmt)),
    # result_mapping
    (lambda result: isinstance(result, dict)),
    # field_names
    (lambda result: all(name.isidentifier() for name in result)),
    # public_fields
    (lambda result: all(not name.startswith('_') for name in result)),
    # lambda_values
    (
        lambda result: all(
            isinstance(cast(object, item), ast.Lambda)
            for item in result.values()
        )
    ),
    # unique_nodes
    (
        lambda result: (
            len({id(item) for item in result.values()}) == len(result)
        )
    ),
    # ordered_fields
    (
        lambda record, binding, result: (
            isinstance(record, ast.ClassDef)
            and tuple(result)
            == tuple(
                item.target.id
                for item in record.body
                if isinstance(item, ast.AnnAssign)
                and isinstance(item.target, ast.Name)
            )
        )
    ),
    # original_nodes
    (
        lambda record, binding, result: (
            isinstance(record, ast.ClassDef)
            and all(
                isinstance(item.target, ast.Name)
                and result.get(item.target.id) is item.value
                for item in record.body
                if isinstance(item, ast.AnnAssign)
            )
        )
    ),
    # complete_schema
    (
        lambda record, binding, result: (
            isinstance(record, ast.ClassDef)
            and len(record.body) == len(result) + 1
        )
    ),
    # no_overrides
    (
        lambda record, binding, result: (
            isinstance(binding, ast.AnnAssign)
            and isinstance(binding.value, ast.Call)
            and not binding.value.args
            and not binding.value.keywords
        )
    ),
    # constructor_matches
    (
        lambda record, binding, result: (
            isinstance(record, ast.ClassDef)
            and isinstance(binding, ast.AnnAssign)
            and isinstance(binding.value, ast.Call)
            and isinstance(binding.value.func, ast.Name)
            and binding.value.func.id == record.name
        )
    ),
)


_DEAL_POLICY_DEFAULT_SOURCE: Final[DealPolicyDefaultSource] = (
    DealPolicyDefaultSource(*_DEAL_ARGS_DEFAULT_SOURCE)
)


@deal.pre(_DEAL_POLICY_DEFAULT_SOURCE.pre_record)
@deal.pre(_DEAL_POLICY_DEFAULT_SOURCE.pre_binding)
@deal.post(_DEAL_POLICY_DEFAULT_SOURCE.result_mapping)
@deal.post(_DEAL_POLICY_DEFAULT_SOURCE.field_names)
@deal.post(_DEAL_POLICY_DEFAULT_SOURCE.public_fields)
@deal.post(_DEAL_POLICY_DEFAULT_SOURCE.lambda_values)
@deal.post(_DEAL_POLICY_DEFAULT_SOURCE.unique_nodes)
@deal.post(bool)
@deal.ensure(_DEAL_POLICY_DEFAULT_SOURCE.ordered_fields)
@deal.ensure(_DEAL_POLICY_DEFAULT_SOURCE.original_nodes)
@deal.ensure(_DEAL_POLICY_DEFAULT_SOURCE.complete_schema)
@deal.ensure(_DEAL_POLICY_DEFAULT_SOURCE.no_overrides)
@deal.ensure(_DEAL_POLICY_DEFAULT_SOURCE.constructor_matches)
@deal.raises(ValueError, TypeError)
@deal.has('import')
def default_policy_members(
    record: ast.stmt,
    binding: ast.stmt,
) -> dict[str, ast.Lambda]:
    """Resolve only adjacent, fully defaulted immutable NamedTuple policies.

    No inheritance, overrides, methods, executable statements, or implicit
    fields are accepted. Reuse the existing keyword-policy checker with the
    exact original lambda nodes; neither construction nor evaluation occurs.
    """
    match record, binding:
        case (
            ast.ClassDef(
                bases=[ast.Name(id='NamedTuple')],
                keywords=[],
                decorator_list=[],
            ),
            ast.AnnAssign(
                value=ast.Call(
                    func=ast.Name() as constructor, args=[], keywords=[],
                ),
            ),
        ) if constructor.id == record.name:
            pass
        case _:
            raise ValueError('Expected an immutable default policy')
    if not ast.get_docstring(record):
        raise ValueError('Expected documented default policy')
    fields: list[ast.keyword] = []
    for field in record.body[1:]:
        match field:
            case ast.AnnAssign(
                target=ast.Name(id=name),
                value=ast.Lambda() as validator,
                simple=1,
            ):
                fields.append(ast.keyword(arg=name, value=validator))
            case _:
                raise ValueError('Expected an explicitly typed lambda default')
    if not fields:
        raise ValueError('Expected nonempty default policy')
    normalized = ast.AnnAssign(
        target=binding.target,
        annotation=binding.annotation,
        simple=1,
        value=ast.Call(func=constructor, args=[], keywords=fields),
    )
    return policy_members(normalized)

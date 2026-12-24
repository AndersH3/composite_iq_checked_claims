"""Resolve canonical local Deal policy records without evaluating source.

Extract the original lambda nodes from frozen keyword and tuple records.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import ast
from collections.abc import Callable
from typing import Final, NamedTuple, cast

import deal

# A policy is a frozen typed record of individually named validators.
# Recognize only its canonical, source-visible constructor. Each assertion
# below is an independent structural or preservation obligation.
type _PolicyMembersCombinedCheck1 = Callable[[object], bool | str]
type _PolicyMembersCombinedCheck2 = Callable[[ast.AnnAssign], bool | str]
type _PolicyMembersCombinedCheck3 = Callable[
    [ast.AnnAssign, dict[str, ast.Lambda]], bool | str,
]


class DealPolicyPolicyMembersCombined(NamedTuple):
    """Typed immutable validators for policy."""

    pre_node: _PolicyMembersCombinedCheck1
    pre_target: _PolicyMembersCombinedCheck2
    pre_final: _PolicyMembersCombinedCheck2
    pre_type: _PolicyMembersCombinedCheck2
    pre_constructor: _PolicyMembersCombinedCheck2
    pre_keywords_only: _PolicyMembersCombinedCheck2
    pre_nonempty: _PolicyMembersCombinedCheck2
    pre_field_names: _PolicyMembersCombinedCheck2
    pre_distinct_fields: _PolicyMembersCombinedCheck2
    pre_lambdas: _PolicyMembersCombinedCheck2
    post_mapping: _PolicyMembersCombinedCheck1
    post_values: Callable[[dict[str, ast.Lambda]], bool | str]
    ensure_order: _PolicyMembersCombinedCheck3
    ensure_identity: _PolicyMembersCombinedCheck3
    ensure_count: _PolicyMembersCombinedCheck3


_DEAL_ARGS_COV_05_COMBINED: Final[
    tuple[
        _PolicyMembersCombinedCheck1,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck2,
        _PolicyMembersCombinedCheck1,
        Callable[[dict[str, ast.Lambda]], bool | str],
        _PolicyMembersCombinedCheck3,
        _PolicyMembersCombinedCheck3,
        _PolicyMembersCombinedCheck3,
    ]
] = (
    # pre_node
    lambda statement: isinstance(statement, ast.AnnAssign),
    # pre_target
    lambda statement: (
        isinstance(statement.target, ast.Name)
        and statement.target.id.startswith('_DEAL_POLICY_')
    ),
    # pre_final
    lambda statement: (
        isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.value, ast.Name)
        and (statement.annotation.value.id == 'Final')
    ),
    # pre_type
    lambda statement: (
        isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.slice, ast.Name)
        and statement.annotation.slice.id.startswith('DealPolicy')
    ),
    # pre_constructor
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Name)
        and isinstance(statement.annotation, ast.Subscript)
        and isinstance(statement.annotation.slice, ast.Name)
        and (statement.value.func.id == statement.annotation.slice.id)
    ),
    # pre_keywords_only
    lambda statement: (
        isinstance(statement.value, ast.Call) and (not statement.value.args)
    ),
    # pre_nonempty
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and bool(statement.value.keywords)
    ),
    # pre_field_names
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and all(
            kw.arg is not None
            and kw.arg.isidentifier()
            and (not kw.arg.startswith('_'))
            for kw in statement.value.keywords
        )
    ),
    # pre_distinct_fields
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and len({kw.arg for kw in statement.value.keywords})
        == len(statement.value.keywords)
    ),
    # pre_lambdas
    lambda statement: (
        isinstance(statement.value, ast.Call)
        and all(
            isinstance(kw.value, ast.Lambda) for kw in statement.value.keywords
        )
    ),
    # post_mapping
    lambda result: isinstance(result, dict),
    # post_values
    lambda result: all(
        isinstance(cast(object, value), ast.Lambda)
        for value in result.values()
    ),
    # ensure_order
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and tuple(result) == tuple(kw.arg for kw in statement.value.keywords)
    ),
    # ensure_identity
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and all(
            kw.arg is not None and result.get(kw.arg) is kw.value
            for kw in statement.value.keywords
        )
    ),
    # ensure_count
    lambda statement, result: (
        isinstance(statement.value, ast.Call)
        and len(result) == len(statement.value.keywords)
    ),
)


_DEAL_POLICY_COV_05: Final[DealPolicyPolicyMembersCombined] = (
    DealPolicyPolicyMembersCombined(*_DEAL_ARGS_COV_05_COMBINED)
)


# Contract: Before call: statement is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_COV_05.pre_node)
# Contract: Before call: (statement.target is an instance of ast.Name; and
#   statement.target.id starts with '_DEAL_POLICY_').
@deal.pre(_DEAL_POLICY_COV_05.pre_target)
# Contract: Before call: (statement.annotation is an instance of ast.Subscript;
#   and statement.annotation.value is an instance of ast.Name; and
#   statement.annotation.value.id equals 'Final').
@deal.pre(_DEAL_POLICY_COV_05.pre_final)
# Contract: Before call: (statement.annotation is an instance of ast.Subscript;
#   and statement.annotation.slice is an instance of ast.Name; and
#   statement.annotation.slice.id starts with 'DealPolicy').
@deal.pre(_DEAL_POLICY_COV_05.pre_type)
# Contract: Before call: (statement.value is an instance of ast.Call; and
#   statement.value.func is an instance of ast.Name; and statement.annotation
#   is an instance of ast.Subscript; and statement.annotation.slice is an
#   instance of ast.Name; and statement.value.func.id equals
#   statement.annotation.slice.id).
@deal.pre(_DEAL_POLICY_COV_05.pre_constructor)
# Contract: Before call: (statement.value is an instance of ast.Call; and it is
#   not the case that statement.value.args is truthy).
@deal.pre(_DEAL_POLICY_COV_05.pre_keywords_only)
# Contract: Before call: (statement.value is an instance of ast.Call; and
#   statement.value.keywords is truthy (nonempty or nonzero)).
@deal.pre(_DEAL_POLICY_COV_05.pre_nonempty)
# Contract: Before call: (statement.value is an instance of ast.Call; and for
#   every kw in statement.value.keywords, (kw.arg is not identical to None; and
#   kw.arg is a valid identifier; and it is not the case that kw.arg starts
#   with '_')).
@deal.pre(_DEAL_POLICY_COV_05.pre_field_names)
# Contract: Before call: (statement.value is an instance of ast.Call; and the
#   number of items in {kw.arg for kw in statement.value.keywords} equals the
#   number of items in statement.value.keywords).
@deal.pre(_DEAL_POLICY_COV_05.pre_distinct_fields)
# Contract: Before call: (statement.value is an instance of ast.Call; and for
#   every kw in statement.value.keywords, kw.value is an instance of
#   ast.Lambda).
@deal.pre(_DEAL_POLICY_COV_05.pre_lambdas)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_COV_05.post_mapping)
# Contract: On return: for every value in the values of result, value is an
#   instance of ast.Lambda.
@deal.post(_DEAL_POLICY_COV_05.post_values)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and tuple(result) equals tuple((kw.arg for kw in
#   statement.value.keywords))).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_order)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and for every kw in statement.value.keywords, (kw.arg is not identical to
#   None; and result.get(kw.arg) is identical to kw.value)).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_identity)
# Contract: Input/output relation: (statement.value is an instance of ast.Call;
#   and the number of items in result equals the number of items in
#   statement.value.keywords).
@deal.ensure(_DEAL_POLICY_COV_05.ensure_count)
# Contract: Permit only these exception types to escape: ValueError, TypeError.
@deal.raises(ValueError, TypeError)
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
def policy_members(statement: ast.AnnAssign) -> dict[str, ast.Lambda]:
    """Extract the exact lambdas from a canonical immutable policy binding.

    Validate the full constructor shape even with runtime contracts disabled.
    Keep the original nodes and insertion order, never execute the policy
    constructor or evaluate its predicates during structural inspection.
    Malformed or ambiguous policy declarations cannot count as coverage.
    """
    target, annotation, call = (
        statement.target, statement.annotation, statement.value,
    )
    if (
        not isinstance(target, ast.Name)
        or not target.id.startswith('_DEAL_POLICY_')
        or not isinstance(annotation, ast.Subscript)
        or not isinstance(annotation.value, ast.Name)
        or annotation.value.id != 'Final'
    ):
        raise ValueError('Expected a canonical immutable Deal policy')
    if (
        not isinstance(annotation.slice, ast.Name)
        or not annotation.slice.id.startswith('DealPolicy')
        or not isinstance(call, ast.Call)
        or not isinstance(call.func, ast.Name)
        or call.func.id != annotation.slice.id
    ):
        raise ValueError('Expected a canonical immutable Deal policy')
    if call.args or not call.keywords:
        raise ValueError('Expected a canonical immutable Deal policy')
    if (
        len({kw.arg for kw in call.keywords}) != len(call.keywords)
        or any(
            kw.arg is None or not kw.arg.isidentifier()
            or kw.arg.startswith('_') or not isinstance(kw.value, ast.Lambda)
            for kw in call.keywords
        )
    ):
        raise ValueError('Expected unique named lambda policy fields')
    # The preceding validation guarantees that the filters select every
    # keyword; the explicit narrowing also protects the typed boundary.
    return {
        kw.arg: kw.value for kw in call.keywords
        if kw.arg is not None and isinstance(kw.value, ast.Lambda)
    }


# The tuple boundary deliberately limits its input to three source statements:
# the typed record, its contextual tuple, and the immutable policy binding.
type _TuplePolicyMembersCombinedCheck1 = Callable[
    [ast.stmt, ast.stmt, ast.stmt], bool | str,
]
type _TuplePolicyMembersCombinedCheck2 = Callable[
    [dict[str, ast.Lambda]], bool | str,
]
type _TuplePolicyMembersCombinedCheck3 = Callable[
    [ast.stmt, ast.stmt, ast.stmt, dict[str, ast.Lambda]], bool | str,
]


class DealPolicyTuplePolicyMembersCombined(NamedTuple):
    """Validate the syntax and original-node identity of tuple policies.

    Relate validated field order and lambdas to their defining tuple.
    """

    pre_nodes: Callable[[object, object, object], bool | str]
    pre_record: _TuplePolicyMembersCombinedCheck1
    pre_arguments: _TuplePolicyMembersCombinedCheck1
    pre_binding: _TuplePolicyMembersCombinedCheck1
    post_mapping: Callable[[object], bool | str]
    post_names: _TuplePolicyMembersCombinedCheck2
    post_unique: _TuplePolicyMembersCombinedCheck2
    post_nonempty: _TuplePolicyMembersCombinedCheck2
    post_values: _TuplePolicyMembersCombinedCheck2
    ensure_fields: _TuplePolicyMembersCombinedCheck3
    ensure_length: _TuplePolicyMembersCombinedCheck3
    ensure_identity: _TuplePolicyMembersCombinedCheck3
    ensure_annotations: _TuplePolicyMembersCombinedCheck3


_DEAL_ARGS_TUPLE_AUDIT_COMBINED: Final[
    tuple[
        Callable[[object, object, object], bool | str],
        _TuplePolicyMembersCombinedCheck1, _TuplePolicyMembersCombinedCheck1,
        _TuplePolicyMembersCombinedCheck1, Callable[[object], bool | str],
        _TuplePolicyMembersCombinedCheck2, _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck2, _TuplePolicyMembersCombinedCheck2,
        _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3, _TuplePolicyMembersCombinedCheck3,
        _TuplePolicyMembersCombinedCheck3,
    ]
] = (
    # pre_nodes
    lambda record, arguments, binding: all(
        isinstance(node, ast.stmt) for node in (record, arguments, binding)
    ),
    # pre_record
    lambda record, arguments, binding: isinstance(record, ast.ClassDef),
    # pre_arguments
    lambda record, arguments, binding: isinstance(arguments, ast.AnnAssign),
    # pre_binding
    lambda record, arguments, binding: isinstance(binding, ast.AnnAssign),
    # post_mapping
    lambda result: isinstance(result, dict),
    # post_names
    lambda result: all(
        name.isidentifier() and (not name.startswith('_')) for name in result
    ),
    # post_unique
    lambda result: len({id(node) for node in result.values()}) == len(result),
    # post_nonempty: a mapping is truthy exactly when it contains keys.
    lambda result: bool(result.keys()),
    # post_values
    lambda result: all(
        isinstance(cast(object, node), ast.Lambda) for node in result.values()
    ),
    # ensure_fields
    lambda record, arguments, binding, result: (
        isinstance(record, ast.ClassDef)
        and tuple(result)
        == tuple(
            field.target.id
            for field in record.body
            if isinstance(field, ast.AnnAssign)
            and isinstance(field.target, ast.Name)
        )
    ),
    # ensure_length
    lambda record, arguments, binding, result: (
        isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.value, ast.Tuple)
        and (len(arguments.value.elts) == len(result))
    ),
    # ensure_identity
    lambda record, arguments, binding, result: (
        isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.value, ast.Tuple)
        and all(
            (
                left is right
                for left, right in zip(
                    result.values(), arguments.value.elts, strict=True,
                )
            ),
        )
    ),
    # ensure_annotations
    lambda record, arguments, binding, result: (
        isinstance(record, ast.ClassDef)
        and isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.annotation, ast.Subscript)
        and isinstance(arguments.annotation.slice, ast.Subscript)
        and isinstance(arguments.annotation.slice.slice, ast.Tuple)
        and (
            tuple(
                ast.dump(field.annotation)
                for field in record.body
                if isinstance(field, ast.AnnAssign)
            )
            == tuple(
                ast.dump(item)
                for item in arguments.annotation.slice.slice.elts
            )
        )
    ),
)


_DEAL_POLICY_TUPLE_AUDIT: Final[DealPolicyTuplePolicyMembersCombined] = (
    DealPolicyTuplePolicyMembersCombined(*_DEAL_ARGS_TUPLE_AUDIT_COMBINED)
)


# Contract: Before call: for every node in (record, arguments, binding), node
#   is an instance of ast.stmt.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_nodes)
# Contract: Before call: record is an instance of ast.ClassDef.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_record)
# Contract: Before call: arguments is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_arguments)
# Contract: Before call: binding is an instance of ast.AnnAssign.
@deal.pre(_DEAL_POLICY_TUPLE_AUDIT.pre_binding)
# Contract: On return: result is an instance of dict.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_mapping)
# Contract: On return: for every name in result, (name is a valid identifier;
#   and it is not the case that name starts with '_').
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_names)
# Contract: On return: the number of items in {id(node) for node in
#   result.values()} equals the number of items in result.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_unique)
# Contract: On return: the predicate mapping contains at least one key.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_nonempty)
# Contract: On return: for every node in the values of result, node is an
#   instance of ast.Lambda.
@deal.post(_DEAL_POLICY_TUPLE_AUDIT.post_values)
# Contract: Input/output relation: (record is an instance of ast.ClassDef; and
#   tuple(result) equals tuple((field.target.id for field in record.body if
#   isinstance(field, ast.AnnAssign) and isinstance(field.target, ast.Name)))).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_fields)
# Contract: Input/output relation: (arguments is an instance of ast.AnnAssign;
#   and arguments.value is an instance of ast.Tuple; and the number of items in
#   arguments.value.elts equals the number of items in result).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_length)
# Contract: Input/output relation: (arguments is an instance of ast.AnnAssign;
#   and arguments.value is an instance of ast.Tuple; and for every (left,
#   right) in zip(result.values(), arguments.value.elts, strict=True), left is
#   identical to right).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_identity)
# Contract: Input/output relation: (record is an instance of ast.ClassDef; and
#   arguments is an instance of ast.AnnAssign; and arguments.annotation is an
#   instance of ast.Subscript; and arguments.annotation.slice is an instance of
#   ast.Subscript; and arguments.annotation.slice.slice is an instance of
#   ast.Tuple; and tuple((ast.dump(field.annotation) for field in record.body
#   if isinstance(field, ast.AnnAssign))) equals tuple((ast.dump(item) for item
#   in arguments.annotation.slice.slice.elts))).
@deal.ensure(_DEAL_POLICY_TUPLE_AUDIT.ensure_annotations)
# Contract: Permit only these exception types to escape: ValueError, TypeError.
@deal.raises(ValueError, TypeError)
# Contract: Allow only these declared Deal effects: import.
@deal.has('import')
def tuple_policy_members(
    record: ast.stmt, arguments: ast.stmt, binding: ast.stmt,
) -> dict[str, ast.Lambda]:
    """Inspect an immutable named tuple with an explicitly typed input tuple.

    Require the field schema, callable tuple annotations, argument order and
    constructor to correspond exactly. Never execute a constructor or infer
    a lambda's identity from its name. Unsupported syntax is rejected.
    """
    if not (
        isinstance(record, ast.ClassDef)
        and not record.decorator_list and not record.keywords
        and len(record.bases) == 1
        and isinstance(record.bases[0], ast.Name)
        and record.bases[0].id == 'NamedTuple'
        and isinstance(arguments, ast.AnnAssign)
        and isinstance(arguments.target, ast.Name)
        and arguments.target.id.startswith('_DEAL_ARGS_')
        and isinstance(arguments.value, ast.Tuple)
        and isinstance(binding, ast.AnnAssign)
        and isinstance(binding.value, ast.Call)
        and isinstance(binding.value.func, ast.Name)
        and binding.value.func.id == record.name
    ):
        raise ValueError('Expected a typed tuple Deal policy')
    # The annotation is checked structurally; no callable type is evaluated.
    annotation = arguments.annotation
    if not (
        isinstance(annotation, ast.Subscript)
        and isinstance(annotation.value, ast.Name)
        and annotation.value.id == 'Final'
        and isinstance(annotation.slice, ast.Subscript)
        and isinstance(annotation.slice.value, ast.Name)
        and annotation.slice.value.id == 'tuple'
        and isinstance(annotation.slice.slice, ast.Tuple)
    ):
        raise ValueError('Expected a Final fixed tuple annotation')
    fields = [
        field for field in record.body if isinstance(field, ast.AnnAssign)
    ]
    if not (
        len(fields) == len(record.body) - 1
        and ast.get_docstring(record)
        and all(
            isinstance(field.target, ast.Name)
            and field.value is None for field in fields
        )
        and len(fields) == len(arguments.value.elts)
        and len(fields) == len(annotation.slice.slice.elts)
    ):
        raise ValueError('Expected one lambda per declared record field')
    call = binding.value
    if not (
        len(call.args) == 1
        and isinstance(call.args[0], ast.Starred)
        and isinstance(call.args[0].value, ast.Name)
        and call.args[0].value.id == arguments.target.id
        and not call.keywords
        and all(
            ast.dump(field.annotation) == ast.dump(item)
            for field, item in zip(
                fields, annotation.slice.slice.elts, strict=True,
            )
        )
    ):
        raise ValueError('Tuple policy binding or annotation mismatch')
    # Reuse the rigorously checked keyword policy syntax without cloning or
    # evaluating any lambda. The synthetic call preserves original identities.
    normalized = ast.AnnAssign(
        target=binding.target, annotation=binding.annotation, simple=1,
        value=ast.Call(
            func=call.func, args=[],
            keywords=[
                ast.keyword(arg=field.target.id, value=validator)
                for field, validator in zip(
                    fields, arguments.value.elts, strict=True,
                )
                if isinstance(field.target, ast.Name)
            ],
        ),
    )
    return policy_members(normalized)


# Typed predicates for audit_file; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.

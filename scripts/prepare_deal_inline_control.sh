#!/usr/bin/env bash
# Reconstruct the inline Deal plugin probe from the maintained division fixture.
# Anders Hellström; AI-assisted verification tooling. Only scratch files change.
set -euo pipefail
python=$1
fixture=$2
target=$3
"$python" - "$fixture" "$target" <<'PY'
"""Rebuild inline validator controls without changing executable predicates."""
import ast
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
if source.resolve() == target.resolve():
    raise SystemExit("Refusing to overwrite the maintained fixture")
tree = ast.parse(source.read_bytes(), filename=str(source))
bindings = {
    node.target.id: node.value
    for node in tree.body
    if isinstance(node, ast.AnnAssign)
    and isinstance(node.target, ast.Name)
    and isinstance(node.annotation, ast.Subscript)
    and isinstance(node.annotation.value, ast.Name)
    and node.annotation.value.id == "Final"
    and isinstance(node.value, ast.Lambda)
}
# Independently resolve canonical immutable policy records. The full
# tracked coverage audit and native Deal linter remain separate checks.
policies = {}
policy_types = set()
for node in tree.body:
    if not (isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id.startswith("_DEAL_POLICY_")):
        continue
    annotation, call = node.annotation, node.value
    if not (isinstance(annotation, ast.Subscript)
            and isinstance(annotation.value, ast.Name)
            and annotation.value.id == "Final"
            and isinstance(annotation.slice, ast.Name)
            and annotation.slice.id.startswith("DealPolicy")
            and isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == annotation.slice.id
            and not call.args and call.keywords):
        raise SystemExit("Malformed immutable Deal policy in division fixture")
    name, class_name = node.target.id, annotation.slice.id
    classes = [candidate for candidate in tree.body
               if isinstance(candidate, ast.ClassDef)
               and candidate.name == class_name]
    if (name in policies or class_name in policy_types or len(classes) != 1
            or classes[0].lineno >= node.lineno):
        raise SystemExit("Ambiguous immutable Deal policy in division fixture")
    record = classes[0]
    # Permit either canonical immutable record representation; refuse
    # arbitrary base classes, custom constructors, or executable members.
    frozen = (not record.bases and not record.keywords
              and [ast.unparse(d) for d in record.decorator_list]
                  == ["dataclass(frozen=True, slots=True)"])
    tuple_record = (not record.keywords and not record.decorator_list
                    and [ast.unparse(b) for b in record.bases] == ["NamedTuple"])
    if not (frozen or tuple_record):
        raise SystemExit("Expected immutable predicate-only record")
    fields = record.body[1:] if ast.get_docstring(record) else record.body
    if not all(isinstance(field, ast.AnnAssign)
               and isinstance(field.target, ast.Name)
               and field.value is None for field in fields):
        raise SystemExit("Unexpected executable member in policy record")
    members = {kw.arg: kw.value for kw in call.keywords}
    names = [field.target.id for field in fields]
    if (len(members) != len(call.keywords) or len(names) != len(set(names))
            or list(members) != names
            or not all(isinstance(key, str) and key.isidentifier()
                       and not key.startswith("_")
                       and isinstance(value, ast.Lambda)
                       for key, value in members.items())):
        raise SystemExit("Missing, duplicate or non-lambda policy member")
    policies[name] = members
    policy_types.add(class_name)

used = set()
used_members = set()
for node in tree.body:
    if not isinstance(node, ast.FunctionDef):
        continue
    for decorator in node.decorator_list:
        if not (isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and isinstance(decorator.func.value, ast.Name)
                and decorator.func.value.id == "deal"
                and decorator.func.attr in {"pre", "post", "ensure"}):
            continue
        if not decorator.args:
            raise SystemExit("Missing positional validator in division fixture")
        validator = decorator.args[0]
        if isinstance(validator, ast.Name):
            if validator.id not in bindings:
                raise SystemExit(f"Unresolved validator: {validator.id}")
            decorator.args[0] = bindings[validator.id]
            used.add(validator.id)
        elif (isinstance(validator, ast.Attribute)
              and isinstance(validator.value, ast.Name)):
            name, member = validator.value.id, validator.attr
            if name not in policies or member not in policies[name]:
                raise SystemExit(f"Unresolved policy member: {name}.{member}")
            decorator.args[0] = policies[name][member]
            used_members.add((name, member))
        if not isinstance(decorator.args[0], ast.Lambda):
            raise SystemExit("Unexpected non-lambda validator in division fixture")

if used != set(bindings):
    raise SystemExit("Unreferenced named predicate in division fixture")
if used_members != {(name, member) for name, members in policies.items()
                    for member in members}:
    raise SystemExit("Unreferenced immutable policy member in division fixture")
# The reconstructed inline decorators now own the complete original lambdas.
# Remove only the resolved declarations; preserve every function and effect.
removed = used | set(policies) | policy_types
tree.body = [
    node for node in tree.body
    if not ((isinstance(node, ast.AnnAssign)
             and isinstance(node.target, ast.Name)
             and node.target.id in removed)
            or (isinstance(node, ast.ClassDef) and node.name in policy_types))
]
# Fail closed if a removed predicate is still referenced by executable code.
if any(isinstance(node, ast.Name) and node.id in removed
       for node in ast.walk(tree)):
    raise SystemExit("Named predicate has a non-decorator reference")
rendered = ast.unparse(tree) + "\n"
compile(rendered, str(target), "exec")
if ast.dump(ast.parse(rendered)) != ast.dump(tree):
    raise SystemExit("Inline control AST round trip failed")
target.write_text(rendered, encoding="utf-8")
PY

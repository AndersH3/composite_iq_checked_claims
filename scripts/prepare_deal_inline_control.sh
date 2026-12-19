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
used = set()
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
        if not isinstance(decorator.args[0], ast.Lambda):
            raise SystemExit("Unexpected non-lambda validator in division fixture")

if used != set(bindings):
    raise SystemExit("Unreferenced named predicate in division fixture")
# The reconstructed inline decorators now own the complete original lambdas.
# Remove only the resolved declarations; preserve every function and effect.
tree.body = [
    node for node in tree.body
    if not (isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id in used)
]
# Fail closed if a removed predicate is still referenced by executable code.
if any(isinstance(node, ast.Name) and node.id in used for node in ast.walk(tree)):
    raise SystemExit("Named predicate has a non-decorator reference")
rendered = ast.unparse(tree) + "\n"
compile(rendered, str(target), "exec")
if ast.dump(ast.parse(rendered)) != ast.dump(tree):
    raise SystemExit("Inline control AST round trip failed")
target.write_text(rendered, encoding="utf-8")
PY

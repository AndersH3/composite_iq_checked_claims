#!/usr/bin/env bash
# Prepare R71, R73, or R75 typed-validator batches for Anders Hellström.
# AI-assisted one-time migration; AST spans and inverse structural checks
# prevent the multiline extraction defect encountered in R68. No dependencies
# beyond Python 3.13 and Git; dry-run by default, no commits or pushes.
set -euo pipefail
python=${PYTHON:-.venv/bin/python}
exec "$python" - "$@" <<'PY'
"""Plan and optionally apply a source-preserving, one-time contract migration.

The maintained repository's runtime functions and contracts are not executed.
Every original and proposed file is compiled, and an inverse AST comparison
checks all executable nodes before the first write. No new Python functions
are generated. The existing Deal, Mypy and runtime gates remain mandatory.
"""
import argparse
import ast
from copy import deepcopy
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--apply', action='store_true', help='write verified candidates')
modes = parser.add_mutually_exclusive_group()
modes.add_argument('--remaining', action='store_true',
                   help='R73: remaining eligible predicates, excluding defaulted lambdas')
modes.add_argument('--bound-defaults', action='store_true',
                   help='R75: typed short-signature validators for defaulted functions')
parser.add_argument('--base', help='exact source baseline (default: corresponding validated round)')
options = parser.parse_args()
if options.base is None:
    options.base = ('554dc556cd0d7351e4db5f8e4af366f284ae1c79' if options.bound_defaults
                    else '857e00c050765fe4900b922000065444518c7207' if options.remaining
                    else '538e0caf42bede77df2e7f7859036399d306f55d')
root = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'],
                                    text=True).strip())
paths = (
    'reporting/simulate.py',
    'analyses/iq-test-differences/simulate.py',
    'reporting/rebuild_proofs.py',
    'reporting/provenance.py',
    'tests/test_dask_simulations.py',
    'verification/check_contract_coverage.py',
    'verification/check_static_lint.py',
    'verification/deal_lint_compat.py',
)
if options.remaining:
    # Preserve the deliberately failing inline fixture as an independent
    # control. Its source stays in the normal complete analyzer inventory.
    paths = (
        'analyses/towers-multiple-test-admissions/scripts/verify_calculations.py',
        'library/python/moments.py',
        'library/python/numeric.py',
        'library/python/statistics.py',
        'reporting/assets.py',
        'reporting/simulate.py',
        'reporting/rebuild_proofs.py',
        'tests/conftest.py',
        'tests/test_numeric_contracts.py',
        'tests/test_dask_block_scale.py',
        'tests/test_sequential_arbitrary_n.py',
        'tests/test_static_lint_contracts.py',
        'tests/fixtures/nonzero_division_lint_probe.py',
    )
if options.bound_defaults:
    paths = (
        'analyses/towers-multiple-test-admissions/scripts/verify_calculations.py',
        'library/python/moments.py',
        'library/python/numeric.py',
        'library/python/statistics.py',
        'reporting/assets.py',
        'reporting/simulate.py',
        'reporting/rebuild_proofs.py',
    )
# Parse and compile the whole tracked Python inventory before transformation.
tracked = set(subprocess.check_output(['git', 'ls-files', '-z', '--', '*.py'],
                                     cwd=root).decode().split('\0')) - {''}
if not set(paths) <= tracked:
    raise SystemExit('Missing tracked migration targets')
for path in sorted(tracked):
    compile(root.joinpath(path).read_bytes(), path, 'exec')

proposals = {}
total_sites = total_parameters = total_functions = 0
for path in paths:
    original = root.joinpath(path).read_bytes()
    if original != subprocess.check_output(['git', 'show', f'{options.base}:{path}'], cwd=root):
        raise SystemExit(f'Refusing to modify source different from baseline: {path}')
    source = original.decode('utf-8')
    tree = ast.parse(source, filename=path)
    # AST columns are UTF-8 byte offsets. Use bytes for every edit, not
    # indentation or a guessed closing-parenthesis boundary.
    offsets = [0]
    for line in original.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names.update(node.name for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
    names.update(alias.asname or alias.name for node in ast.walk(tree)
                 if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names)
    generic_names = {node.targets[0].id for node in tree.body
                     if isinstance(node, ast.Assign) and len(node.targets) == 1
                     and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call)
                     and ast.unparse(node.value.func).split('.')[-1] in
                     {'TypeVar', 'ParamSpec', 'TypeVarTuple'}}
    edits = []
    bindings = {}
    replacement_lambdas = {}
    schemas = {}
    parameter_count = function_count = 0
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.returns is None or node.type_params:
            continue
        args = node.args
        if args.posonlyargs or args.vararg or args.kwarg:
            continue
        if options.bound_defaults:
            if not (args.defaults or any(x is not None for x in args.kw_defaults)):
                continue
            # Deal adds the result to the bound mapping for ensures.
            if any(arg.arg in {'_', 'result'} for arg in [*args.args, *args.kwonlyargs]):
                continue
        elif args.kwonlyargs or (args.defaults and not options.remaining):
            continue
        all_args = [*args.args, *args.kwonlyargs]
        if any(arg.annotation is None for arg in all_args):
            continue
        # TypeGuard is a function-return narrowing annotation, not a
        # runtime value type. Its actual result is bool. R72 can therefore
        # type the validator's result parameter as bool without changing
        # the protected function's TypeGuard annotation or its body.
        guard_return = (isinstance(node.returns, ast.Subscript)
                        and ast.unparse(node.returns.value) in {'TypeGuard', 'TypeIs'})
        return_annotation = (ast.Name(id='bool', ctx=ast.Load())
                             if options.remaining and guard_return else node.returns)
        annotations = [arg.annotation for arg in all_args] + [return_annotation]
        # Defer generic signatures and forward references. Keep the
        # original R71 eligibility behavior when --remaining is absent.
        if any(isinstance(part, ast.Constant) and isinstance(part.value, str)
               or isinstance(part, ast.Name) and part.id in generic_names | {'TypeGuard', 'TypeIs'}
               for annotation in annotations for part in ast.walk(annotation)):
            continue
        argument_names = [arg.arg for arg in all_args]
        argument_types = [ast.unparse(arg.annotation) for arg in all_args]
        return_type = ast.unparse(return_annotation)
        declarations = []
        for index, decorator in enumerate(node.decorator_list, 1):
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            if not isinstance(decorator.func.value, ast.Name) or decorator.func.value.id != 'deal':
                continue
            kind = decorator.func.attr
            if kind not in {'pre', 'post', 'ensure'} or not decorator.args:
                continue
            predicate = decorator.args[0]
            if not isinstance(predicate, ast.Lambda):
                continue
            parameters = predicate.args
            if options.bound_defaults:
                # Deal's one-underscore short signature binds the actual
                # protected function signature, including omitted defaults.
                # Migrate only exact signature matches, never infer defaults.
                if kind not in {'pre', 'ensure'}:
                    continue
                expected_args = deepcopy(args)
                for arg in [*expected_args.args, *expected_args.kwonlyargs]:
                    arg.annotation = None
                if kind == 'ensure':
                    expected_args.kwonlyargs.append(ast.arg(arg='result'))
                    expected_args.kw_defaults.append(None)
                if ast.dump(parameters) != ast.dump(expected_args):
                    continue
                fields = argument_names + (['result'] if kind == 'ensure' else [])
                field_types = argument_types + ([return_type] if kind == 'ensure' else [])
                # Exclude shadowed names, nested lambdas, assignment
                # expressions and existing underscore references. This
                # makes load-name replacement capture-free.
                if any(isinstance(part, (ast.Lambda, ast.NamedExpr))
                       or (isinstance(part, ast.Name)
                           and (part.id == '_' or (part.id in fields and not isinstance(part.ctx, ast.Load))))
                       for part in ast.walk(predicate.body)):
                    continue
                if not any(isinstance(part, ast.Name) and part.id in fields
                           for part in ast.walk(predicate.body)):
                    continue
                schema = f'_R75Bound_{node.name.lstrip("_")}_{kind}'
                name = f'_r75_check_{node.name.lstrip("_")}_{kind}_{index:02d}'
                if name in names or name in bindings or schema in names:
                    raise SystemExit(f'Bound predicate name collision: {path}: {name}')
                if schema not in schemas:
                    declaration = (f'class {schema}(TypedDict):\n'
                                   f'    """Exact bound {kind} argument record for {node.name}."""\n'
                                   + ''.join(f'    {field}: {typ}\n' for field, typ in zip(fields, field_types, strict=True))
                                   + '\n\n')
                    schemas[schema] = ast.parse(declaration).body[0]
                    declarations.append(declaration)
                # Substitute only free load occurrences of the original
                # parameters. Complete byte spans keep all other syntax.
                body_start = offsets[predicate.body.lineno - 1] + predicate.body.col_offset
                body_end = offsets[predicate.body.end_lineno - 1] + predicate.body.end_col_offset
                body = original[body_start:body_end]
                substitutions = [
                    (offsets[part.lineno - 1] + part.col_offset - body_start,
                     offsets[part.end_lineno - 1] + part.end_col_offset - body_start,
                     f'_[{part.id!r}]'.encode())
                    for part in ast.walk(predicate.body)
                    if isinstance(part, ast.Name) and part.id in fields
                ]
                if not substitutions:
                    continue
                for a, z, replacement in sorted(substitutions, reverse=True):
                    body = body[:a] + replacement + body[z:]
                expression = 'lambda _: (' + body.decode('utf-8') + '\n)'
                replacement_lambda = ast.parse(expression, mode='eval').body
                # Independently invert every generated mapping access.
                # Reject any change beyond parameter binding in the body.
                reverse_body = deepcopy(replacement_lambda.body)
                for parent in list(ast.walk(reverse_body)):
                    for field, child in ast.iter_fields(parent):
                        if isinstance(child, ast.Subscript) and isinstance(child.value, ast.Name) and child.value.id == '_':
                            if not isinstance(child.slice, ast.Constant) or child.slice.value not in fields:
                                raise SystemExit(f'Unexpected bound lookup: {path}: {name}')
                            setattr(parent, field, ast.Name(id=child.slice.value, ctx=ast.Load()))
                        elif isinstance(child, list):
                            for j, item in enumerate(child):
                                if isinstance(item, ast.Subscript) and isinstance(item.value, ast.Name) and item.value.id == '_':
                                    if not isinstance(item.slice, ast.Constant) or item.slice.value not in fields:
                                        raise SystemExit(f'Unexpected bound lookup: {path}: {name}')
                                    child[j] = ast.Name(id=item.slice.value, ctx=ast.Load())
                if isinstance(reverse_body, ast.Subscript) and isinstance(reverse_body.value, ast.Name) and reverse_body.value.id == '_':
                    if not isinstance(reverse_body.slice, ast.Constant) or reverse_body.slice.value not in fields:
                        raise SystemExit(f'Unexpected bound lookup: {path}: {name}')
                    reverse_body = ast.Name(id=reverse_body.slice.value, ctx=ast.Load())
                if ast.dump(reverse_body) != ast.dump(predicate.body):
                    raise SystemExit(f'Bound body inverse comparison failed: {path}: {name}')
                declarations.append(f'{name}: Final[Callable[[{schema}], bool | str]] = (\n'
                                    f'    {expression}\n)\n\n')
                bindings[name] = predicate
                replacement_lambdas[name] = replacement_lambda
                start = offsets[predicate.lineno - 1] + predicate.col_offset
                end = offsets[predicate.end_lineno - 1] + predicate.end_col_offset
                edits.append((start, end, name.encode()))
                parameter_count += len(fields)
                continue
            if (parameters.posonlyargs or parameters.kwonlyargs or parameters.vararg
                    or parameters.kwarg or parameters.defaults):
                continue
            expected = (['result'] if kind == 'post' else argument_names
                        if kind == 'pre' else [*argument_names, 'result'])
            types = ([return_type] if kind == 'post' else argument_types
                     if kind == 'pre' else [*argument_types, return_type])
            if not expected or [arg.arg for arg in parameters.args] != expected:
                continue
            # R35 established that the maintained Mypy rejects contextual
            # Callable typing of lambdas with positional defaults. Keep
            # their original inline form (filtered above). On a defaulted
            # protected function migrate only result-only postconditions:
            # their own signatures contain no defaulted input arguments.
            # Do not remove defaults or flatten keyword-only result names.
            if options.remaining and args.defaults and kind != 'post':
                continue
            prefix = '_r72_check_' if options.remaining else '_check_'
            name = f'{prefix}{node.name.lstrip("_")}_{kind}_{index:02d}'
            if name in names or name in bindings:
                raise SystemExit(f'Predicate name collision: {path}: {name}')
            start = offsets[predicate.lineno - 1] + predicate.col_offset
            end = offsets[predicate.end_lineno - 1] + predicate.end_col_offset
            expression = original[start:end].decode('utf-8')
            if ast.dump(ast.parse('(' + expression + '\n)', mode='eval').body) != ast.dump(predicate):
                raise SystemExit(f'Invalid expression span: {path}: {name}')
            declarations.append(f'{name}: Final[Callable[[{", ".join(types)}], bool | str]] = (\n'
                                f'    {expression}\n)\n\n')
            if predicate.args.defaults or predicate.args.kw_defaults:
                raise SystemExit(f'Unexpected defaulted migration: {path}: {name}')
            bindings[name] = predicate
            edits.append((start, end, name.encode()))
            parameter_count += len(expected)
        if declarations:
            function_count += 1
            start = offsets[node.decorator_list[0].lineno - 1]
            header = (f'# Typed predicates for {node.name}; input and result types mirror its signature.\n'
                      + ('# Deal binds defaults and keyword arguments into the exact short-signature record.\n'
                         if options.bound_defaults else
                         '# Preserve the complete original lambda and its runtime argument names.\n'))
            edits.append((start, start, (header + ''.join(declarations)).encode()))
    if not bindings:
        print(f'{path}: no eligible predicates')
        continue
    added_imports = []
    required_imports = [('collections.abc', 'Callable'), ('typing', 'Final')]
    if options.bound_defaults:
        required_imports.append(('typing', 'TypedDict'))
    for module, symbol in required_imports:
        if not any(isinstance(node, ast.ImportFrom) and node.module == module
                   and any(alias.name == symbol and alias.asname is None for alias in node.names)
                   for node in tree.body):
            if symbol in names:
                raise SystemExit(f'Import name collision: {path}: {symbol}')
            added_imports.append(f'from {module} import {symbol}\n')
    if added_imports:
        first_import = next(node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))
                            and not (isinstance(node, ast.ImportFrom) and node.module == '__future__'))
        start = offsets[first_import.lineno - 1]
        edits.append((start, start, ''.join(added_imports).encode()))
    candidate = original
    boundary = len(original)
    for start, end, replacement in sorted(edits, reverse=True):
        if not 0 <= start <= end <= boundary:
            raise SystemExit(f'Overlapping source edits: {path}')
        candidate = candidate[:start] + replacement + candidate[end:]
        boundary = start
    compile(candidate, path, 'exec')
    inverse = ast.parse(candidate, filename=path)
    inserted_imports = {ast.dump(ast.parse(line).body[0]) for line in added_imports}
    restored = set()
    retained = []
    for node in inverse.body:
        if isinstance(node, ast.ClassDef) and node.name in schemas:
            if ast.dump(node) != ast.dump(schemas[node.name]):
                raise SystemExit(f'Changed bound argument schema: {path}: {node.name}')
            continue
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in bindings:
            if ast.dump(node.value) != ast.dump(replacement_lambdas.get(node.target.id, bindings[node.target.id])):
                raise SystemExit(f'Changed validator expression: {path}: {node.target.id}')
            continue
        if ast.dump(node) in inserted_imports:
            inserted_imports.remove(ast.dump(node))
            continue
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and decorator.args and isinstance(decorator.args[0], ast.Name):
                    name = decorator.args[0].id
                    if name in bindings:
                        if name in restored:
                            raise SystemExit(f'Duplicate validator use: {path}: {name}')
                        decorator.args[0] = bindings[name]
                        restored.add(name)
        retained.append(node)
    inverse.body = retained
    if inserted_imports or restored != set(bindings) or ast.dump(inverse) != ast.dump(tree):
        raise SystemExit(f'Inverse AST comparison failed: {path}')
    proposals[path] = candidate
    total_sites += len(bindings)
    total_parameters += parameter_count
    total_functions += function_count
    print(f'{path}: {len(bindings)} validators, {parameter_count} parameters, {function_count} functions; AST verified')
if not proposals:
    raise SystemExit('No eligible predicates; refusing empty migration')
# Check again before writing: no partial migration on an AST validation failure.
for path in proposals:
    if root.joinpath(path).read_bytes() != subprocess.check_output(['git', 'show', f'{options.base}:{path}'], cwd=root):
        raise SystemExit(f'Source changed during planning: {path}')
print(f'Total: {total_sites} validators, {total_parameters} parameters, {total_functions} functions')
if options.apply:
    for path, candidate in proposals.items():
        root.joinpath(path).write_bytes(candidate)
    print('Applied AST-verified candidates. Run the complete verification gates before committing.')
else:
    print('Dry-run only; no files written. Use --apply to write the verified candidates.')
PY

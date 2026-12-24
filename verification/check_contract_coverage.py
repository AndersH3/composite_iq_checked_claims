#!/usr/bin/env python3
"""Audit at least fifteen distinct Deal contracts per named function.

Audit a minimum of fifteen distinct Deal contracts per named Python
function.
"""
import argparse
import ast
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

import deal

# Direct execution begins in verification/; resolve the repository-owned
# shared command adapter before importing it.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[1])
_INSERTED_PATH = _REPOSITORY_PATH not in sys.path
try:
    if _INSERTED_PATH:
        sys.path.insert(0, _REPOSITORY_PATH)
    from reporting.provenance import (
        CalledProcessError,
        SubprocessError,
        executable_path,
        run_captured_text,
    )
    from verification.contract_ast import (
        CONTRACTS,
        FunctionAudit,
        audit_function,
        is_contract,
        policy_members,
        tuple_policy_members,
    )
    from verification.default_policy_ast import default_policy_members
except ImportError:
    if _INSERTED_PATH:
        sys.path.remove(_REPOSITORY_PATH)
    raise

__all__ = [
    'ROOT', 'CONTRACTS', 'FunctionAudit', 'FileAudit', 'AuditArguments',
    'audit_file', 'audit_function', 'is_contract', 'python_files',
    'policy_members', 'tuple_policy_members', 'default_policy_members', 'main',
]

ROOT: Final[Path] = Path(__file__).resolve().parents[1]
MINIMUM_CONTRACTS = 15
# The independent executable-file floor applies to all tracked Python
# modules containing a named function, including tests and lint fixtures.
# Import-only modules have no callable boundary on which to hang a contract.
MINIMUM_FILE_CONTRACTS = 15
# The reporting target equals the mandatory per-function floor; a greater
# number of meaningful contracts is always allowed, never rejected.
TARGET_CONTRACTS = MINIMUM_CONTRACTS


class AuditArguments(argparse.Namespace):
    """Canonical repository root option shared by both audit CLIs."""

    root: Path


class CallableLocation(TypedDict):
    """Identify a missing or undocumented callable by name and source line."""

    name: str
    line: int


class FileAudit(TypedDict):
    """Complete structural coverage and documentation evidence for one file.

    The detailed callable records preserve the per-function minimum rule;
    the location-only lists identify missing contracts and documentation.
    All fields match the existing machine-readable JSON report schema.
    """

    path: str
    function_count: int
    missing: list[CallableLocation]
    module_documented: bool
    undocumented: list[CallableLocation]
    imports_deal: bool
    contract_count: int
    file_distinct_contract_count: int
    minimum_contracts: int
    minimum_file_contracts: int
    insufficient_file: bool
    function_contracts: list[FunctionAudit]
    insufficient: list[FunctionAudit]
    duplicated: list[FunctionAudit]


# Typed predicates retain the original lexical and AST identity checks.
type _ResolverInput = Callable[[ast.Module, set[str]], bool]
type _ResolverOutput = Callable[[ast.Module], bool]
type _ResolverRelation = Callable[[ast.Module, set[str], ast.Module], bool]


class DealPolicyResolveLocalContracts(NamedTuple):
    """Immutable validators for lexical contract predicate resolution."""

    pre_01: Callable[[object, set[str]], bool]
    pre_02: Callable[[ast.Module, object], bool]
    pre_03: _ResolverInput
    pre_04: _ResolverInput
    pre_05: _ResolverInput
    pre_06: _ResolverInput
    ensure_07: _ResolverRelation
    post_08: _ResolverOutput
    post_09: _ResolverOutput
    post_10: _ResolverOutput
    post_11: _ResolverOutput
    post_12: _ResolverOutput
    post_13: _ResolverOutput


_DEAL_ARGS_RESOLVE: Final[
    tuple[
        Callable[[object, set[str]], bool],
        Callable[[ast.Module, object], bool],
        _ResolverInput,
        _ResolverInput,
        _ResolverInput,
        _ResolverInput,
        _ResolverRelation,
        _ResolverOutput,
        _ResolverOutput,
        _ResolverOutput,
        _ResolverOutput,
        _ResolverOutput,
        _ResolverOutput,
    ]
] = (
    # pre_01
    (
        lambda tree, aliases: isinstance(tree, ast.Module)
    ),
    # pre_02
    (
        lambda tree, aliases: isinstance(aliases, set)
    ),
    # pre_03
    (
        lambda tree, aliases: all(alias.isidentifier() for alias in aliases)
    ),
    # pre_04
    (
        lambda tree, aliases: all(
            isinstance(cast(object, node), ast.stmt) for node in tree.body
        )
    ),
    # pre_05
    (
        lambda tree, aliases: all(node.lineno > 0 for node in tree.body)
    ),
    # pre_06
    (
        lambda tree, aliases: [node.lineno for node in tree.body]
        == sorted(node.lineno for node in tree.body)
    ),
    # ensure_07
    (
        lambda tree, aliases, result: result is tree
    ),
    # post_08
    (
        lambda result: isinstance(cast(object, result.body), list)
    ),
    # post_09
    (
        lambda result: all(node.lineno > 0 for node in result.body)
    ),
    # post_10
    (
        lambda result: all(
            node.name.isidentifier() for node in result.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
    ),
    # post_11
    lambda result: all(
        isinstance(cast(object, node.decorator_list), list)
        for node in result.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ),
    # post_12
    lambda result: all(
        isinstance(cast(object, decorator), ast.expr)
        for node in result.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        for decorator in node.decorator_list
    ),
    # post_13
    (
        lambda result: isinstance(cast(object, result.type_ignores), list)
    ),
)


_DEAL_POLICY_RESOLVE: Final[DealPolicyResolveLocalContracts] = (
    DealPolicyResolveLocalContracts(*_DEAL_ARGS_RESOLVE)
)


# The resolver accepts parsed modules, never imports the audited code, and
# changes only contract predicate references in preceding lexical scope.
# Contract: Require a parsed module rather than an arbitrary AST node.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_01)
# Contract: Input aliases must be the exact set accepted by the audit.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_02)
# Contract: Every alias must be a valid Python identifier.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_03)
# Contract: Top-level nodes must be statements from the parsed AST.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_04)
# Contract: Top-level source locations must be available.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_05)
# Contract: Source locations must occur in lexical order.
@deal.pre(_DEAL_POLICY_RESOLVE.pre_06)
# Contract: The original parsed module is returned, not a replacement.
@deal.ensure(_DEAL_POLICY_RESOLVE.ensure_07)
# Contract: Resolution must not remove the module's statement list.
@deal.post(_DEAL_POLICY_RESOLVE.post_08)
# Contract: All resulting top-level statements retain their source locations.
@deal.post(_DEAL_POLICY_RESOLVE.post_09)
# Contract: Each top-level callable must retain its name.
@deal.post(_DEAL_POLICY_RESOLVE.post_10)
# Contract: All top-level callables retain a decorator list.
@deal.post(_DEAL_POLICY_RESOLVE.post_11)
# Contract: Every resulting decorator remains an AST expression.
@deal.post(_DEAL_POLICY_RESOLVE.post_12)
# Contract: The module's type-ignore list must remain a list.
@deal.post(_DEAL_POLICY_RESOLVE.post_13)
# Contract: Preserve value and type failures from the structural policy audit.
@deal.raises(ValueError, TypeError)
# Contract: Permit AST helper imports but no external file or network I/O.
@deal.has('import')
def _resolve_local_contracts(
    tree: ast.Module, aliases: set[str],
) -> ast.Module:
    """Resolve local immutable policy references without importing source."""
    # Resolve the maintained module-level Final lambda predicates into
    # their original expressions before computing structural identity.
    # Only preceding, explicitly immutable bindings and direct top-level
    # decorators are in scope. Do not execute imports or guess nested
    # bindings; arbitrary Python semantic equivalence is not decidable here.
    named_predicates: dict[str, ast.Lambda] = {}
    policies: dict[str, dict[str, ast.Lambda]] = {}
    for index, statement in enumerate(tree.body):
        match statement:
            case ast.AnnAssign(
                target=ast.Name(id=name),
                annotation=ast.Subscript(value=ast.Name(id='Final')),
                value=ast.Lambda() as validator,
            ):
                named_predicates[name] = validator
            case ast.AnnAssign(target=ast.Name(id=name)) if name.startswith(
                '_DEAL_POLICY_',
            ):
                preceding = tree.body[index - 1] if index else statement
                # A directly preceding NamedTuple class supplies defaults.
                # Even malformed overrides must use the default-policy
                # checker rather than falling through to keyword validation.
                defaulted = (
                    isinstance(preceding, ast.ClassDef)
                    and isinstance(statement.value, ast.Call)
                    and isinstance(statement.value.func, ast.Name)
                    and statement.value.func.id == preceding.name
                    and any(
                        isinstance(field, ast.AnnAssign)
                        and field.value is not None for field in preceding.body
                    )
                )
                policies[name] = (
                    default_policy_members(preceding, statement)
                    if defaulted
                    else tuple_policy_members(
                        tree.body[index - 2] if index >= 2 else statement,
                        preceding, statement,
                    )
                    if isinstance(statement.value, ast.Call)
                    and statement.value.args
                    else default_policy_members(preceding, statement)
                    if isinstance(statement.value, ast.Call)
                    and not statement.value.keywords
                    else policy_members(statement)
                )
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                for decorator in statement.decorator_list:
                    if not (
                        isinstance(decorator, ast.Call)
                        and is_contract(decorator, aliases)
                        and decorator.args
                    ):
                        continue
                    predicate = decorator.args[0]
                    match predicate:
                        case ast.Name(id=name) if name in named_predicates:
                            decorator.args[0] = named_predicates[name]
                        case ast.Attribute(
                            value=ast.Name(id=name), attr=member,
                        ) if name.startswith('_DEAL_POLICY_'):
                            # Missing policy or member remains a hard failure.
                            if member not in policies.get(name, {}):
                                raise ValueError(
                                    'Unresolved Deal policy member',
                                )
                            decorator.args[0] = policies[name][member]
                        case _:
                            # Unrelated expressions are retained.
                            pass
            case _:
                # Nonbinding statements cannot introduce named validators.
                pass
    return tree


type _AuditFileCombinedCheck1 = Callable[[FileAudit], bool | str]


class DealPolicyAuditFileCombined(NamedTuple):
    """Typed immutable validators for audit file."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[Path], bool | str]
    post_03: _AuditFileCombinedCheck1
    post_06: _AuditFileCombinedCheck1
    post_07: _AuditFileCombinedCheck1
    post_08: _AuditFileCombinedCheck1
    post_09: _AuditFileCombinedCheck1
    post_10: _AuditFileCombinedCheck1
    post_11: _AuditFileCombinedCheck1
    post_12: _AuditFileCombinedCheck1
    post_13: _AuditFileCombinedCheck1
    post_14: _AuditFileCombinedCheck1
    post_15: _AuditFileCombinedCheck1


_DEAL_ARGS_COV_08_COMBINED: Final[
    tuple[
        Callable[[object], bool | str],
        Callable[[Path], bool | str],
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
        _AuditFileCombinedCheck1,
    ]
] = (
    # pre_01
    lambda path: isinstance(path, Path),
    # pre_02
    lambda path: path.suffix == '.py',
    # post_03
    lambda result: (
        result['function_count'] >= 0
        and isinstance(cast(object, result['missing']), list)
        and isinstance(cast(object, result['imports_deal']), bool)
        and (result['contract_count'] >= 0)
    ),
    # post_06
    lambda result: (
        result['function_count'] == len(result['function_contracts'])
    ),
    # post_07
    lambda result: (
        result['contract_count']
        == sum(row['contract_count'] for row in result['function_contracts'])
    ),
    # post_08
    lambda result: result['minimum_contracts'] == MINIMUM_CONTRACTS,
    # post_09
    lambda result: len(result['missing']) <= len(result['insufficient']),
    # post_10
    lambda result: len(result['duplicated']) <= result['function_count'],
    # post_11
    lambda result: (
        result['file_distinct_contract_count']
        == sum(
            row['distinct_contract_count']
            for row in result['function_contracts']
        )
    ),
    # post_12
    lambda result: (
        result['insufficient_file']
        == (
            result['function_count'] > 0
            and result['file_distinct_contract_count'] < MINIMUM_FILE_CONTRACTS
        )
    ),
    # post_13
    lambda result: all(
        row['line'] > 0 for row in result['function_contracts']
    ),
    # post_14
    lambda result: all(
        row['contract_count'] >= row['distinct_contract_count'] >= 0
        for row in result['function_contracts']
    ),
    # post_15
    lambda result: (
        len(result['insufficient'])
        == sum(
            row['distinct_contract_count'] < MINIMUM_CONTRACTS
            for row in result['function_contracts']
        )
    ),
)


_DEAL_POLICY_COV_08: Final[DealPolicyAuditFileCombined] = (
    DealPolicyAuditFileCombined(*_DEAL_ARGS_COV_08_COMBINED)
)


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_COV_08.pre_01)
# Contract: Before call: path.suffix equals '.py'.
@deal.pre(_DEAL_POLICY_COV_08.pre_02)
# Contract: On return: (result['function_count'] is at least 0; and
#   result['missing'] is an instance of list; and result['imports_deal'] is an
#   instance of bool; and result['contract_count'] is at least 0).
@deal.post(_DEAL_POLICY_COV_08.post_03)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   SyntaxError, TypeError.
@deal.raises(OSError, ValueError, SyntaxError, TypeError)
# Contract: Allow only these declared Deal effects: read, import.
@deal.has('read', 'import')
# These invariants protect the audit's quantitative claims rather than merely
# checking that its dictionary happens to have the expected field types.
# Contract: On return: result['function_count'] equals the number of items in
#   result['function_contracts'].
@deal.post(_DEAL_POLICY_COV_08.post_06)
# Contract: On return: result['contract_count'] equals the sum of
#   (row['contract_count'] for row in result['function_contracts']).
@deal.post(_DEAL_POLICY_COV_08.post_07)
# Contract: On return: result['minimum_contracts'] equals MINIMUM_CONTRACTS.
@deal.post(_DEAL_POLICY_COV_08.post_08)
# Contract: On return: the number of items in result['missing'] is at most the
#   number of items in result['insufficient'].
@deal.post(_DEAL_POLICY_COV_08.post_09)
# Contract: On return: the number of items in result['duplicated'] is at most
#   result['function_count'].
@deal.post(_DEAL_POLICY_COV_08.post_10)
# Contract: On return: result['file_distinct_contract_count'] equals the sum of
#   (row['distinct_contract_count'] for row in result['function_contracts']).
@deal.post(_DEAL_POLICY_COV_08.post_11)
# Contract: On return: result['insufficient_file'] equals
#   result['function_count'] > 0 and result['file_distinct_contract_count'] <
#   MINIMUM_FILE_CONTRACTS.
@deal.post(_DEAL_POLICY_COV_08.post_12)
# Contract: On return: for every row in result['function_contracts'],
#   row['line'] is greater than 0.
@deal.post(_DEAL_POLICY_COV_08.post_13)
# Contract: On return: for every row in result['function_contracts'],
#   row['contract_count'] is at least row['distinct_contract_count']; and
#   row['distinct_contract_count'] is at least 0.
@deal.post(_DEAL_POLICY_COV_08.post_14)
# Contract: On return: the number of items in result['insufficient'] equals the
#   sum of (row['distinct_contract_count'] < MINIMUM_CONTRACTS for row in
#   result['function_contracts']).
@deal.post(_DEAL_POLICY_COV_08.post_15)
def audit_file(path: Path) -> FileAudit:
    """Audit every named function in a Python module using its parsed AST.

    Count distinct Deal preconditions, postconditions, effects, and
    other validators.
    Expose missing, duplicated, and below-floor contracts without
    executing source code.
    Also audit module and function descriptions without loading the module.
    """
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    # The first AST statement must be an explanatory module docstring.
    # This includes package facades and test files with no named functions.
    purpose = ast.get_docstring(tree)
    module_documented = bool(purpose and len(purpose.split()) >= 6)
    aliases = {
        alias.asname or 'deal'
        for node in tree.body
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == 'deal'
    }
    _resolve_local_contracts(tree, aliases)
    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    function_contracts = [audit_function(node, aliases) for node in functions]
    missing: list[CallableLocation] = [
        {'name': row['name'], 'line': row['line']}
        for row in function_contracts
        if row['contract_count'] == 0
    ]
    insufficient = [
        row
        for row in function_contracts
        if row['distinct_contract_count'] < MINIMUM_CONTRACTS
    ]
    duplicated = [
        row for row in function_contracts if row['duplicate_contract_count']
    ]
    undocumented: list[CallableLocation] = [
        {'name': row['name'], 'line': row['line']}
        for row in function_contracts
        if not row['documented']
    ]
    distinct = sum(
        row['distinct_contract_count'] for row in function_contracts
    )
    # Count only distinct AST contract expressions *within each function*.
    # Identical-looking contracts on different callable boundaries are
    # different checks, whereas repeating one decorator is not progress.
    return {
        'path': str(path),
        'function_count': len(functions),
        'missing': missing,
        'module_documented': module_documented,
        'undocumented': undocumented,
        'imports_deal': bool(aliases),
        'contract_count': sum(
            row['contract_count'] for row in function_contracts
        ),
        'file_distinct_contract_count': distinct,
        'minimum_contracts': MINIMUM_CONTRACTS,
        'minimum_file_contracts': MINIMUM_FILE_CONTRACTS,
        'insufficient_file': bool(functions)
        and distinct < MINIMUM_FILE_CONTRACTS,
        'function_contracts': function_contracts,
        'insufficient': insufficient,
        'duplicated': duplicated,
    }


# Typed predicates for python_files; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
type _PythonFilesCombinedCheck1 = Callable[[Path], bool | str]
type _PythonFilesCombinedCheck2 = Callable[[list[Path]], bool | str]
type _PythonFilesCombinedCheck3 = Callable[[Path, list[Path]], bool | str]


class DealPolicyPythonFilesCombined(NamedTuple):
    """Typed immutable validators for python files."""

    pre_01: Callable[[object], bool | str]
    pre_02: _PythonFilesCombinedCheck1
    post_03: _PythonFilesCombinedCheck2
    post_06: _PythonFilesCombinedCheck2
    ensure_07: _PythonFilesCombinedCheck3
    post_08: _PythonFilesCombinedCheck2
    post_09: _PythonFilesCombinedCheck2
    ensure_10: _PythonFilesCombinedCheck3
    pre_11: _PythonFilesCombinedCheck1
    post_12: _PythonFilesCombinedCheck2
    ensure_13: _PythonFilesCombinedCheck3
    post_14: _PythonFilesCombinedCheck2
    post_15: _PythonFilesCombinedCheck2


_DEAL_ARGS_COV_10_COMBINED: Final[
    tuple[
        Callable[[object], bool | str],
        _PythonFilesCombinedCheck1,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck1,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck3,
        _PythonFilesCombinedCheck2,
        _PythonFilesCombinedCheck2,
    ]
] = (
    # pre_01
    lambda root: isinstance(root, Path),
    # pre_02
    lambda root: root.is_dir(),
    # post_03
    lambda result: (
        isinstance(cast(object, result), list)
        and len(result) > 0
        and (len(result) == len(set(result)))
        and all(p.suffix == '.py' for p in result)
    ),
    # post_06
    lambda result: result == sorted(result),
    # ensure_07
    lambda root, result: all(path.is_relative_to(root) for path in result),
    # post_08
    lambda result: all(path.is_file() for path in result),
    # post_09
    lambda result: all(not path.is_symlink() for path in result),
    # ensure_10
    lambda root, result: all(
        '..' not in path.relative_to(root).parts for path in result
    ),
    # pre_11
    lambda root: root.is_absolute(),
    # post_12
    lambda result: all(path.is_absolute() for path in result),
    # ensure_13
    lambda root, result: all(
        path.resolve().is_relative_to(root.resolve()) for path in result
    ),
    # post_14
    lambda result: all(path.parent.is_dir() for path in result),
    # post_15
    lambda result: all(path.resolve().is_file() for path in result),
)


_DEAL_POLICY_COV_10: Final[DealPolicyPythonFilesCombined] = (
    DealPolicyPythonFilesCombined(*_DEAL_ARGS_COV_10_COMBINED)
)


# Contract: Before call: root is an instance of Path.
@deal.pre(_DEAL_POLICY_COV_10.pre_01)
# Contract: Before call: root is an existing directory.
@deal.pre(_DEAL_POLICY_COV_10.pre_02)
# Contract: On return: (result is an instance of list; and the number of items
#   in result is greater than 0; and the number of items in result equals the
#   number of items in the set of result; and for every p in result, p.suffix
#   equals '.py').
@deal.post(_DEAL_POLICY_COV_10.post_03)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, TypeError, ValueError, SubprocessError.
@deal.raises(
    OSError, FileNotFoundError, TypeError, ValueError,
    SubprocessError,
)
# Contract: Allow only these declared Deal effects: read, syscall.
@deal.has('read', 'syscall')
# Enumerated code must be repository-relative, regular, non-symlink
# Python source and deterministic. A malicious or stale Git index must
# not silently introduce outside paths or missing files into the audit.
# Contract: On return: result equals the sorted items of result.
@deal.post(_DEAL_POLICY_COV_10.post_06)
# Contract: Input/output relation: for every path in result, path lies within
#   root.
@deal.ensure(_DEAL_POLICY_COV_10.ensure_07)
# Contract: On return: for every path in result, path is an existing file.
@deal.post(_DEAL_POLICY_COV_10.post_08)
# Contract: On return: for every path in result, it is not the case that path
#   is a symbolic link.
@deal.post(_DEAL_POLICY_COV_10.post_09)
# Contract: Input/output relation: for every path in result, '..' does not
#   belong to path.relative_to(root).parts.
@deal.ensure(_DEAL_POLICY_COV_10.ensure_10)
# Contract: Before call: root is an absolute path.
@deal.pre(_DEAL_POLICY_COV_10.pre_11)
# Contract: On return: for every path in result, path is an absolute path.
@deal.post(_DEAL_POLICY_COV_10.post_12)
# Contract: Input/output relation: for every path in result, the resolved path
#   of path lies within the resolved path of root.
@deal.ensure(_DEAL_POLICY_COV_10.ensure_13)
# Contract: On return: for every path in result, path.parent is an existing
#   directory.
@deal.post(_DEAL_POLICY_COV_10.post_14)
# Contract: On return: for every path in result, the resolved path of path is
#   an existing file.
@deal.post(_DEAL_POLICY_COV_10.post_15)
def python_files(root: Path) -> list[Path]:
    """Enumerate every relevant tracked Python file within the repository root.

    Use the Git index when present and a constrained local fallback otherwise.
    Reject empty inventories, path escapes, symlinks, and duplicate entries.
    """
    git = executable_path('git')
    try:
        output = run_captured_text(
            [
                str(git),
                '-C',
                str(root),
                'ls-files',
                '--cached',
                '--others',
                '--exclude-standard',
                '--',
                '*.py',
            ],
            cwd=None,
            timeout=15,
        ).stdout
    except CalledProcessError:
        # Support this computer10 workspace, which was authored through the
        # GitHub connector rather than a local checkout. CI uses Git's
        # inventory.
        ignored = {
            '.git',
            '.venv',
            '.venv-deal',
            'venv',
            '__pycache__',
            'obj',
            'obj-proof',
            'proof_obj',
            'bin',
        }
        paths = [
            p
            for p in root.rglob('*.py')
            if not ignored.intersection(p.relative_to(root).parts)
        ]
    else:
        paths = [root.joinpath(relative) for relative in output.splitlines()]
    paths = sorted(set(paths))
    if not paths:
        raise ValueError('Empty Python inventory cannot establish coverage')
    return paths


# Fixed repository paths used by zero-argument filesystem guards.
# Only paths are bound here; each Deal call still checks the
# current filesystem state through the bound pathlib method.
_CONTRACT_AUDITOR_PATH: Final[Path] = ROOT.joinpath(
    'verification',
    'check_contract_coverage.py',
)
_TEST_DIRECTORY: Final[Path] = ROOT.joinpath('tests')
_AGENT_POLICY_PATH: Final[Path] = ROOT.joinpath('AGENTS.md')


# Contract: Permit only these exception types to escape: SystemExit, OSError,
#   FileNotFoundError, ValueError, SyntaxError, TypeError, SubprocessError.
@deal.raises(
    SystemExit,
    OSError,
    FileNotFoundError,
    ValueError,
    SyntaxError,
    TypeError,
    SubprocessError,
)
# Contract: Allow only these declared Deal effects: read, stdout, stderr,
#   syscall, import.
@deal.has('read', 'stdout', 'stderr', 'syscall', 'import')
# Contract: Before call: sys.argv is an instance of list.
@deal.pre(lambda: isinstance(cast(object, sys.argv), list))
# Contract: Before call: for every argument in sys.argv, argument is an
#   instance of str.
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) for argument in sys.argv
    ),
)
# Contract: Before call: ROOT is an existing directory.
@deal.pre(ROOT.is_dir)
# Contract: Before call: (MINIMUM_CONTRACTS is an instance of int; and
#   MINIMUM_CONTRACTS is at least 15).
@deal.pre(
    lambda: isinstance(cast(object, MINIMUM_CONTRACTS), int)
    and MINIMUM_CONTRACTS >= 15,
)
# Contract: Before call: (MINIMUM_FILE_CONTRACTS is an instance of int; and
#   MINIMUM_FILE_CONTRACTS is at least MINIMUM_CONTRACTS).
@deal.pre(
    lambda: isinstance(cast(object, MINIMUM_FILE_CONTRACTS), int)
    and MINIMUM_FILE_CONTRACTS >= MINIMUM_CONTRACTS,
)
# Contract: Before call: (TARGET_CONTRACTS is an instance of int; and
#   TARGET_CONTRACTS is at least MINIMUM_CONTRACTS).
@deal.pre(
    lambda: isinstance(cast(object, TARGET_CONTRACTS), int)
    and TARGET_CONTRACTS >= MINIMUM_CONTRACTS,
)
# Contract: Before call: {'pre', 'post', 'ensure', 'raises', 'has'} is at most
#   CONTRACTS.
@deal.pre(lambda: {'pre', 'post', 'ensure', 'raises', 'has'} <= CONTRACTS)
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: _CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_CONTRACT_AUDITOR_PATH.is_file)
# Contract: Before call: _TEST_DIRECTORY is an existing directory.
@deal.pre(_TEST_DIRECTORY.is_dir)
# Contract: Before call: _AGENT_POLICY_PATH is an existing file.
@deal.pre(_AGENT_POLICY_PATH.is_file)
# Contract: Before call: (sys.argv is truthy (nonempty or nonzero); and
#   sys.argv[0] is an instance of str).
@deal.pre(
    lambda: bool(sys.argv) and isinstance(cast(object, sys.argv[0]), str),
)
# Contract: Before call: {'pre', 'post', 'ensure', 'raises', 'reason', 'has',
#   'pure', 'safe', 'inv', 'example', 'chain'} is at least CONTRACTS.
@deal.pre(
    lambda: {
        'pre',
        'post',
        'ensure',
        'raises',
        'reason',
        'has',
        'pure',
        'safe',
        'inv',
        'example',
        'chain',
    }
    >= CONTRACTS,
)
def main() -> None:
    """Run the fail-closed repository-wide Deal contract compliance audit.

    Report per-file and per-function coverage alongside the minimum
    distinct floor.
    Return nonzero on missing imports, duplicate contracts, or any
    below-floor function.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = AuditArguments()
    parser.parse_args(namespace=args)
    rows = [audit_file(path) for path in python_files(args.root)]
    # Import-only package entry points and compatibility facades contain
    # no subprograms and therefore have no Deal obligations to decorate.
    # A file with even one named function must still import Deal and
    # meet the full >=15 per-function contract floor; the negative fixture
    # tests this non-vacuous requirement.
    problems = [
        r
        for r in rows
        if r['insufficient']
        or r['insufficient_file']
        or r['duplicated']
        or r['undocumented']
        or not r['module_documented']
        or (
            r['function_count'] > 0
            and (not r['imports_deal'] or r['contract_count'] == 0)
        )
    ]
    report = {
        'python_files': len(rows),
        'named_functions': sum(r['function_count'] for r in rows),
        'deal_contracts': sum(r['contract_count'] for r in rows),
        'problems': problems,
        'minimum_contracts': MINIMUM_CONTRACTS,
        'minimum_file_contracts': MINIMUM_FILE_CONTRACTS,
        'files_below_minimum': sum(r['insufficient_file'] for r in rows),
        'files_without_purpose': sum(not r['module_documented'] for r in rows),
        'undocumented_functions': sum(len(r['undocumented']) for r in rows),
        'minimum_observed': min(
            row['distinct_contract_count']
            for r in rows
            for row in r['function_contracts']
        ),
        'complete': not problems,
    }
    contract_counts = [
        function['distinct_contract_count']
        for row in rows
        for function in row['function_contracts']
    ]
    report['target_contracts'] = TARGET_CONTRACTS
    report['functions_at_target'] = sum(
        count >= TARGET_CONTRACTS for count in contract_counts
    )
    report['functions_below_target'] = sum(
        count < TARGET_CONTRACTS for count in contract_counts
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

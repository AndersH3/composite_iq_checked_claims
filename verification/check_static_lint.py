#!/usr/bin/env python3
"""Lint every repository Python file and check the deliberate failing control.

Only the explicitly named negative fixture is expected to fail. Its diagnostic
is checked separately; no maintained implementation or test is exempted.
"""
import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from json import JSONDecodeError
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

import deal

# Use one canonical import for both direct script execution and pytest.
# Resolving the repository first avoids accidentally importing an unrelated
# top-level check_contract_coverage module from the environment.
# Keep data-path initialization separate from the conditional bootstrap.
_REPOSITORY_PATH = str(Path(__file__).resolve().parents[1])
with ExitStack() as _import_rollback:
    if _REPOSITORY_PATH not in sys.path:
        sys.path.insert(0, _REPOSITORY_PATH)
        _import_rollback.callback(sys.path.remove, _REPOSITORY_PATH)
    from reporting.provenance import (
        CalledProcessError,
        SubprocessError,
        TimeoutExpired,
        run_captured_text,
    )
    from verification.check_contract_coverage import (
        ROOT,
        AuditArguments,
        python_files,
    )
    # Keep the resolved root on success for later imports by Deal and Dask.
    # On failure, ExitStack restores a path inserted by this module only.
    _import_rollback.pop_all()

_REPOSITORY = Path(__file__).resolve().parents[1]

NEGATIVE_CONTROL = 'tests/fixtures/contract_negative_control.py'


class LintReport(TypedDict):
    """Native Deal invocation evidence, before diagnostic acceptance.

    Decoded JSON values remain untrusted objects until inspected. The
    command, paths, exit status and captured text have fixed types.
    """

    argv: list[str]
    paths: list[str]
    returncode: int
    stdout: str
    stderr: str
    diagnostics: list[object]


# Use the independently contracted and tested AST normalization helper
# for Deal 4.24.6. All 24+ source files still go through the full real linter;
# Bad synthetic AST source ranges are normalized before compilation; the
# grouped policy resolver returns the original lambda to the native rules.
# Resolve the repository-owned helper even when a regression test runs
# the real Deal linter in a disposable, out-of-tree temporary directory.
LINT_BOOTSTRAP = f"""\
import sys
# Deal evaluates concrete postconditions outside pytest. Resolve the
# repository-owned conftest, never a conftest in the inspected scratch root.
sys.path.insert(0, {str(ROOT.joinpath("tests"))!r})
sys.path.insert(0, {str(ROOT)!r})
from deal._cached_property import cached_property
from deal.linter._contract import Contract
from verification.deal_compile import (
    compile_fixed_locations, module_with_policy_context,
)
from verification.deal_lint_compat import resolve_policy_member
from deal._cli._main import main

Contract.module = cached_property(module_with_policy_context)
Contract.bytecode = cached_property(compile_fixed_locations)
Contract._resolve_name = staticmethod(resolve_policy_member)
raise SystemExit(main(sys.argv[1:]))
"""


# Typed predicates for lint_paths; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
type _LintPathsCombinedCheck1 = Callable[
    [Path, list[Path], LintReport], bool | str,
]
type _LintPathsCombinedCheck2 = Callable[[Path, list[Path]], bool | str]


class DealPolicyLintPathsCombined(NamedTuple):
    """Typed immutable validators for lint paths."""

    pre_01: Callable[[object, list[Path]], bool | str]
    pre_02: Callable[[Path, object], bool | str]
    post_03: Callable[[object], bool | str]
    ensure_06: _LintPathsCombinedCheck1
    ensure_07: _LintPathsCombinedCheck1
    ensure_08: _LintPathsCombinedCheck1
    pre_09: _LintPathsCombinedCheck2
    pre_10: _LintPathsCombinedCheck2
    pre_11: _LintPathsCombinedCheck2
    ensure_12: _LintPathsCombinedCheck1
    ensure_13: _LintPathsCombinedCheck1
    ensure_14: _LintPathsCombinedCheck1
    ensure_15: _LintPathsCombinedCheck1


_DEAL_ARGS_LINT_01_COMBINED: Final[
    tuple[
        Callable[[object, list[Path]], bool | str],
        Callable[[Path, object], bool | str],
        Callable[[object], bool | str],
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck2,
        _LintPathsCombinedCheck2,
        _LintPathsCombinedCheck2,
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck1,
        _LintPathsCombinedCheck1,
    ]
] = (
    # pre_01
    lambda root, paths: isinstance(root, Path),
    # pre_02
    lambda root, paths: (
        root.is_dir()
        and isinstance(paths, list)
        and bool(cast(Sequence[object], paths))
        and all(
            isinstance(path, Path)
            and path.is_file()
            and path.is_relative_to(root)
            and (path.suffix == '.py')
            for path in cast(Sequence[object], paths)
        )
    ),
    # post_03
    lambda result: (
        isinstance(result, dict)
        and isinstance(
            cast(Mapping[object, object], result)['returncode'], int,
        )
        and isinstance(cast(Mapping[object, object], result)['stdout'], str)
        and isinstance(cast(Mapping[object, object], result)['stderr'], str)
        and isinstance(
            cast(Mapping[object, object], result)['diagnostics'], list,
        )
        and bool(cast(Mapping[object, object], result)['paths'])
    ),
    # ensure_06
    lambda root, paths, result: (
        result['paths'] == [str(path.relative_to(root)) for path in paths]
    ),
    # ensure_07
    lambda root, paths, result: (
        result['argv']
        == [
            sys.executable,
            '-c',
            LINT_BOOTSTRAP,
            'lint',
            '--json',
            *result['paths'],
        ]
    ),
    # ensure_08
    lambda root, paths, result: all(
        isinstance(item, dict) for item in result['diagnostics']
    ),
    # pre_09
    lambda root, paths: root.is_absolute(),
    # pre_10
    lambda root, paths: all(path.is_absolute() for path in paths),
    # pre_11
    lambda root, paths: len(paths) == len(set(paths)),
    # ensure_12
    lambda root, paths, result: result['returncode'] >= 0,
    # ensure_13
    lambda root, paths, result: result['argv'][0] == sys.executable,
    # ensure_14
    lambda root, paths, result: (
        result['argv'][1:5] == ['-c', LINT_BOOTSTRAP, 'lint', '--json']
    ),
    # ensure_15
    lambda root, paths, result: len(result['argv']) == 5 + len(paths),
)


_DEAL_POLICY_LINT_01: Final[DealPolicyLintPathsCombined] = (
    DealPolicyLintPathsCombined(*_DEAL_ARGS_LINT_01_COMBINED)
)


# Contract: Before call: root is an instance of Path.
@deal.pre(_DEAL_POLICY_LINT_01.pre_01)
# Contract: Before call: (root is an existing directory; and paths is an
#   instance of list; and paths is truthy (nonempty or nonzero); and for every
#   path in paths, (path is an instance of Path; and path is an existing file;
#   and path lies within root; and path.suffix equals '.py')).
@deal.pre(_DEAL_POLICY_LINT_01.pre_02)
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['returncode'] is an instance of int; and
#   cast(Mapping[object, object], result)['stdout'] is an instance of str; and
#   cast(Mapping[object, object], result)['stderr'] is an instance of str; and
#   cast(Mapping[object, object], result)['diagnostics'] is an instance of
#   list; and cast(Mapping[object, object], result)['paths'] is truthy
#   (nonempty or nonzero)).
@deal.post(_DEAL_POLICY_LINT_01.post_03)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   JSONDecodeError, TimeoutExpired.
@deal.raises(OSError, ValueError, JSONDecodeError, TimeoutExpired)
# Contract: Allow only these declared Deal effects: read, syscall.
@deal.has('read', 'syscall')
# Contract: Input/output relation: result['paths'] equals
#   [str(path.relative_to(root)) for path in paths].
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_06)
# Contract: Input/output relation: result['argv'] equals [sys.executable, '-c',
#   LINT_BOOTSTRAP, 'lint', '--json', *result['paths']].
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_07)
# Contract: Input/output relation: for every item in result['diagnostics'],
#   item is an instance of dict.
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_08)
# Contract: Before call: root is an absolute path.
@deal.pre(_DEAL_POLICY_LINT_01.pre_09)
# Contract: Before call: for every path in paths, path is an absolute path.
@deal.pre(_DEAL_POLICY_LINT_01.pre_10)
# Contract: Before call: the number of items in paths equals the number of
#   items in the set of paths.
@deal.pre(_DEAL_POLICY_LINT_01.pre_11)
# Contract: Input/output relation: result['returncode'] is at least 0.
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_12)
# Contract: Input/output relation: result['argv'][0] equals sys.executable.
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_13)
# Contract: Input/output relation: result['argv'][1:5] equals ['-c',
#   LINT_BOOTSTRAP, 'lint', '--json'].
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_14)
# Contract: Input/output relation: the number of items in result['argv'] equals
#   5 + len(paths).
@deal.ensure(_DEAL_POLICY_LINT_01.ensure_15)
def lint_paths(root: Path, paths: list[Path]) -> LintReport:
    """Run the full Deal linter with exact policy and AST location resolution.

    Invariants: each path is constrained by preconditions to remain under
    the requested root, and input order is retained in both the command line
    and returned report. Every nonblank stdout line must decode to a JSON
    object. Failed Deal lint exits are recorded, not suppressed; subprocess
    and JSON-decoding errors propagate through the declared exception contract.
    The runner does not silently exempt the deliberate negative fixture.
    """
    relative = [str(path.relative_to(root)) for path in paths]
    command = [
        sys.executable,
        '-c',
        LINT_BOOTSTRAP,
        'lint',
        '--json',
        *relative,
    ]
    try:
        process = run_captured_text(
            [*command], cwd=root, timeout=120,
        )
        code, stdout, stderr = (
            process.returncode,
            process.stdout,
            process.stderr,
        )
    except CalledProcessError as error:
        code = error.returncode
        # text=True requests strings, but the exception's public attributes
        # are dynamically typed. Reject an unexpected capture explicitly.
        captured_stdout: object = cast(object, error.stdout)
        captured_stderr: object = cast(object, error.stderr)
        if not isinstance(captured_stdout, str) or not isinstance(
            captured_stderr, str,
        ):
            raise ValueError(
                'Deal lint returned non-text subprocess output',
            ) from error
        stdout, stderr = captured_stdout, captured_stderr
    # Keep the already lint-accepted standard-library decoder interface.
    # The installed Deal static analyzer cannot validate json.loads here,
    # whereas this form has the same fail-closed JSON error behavior.
    diagnostics: list[object] = [
        json.JSONDecoder().decode(line)
        for line in stdout.splitlines()
        if line.strip()
    ]
    return {
        'argv': command,
        'paths': relative,
        'returncode': code,
        'stdout': stdout,
        'stderr': stderr,
        'diagnostics': diagnostics,
    }


# Typed predicates for accepted; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
# Runtime return-class validation must be able to inspect an arbitrary
# object.
# The exact dict and content-class guards precede the read-only mapping
# projections, so no decoded field is assumed to have a particular type.
type _AcceptedCombinedCheck1 = Callable[
    [LintReport, LintReport, bool], bool | str,
]


class DealPolicyAcceptedCombined(NamedTuple):
    """Typed immutable validators for accepted."""

    pre_01: Callable[[object, LintReport], bool | str]
    pre_02: Callable[[LintReport, LintReport], bool | str]
    post_03: Callable[[object], bool | str]
    ensure_06: _AcceptedCombinedCheck1
    ensure_07: _AcceptedCombinedCheck1
    ensure_08: _AcceptedCombinedCheck1
    ensure_09: _AcceptedCombinedCheck1
    ensure_10: _AcceptedCombinedCheck1
    ensure_11: _AcceptedCombinedCheck1
    ensure_12: _AcceptedCombinedCheck1
    ensure_13: _AcceptedCombinedCheck1
    ensure_14: _AcceptedCombinedCheck1
    ensure_15: _AcceptedCombinedCheck1


_DEAL_ARGS_LINT_03_COMBINED: Final[
    tuple[
        Callable[[object, LintReport], bool | str],
        Callable[[LintReport, LintReport], bool | str],
        Callable[[object], bool | str],
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
        _AcceptedCombinedCheck1,
    ]
] = (
    # pre_01
    lambda positive, negative: isinstance(positive, dict),
    # pre_02
    lambda positive, negative: (
        isinstance(cast(object, negative), dict)
        and all(
            key in record
            for record in (positive, negative)
            for key in ('returncode', 'stdout', 'stderr', 'diagnostics')
        )
    ),
    # post_03
    lambda result: isinstance(result, bool),
    # ensure_06
    lambda positive, negative, result: (
        not result or positive['returncode'] == 0
    ),
    # ensure_07
    lambda positive, negative, result: (
        not result
        or (
            positive['stdout'] == ''
            and positive['stderr'] == ''
            and (positive['diagnostics'] == [])
        )
    ),
    # ensure_08
    lambda positive, negative, result: (
        not result or negative['returncode'] == 1
    ),
    # ensure_09
    lambda positive, negative, result: (
        not result
        or (negative['stderr'] == '' and len(negative['diagnostics']) == 1)
    ),
    # ensure_10
    lambda positive, negative, result: (
        not result
        or (
            len(negative['diagnostics']) == 1
            and isinstance(negative['diagnostics'][0], dict)
            and (
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'path',
                )
                == NEGATIVE_CONTROL
            )
            and (
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'code',
                )
                == 'DEL012'
            )
            and (
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'value',
                )
                == '-1'
            )
        )
    ),
    # ensure_11
    lambda positive, negative, result: (
        not result
        or (
            len(negative['diagnostics']) == 1
            and isinstance(negative['diagnostics'][0], dict)
            and (
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'text',
                )
                == 'post contract error'
            )
        )
    ),
    # ensure_12
    lambda positive, negative, result: (
        not result
        or (
            len(negative['diagnostics']) == 1
            and isinstance(negative['diagnostics'][0], dict)
            and isinstance(
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'content',
                ),
                str,
            )
            and (
                cast(
                    str,
                    cast(Mapping[object, object], negative['diagnostics'][0])[
                        'content'
                    ],
                ).strip()
                == 'return -1'
            )
        )
    ),
    # ensure_13
    lambda positive, negative, result: (
        not result or negative['stdout'].strip() != ''
    ),
    # ensure_14
    lambda positive, negative, result: (
        not result
        or (
            len(negative['diagnostics']) == 1
            and isinstance(negative['diagnostics'][0], dict)
            and isinstance(
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'content',
                ),
                str,
            )
        )
    ),
    # ensure_15
    lambda positive, negative, result: (
        not result
        or (
            len(negative['diagnostics']) == 1
            and isinstance(negative['diagnostics'][0], dict)
            and (
                cast(Mapping[object, object], negative['diagnostics'][0]).get(
                    'code',
                )
                == 'DEL012'
            )
        )
    ),
)


_DEAL_POLICY_LINT_03: Final[DealPolicyAcceptedCombined] = (
    DealPolicyAcceptedCombined(*_DEAL_ARGS_LINT_03_COMBINED)
)


# Contract: Before call: positive is an instance of dict.
@deal.pre(_DEAL_POLICY_LINT_03.pre_01)
# Contract: Before call: (negative is an instance of dict; and for every record
#   in (positive, negative), then key in ('returncode', 'stdout', 'stderr',
#   'diagnostics'), key belongs to record).
@deal.pre(_DEAL_POLICY_LINT_03.pre_02)
# Contract: On return: result is an instance of bool.
@deal.post(_DEAL_POLICY_LINT_03.post_03)
# Contract: No exception may escape this callable.
@deal.raises()
# Contract: Permit no external side effects under Deal's effect model.
@deal.has()
# Contract: Input/output relation: if result is truthy, then
#   positive['returncode'] equals 0.
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_06)
# Contract: Input/output relation: if result is truthy, then
#   (positive['stdout'] equals ''; and positive['stderr'] equals ''; and
#   positive['diagnostics'] equals []).
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_07)
# Contract: Input/output relation: if result is truthy, then
#   negative['returncode'] equals 1.
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_08)
# Contract: Input/output relation: if result is truthy, then
#   (negative['stderr'] equals ''; and the number of items in
#   negative['diagnostics'] equals 1).
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_09)
# Each diagnostic assertion checks the untrusted JSON element locally;
# no assertion relies on type narrowing performed by another decorator.
# Contract: Input/output relation: if result is truthy, then (the number of
#   items in negative['diagnostics'] equals 1; and negative['diagnostics'][0]
#   is an instance of dict; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('path') equals NEGATIVE_CONTROL; and
#   cast(Mapping[object, object], negative['diagnostics'][0]).get('code')
#   equals 'DEL012'; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('value') equals '-1').
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_10)
# Contract: Input/output relation: if result is truthy, then (the number of
#   items in negative['diagnostics'] equals 1; and negative['diagnostics'][0]
#   is an instance of dict; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('text') equals 'post contract error').
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_11)
# Contract: Input/output relation: if result is truthy, then (the number of
#   items in negative['diagnostics'] equals 1; and negative['diagnostics'][0]
#   is an instance of dict; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('content') is an instance of str; and the
#   stripped text of cast(Mapping[object, object],
#   negative['diagnostics'][0])['content'] equals 'return -1').
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_12)
# Contract: Input/output relation: if result is truthy, then the stripped text
#   of negative['stdout'] differs from ''.
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_13)
# Contract: Input/output relation: if result is truthy, then (the number of
#   items in negative['diagnostics'] equals 1; and negative['diagnostics'][0]
#   is an instance of dict; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('content') is an instance of str).
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_14)
# Contract: Input/output relation: if result is truthy, then (the number of
#   items in negative['diagnostics'] equals 1; and negative['diagnostics'][0]
#   is an instance of dict; and cast(Mapping[object, object],
#   negative['diagnostics'][0]).get('code') equals 'DEL012').
@deal.ensure(_DEAL_POLICY_LINT_03.ensure_15)
def accepted(positive: LintReport, negative: LintReport) -> bool:
    """Fail closed unless every source passed and the exact control failed.

    Accepting a run requires clean linting of every non-control source file,
    no unexplained stderr, and exactly one DEL012 diagnostic from the named
    negative-control fixture. The five additional semantic postconditions
    independently guard success-side exit/outputs and negative-side
    exit, diagnostic count, identity, code, and bad value. A malformed or
    missing field must not be silently considered a successful audit.
    """
    expected = negative['diagnostics']
    if not (
        positive['returncode'] == 0
        and positive['stdout'] == ''
        and positive['stderr'] == ''
        and positive['diagnostics'] == []
        and negative['returncode'] == 1
        and negative['stderr'] == ''
        and isinstance(cast(object, expected), list)
        and len(expected) == 1
        and isinstance(expected[0], dict)
    ):
        return False
    # The concrete dictionary check above justifies only an arbitrary
    # read-only mapping, not any specific diagnostic schema.
    diagnostic = cast(Mapping[object, object], expected[0])
    if not (
        diagnostic.get('path') == NEGATIVE_CONTROL
        and diagnostic.get('code') == 'DEL012'
        and diagnostic.get('text') == 'post contract error'
        and diagnostic.get('value') == '-1'
        and isinstance(diagnostic.get('content'), str)
    ):
        return False
    content = diagnostic['content']
    return isinstance(content, str) and content.strip() == 'return -1'


# Fixed repository paths used by zero-argument filesystem guards.
# Only paths are bound here; each Deal call still checks the
# current filesystem state through the bound pathlib method.
_CONTRACT_AUDITOR_PATH: Final[Path] = ROOT.joinpath(
    'verification',
    'check_contract_coverage.py',
)


# Contract: Permit only these exception types to escape: SystemExit, OSError,
#   FileNotFoundError, TypeError, ValueError, JSONDecodeError, SubprocessError,
#   TimeoutExpired.
@deal.raises(
    SystemExit,
    OSError,
    FileNotFoundError,
    TypeError,
    ValueError,
    JSONDecodeError,
    SubprocessError,
    TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: read, syscall, stdout,
#   stderr.
@deal.has('read', 'syscall', 'stdout', 'stderr')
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
# Contract: Before call: NEGATIVE_CONTROL is an instance of str.
@deal.pre(lambda: isinstance(cast(object, NEGATIVE_CONTROL), str))
# Contract: Before call: NEGATIVE_CONTROL ends with '.py'.
@deal.pre(lambda: NEGATIVE_CONTROL.endswith('.py'))
# Contract: Before call: NEGATIVE_CONTROL starts with 'tests/fixtures/'.
@deal.pre(lambda: NEGATIVE_CONTROL.startswith('tests/fixtures/'))
# Contract: Before call: ROOT is an absolute path.
@deal.pre(ROOT.is_absolute)
# Contract: Before call: sys.argv is truthy (nonempty or nonzero).
@deal.pre(lambda: bool(sys.argv))
# Contract: Before call: for every argument in sys.argv, (argument is an
#   instance of str; and '\x00' does not belong to argument).
@deal.pre(
    lambda: all(
        isinstance(cast(object, argument), str) and '\x00' not in argument
        for argument in sys.argv
    ),
)
# Contract: Before call: python_files is callable.
@deal.pre(lambda: callable(python_files))
# Contract: Before call: lint_paths is callable.
@deal.pre(lambda: callable(lint_paths))
# Contract: Before call: accepted is callable.
@deal.pre(lambda: callable(accepted))
# Contract: Before call: _CONTRACT_AUDITOR_PATH is an existing file.
@deal.pre(_CONTRACT_AUDITOR_PATH.is_file)
def main() -> None:
    """Audit all current Python sources, including the negative fixture.

    The coverage inventory, Deal lint invocation, JSON diagnostics, and
    fail-closed acceptance are delegated to existing library-backed helpers.
    If a batch fails with stderr, per-file reruns collect diagnostics without
    excluding any source from the overall result. The CLI exits nonzero on
    incomplete audits and enables Deal contracts at its entry point.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = AuditArguments()
    parser.parse_args(namespace=args)
    root = args.root.resolve()
    files = python_files(root)
    # Keep Path.joinpath: the installed linter misclassifies Path / str
    # as an unchecked numeric division without improving path safety.
    control = root.joinpath(NEGATIVE_CONTROL)
    if control not in files:
        raise ValueError(
            'The expected negative control is missing from the Python '
            'inventory',
        )
    positive = lint_paths(root, [path for path in files if path != control])
    negative = lint_paths(root, [control])
    complete = accepted(positive, negative)
    # Fail closed as before, but isolate third-party linter exceptions by
    # repository path. This is diagnostic only; no file is exempted and the
    # expected negative control must still be rejected independently.
    isolated_failures: list[dict[str, object]] = []
    if positive['returncode'] != 0 and positive['stderr']:
        for path in files:
            if path == control:
                continue
            individual = lint_paths(root, [path])
            if individual['returncode'] != 0 or individual['stderr']:
                isolated_failures.append(
                    {
                        'path': str(path.relative_to(root)),
                        'returncode': individual['returncode'],
                        'stderr_tail': individual['stderr'][-1800:],
                        'diagnostics': individual['diagnostics'],
                    },
                )
    print(
        json.dumps(
            {
                'python_files': len(files),
                'positive_files': len(positive['paths']),
                'positive': positive,
                'negative_control': negative,
                'isolated_failures': isolated_failures,
                'complete': complete,
            },
            indent=2,
        ),
    )
    raise SystemExit(0 if complete else 1)


if __name__ == '__main__':
    deal.enable(warn=False)
    main()

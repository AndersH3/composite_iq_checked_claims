"""Content-addressed provenance for the active Python/Dask/Deal workflow.

This module replaces the earlier build-system-specific hashing helper.
Use standard-library SHA-256, JSON serialization, executable discovery
and shell-free subprocess boundaries for both report workflows. Explicit
contracts protect artifact paths and evidence, not scientific validity.
Author/requester: Anders Hellström. AI-assisted development.
"""

# Dask distributed workers share their process with an asynchronous socket
# event loop. Deal's runtime offline checker monkeypatches socket process-wide;
# permitting the worker transport avoids breaking unrelated scheduler I/O.
# Source-level numeric invariants and exception contracts remain in force.
import os
import shutil
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final, NamedTuple, TextIO, cast

import deal

# Preserve the public content-evidence API without wrapping its functions.
from reporting import content_provenance

InputDigest = content_provenance.InputDigest
digest = content_provenance.digest
dump = content_provenance.dump

# Process exceptions retain their native identities across all callers.
CalledProcessError = subprocess.CalledProcessError
SubprocessError = subprocess.SubprocessError
TimeoutExpired = subprocess.TimeoutExpired


# Resolve a fixed program name using the parent's PATH, before changing the
# child process's working directory. Keep the symlink spelling: argv[0] can
# be significant to multi-call programs.
class DealPolicyExecutable(NamedTuple):
    """Validate executable discovery without executing the target program."""

    pre_type: Callable[[object], bool | str]
    pre_name: Callable[[str], bool | str]
    pre_plain: Callable[[str], bool | str]
    pre_nul: Callable[[str], bool | str]
    pre_option: Callable[[str], bool | str]
    pre_line: Callable[[str], bool | str]
    pre_whitespace: Callable[[str], bool | str]
    post_type: Callable[[object], bool | str]
    post_absolute: Callable[[Path], bool | str]
    post_file: Callable[[Path], bool | str]
    post_access: Callable[[Path], bool | str]
    post_normal: Callable[[Path], bool | str]
    ensure_basename: Callable[[str, Path], bool | str]


_DEAL_ARGS_EXECUTABLE: Final[
    tuple[
        Callable[[object], bool | str],
        Callable[[str], bool | str], Callable[[str], bool | str],
        Callable[[str], bool | str], Callable[[str], bool | str],
        Callable[[str], bool | str], Callable[[str], bool | str],
        Callable[[object], bool | str],
        Callable[[Path], bool | str], Callable[[Path], bool | str],
        Callable[[Path], bool | str], Callable[[Path], bool | str],
        Callable[[str, Path], bool | str],
    ]
] = (
    lambda name: isinstance(name, str),
    lambda name: bool(name) and name not in ('.', '..'),
    lambda name: Path(name).name == name,
    lambda name: '\x00' not in name,
    lambda name: not name.startswith('-'),
    lambda name: '\n' not in name and '\r' not in name,
    lambda name: name.strip() == name,
    lambda result: isinstance(result, Path),
    lambda result: result.is_absolute(),
    lambda result: result.is_file(),
    lambda result: os.access(result, os.X_OK),
    lambda result: Path(os.path.normpath(result)) == result,
    lambda name, result: result.name == name,
)


_DEAL_POLICY_EXECUTABLE: Final[DealPolicyExecutable] = (
    DealPolicyExecutable(*_DEAL_ARGS_EXECUTABLE)
)


# Contract: Before call: name is an instance of str.
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_type)
# Contract: Before call: (name is truthy (nonempty or nonzero); and name does
#   not belong to ('.', '..')).
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_name)
# Contract: Before call: Path(name).name equals name.
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_plain)
# Contract: Before call: '\x00' does not belong to name.
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_nul)
# Contract: Before call: it is not the case that name starts with '-'.
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_option)
# Contract: Before call: ('\n' does not belong to name; and '\r' does not
#   belong to name).
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_line)
# Contract: Before call: the stripped text of name equals name.
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_whitespace)
# Contract: On return: result is an instance of Path.
@deal.post(_DEAL_POLICY_EXECUTABLE.post_type)
# Contract: On return: result is an absolute path.
@deal.post(_DEAL_POLICY_EXECUTABLE.post_absolute)
# Contract: On return: result is an existing file.
@deal.post(_DEAL_POLICY_EXECUTABLE.post_file)
# Contract: On return: os.access(result, os.X_OK) succeeds (returns a truthy
#   value).
@deal.post(_DEAL_POLICY_EXECUTABLE.post_access)
# Contract: On return: Path(os.path.normpath(result)) equals result.
@deal.post(_DEAL_POLICY_EXECUTABLE.post_normal)
# Contract: Input/output relation: result.name equals name.
@deal.ensure(_DEAL_POLICY_EXECUTABLE.ensure_basename)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, ValueError, TypeError.
@deal.raises(OSError, FileNotFoundError, ValueError, TypeError)
# Contract: Allow only these declared Deal effects: read, syscall.
@deal.has('read', 'syscall')
def executable_path(name: str) -> Path:
    """Resolve an executable by name with the standard-library PATH lookup.

    Raise FileNotFoundError before spawning if the program is unavailable.
    The returned absolute path preserves the executable's basename and
    symlink spelling; the function never launches a program or a shell.
    """
    if not name or name in ('.', '..') or Path(name).name != name:
        raise ValueError('Expected one plain program name')
    if (
        name.startswith('-') or name.strip() != name
        or any(character in name for character in ('\x00', '\n', '\r'))
    ):
        raise ValueError('Expected one plain program name')
    found = shutil.which(name)
    if found is None:
        raise FileNotFoundError(f'Executable not found on PATH: {name}')
    selected = Path(found)
    # Join a path component explicitly; no arithmetic division is involved.
    return selected.parent.resolve().joinpath(selected.name)


# Both document-only and simulation-only builds select the same engine and
# bibliography search path. The force option also selects the historically
# longer document-only timeout. Do not expose arbitrary command arguments.
type ReportBuildCheck = Callable[[Path, Path, str, Path, bool], bool | str]


class DealPolicyTypeset(NamedTuple):
    """Validate report input, destination isolation, and build-log creation."""

    pre_types: Callable[[object, object, object, object, object], bool | str]
    pre_directory: ReportBuildCheck
    pre_bibliography: ReportBuildCheck
    pre_absolute: ReportBuildCheck
    pre_stem: ReportBuildCheck
    pre_plain: ReportBuildCheck
    pre_source: ReportBuildCheck
    pre_log_parent: ReportBuildCheck
    pre_log_file: ReportBuildCheck
    pre_distinct: ReportBuildCheck
    pre_force: ReportBuildCheck
    post_none: Callable[[object], bool | str]
    ensure_evidence: Callable[
        [Path, Path, str, Path, bool, None], bool | str,
    ]


_DEAL_ARGS_TYPESET: Final[
    tuple[
        Callable[[object, object, object, object, object], bool | str],
        ReportBuildCheck, ReportBuildCheck, ReportBuildCheck, ReportBuildCheck,
        ReportBuildCheck, ReportBuildCheck, ReportBuildCheck, ReportBuildCheck,
        ReportBuildCheck, ReportBuildCheck, Callable[[object], bool | str],
        Callable[[Path, Path, str, Path, bool, None], bool | str],
    ]
] = (
    lambda directory, bibliography, stem, log_path, force:
    isinstance(directory, Path) and isinstance(bibliography, Path)
    and isinstance(stem, str) and isinstance(log_path, Path),
    lambda directory, bibliography, stem, log_path, force: directory.is_dir(),
    lambda directory, bibliography, stem, log_path, force:
    bibliography.is_dir(),
    lambda directory, bibliography, stem, log_path, force:
    directory.is_absolute() and bibliography.is_absolute()
    and log_path.is_absolute(),
    lambda directory, bibliography, stem, log_path, force:
    bool(stem) and not stem.startswith('-') and stem not in ('.', '..'),
    lambda directory, bibliography, stem, log_path, force:
    Path(stem).name == stem and '\x00' not in stem,
    lambda directory, bibliography, stem, log_path, force:
    directory.joinpath(stem + '.tex').is_file(),
    lambda directory, bibliography, stem, log_path, force:
    log_path.parent.is_dir(),
    lambda directory, bibliography, stem, log_path, force:
    not log_path.is_dir(),
    lambda directory, bibliography, stem, log_path, force:
    log_path.resolve() != directory.joinpath(stem + '.tex').resolve(),
    lambda directory, bibliography, stem, log_path, force:
    isinstance(cast(object, force), bool),
    lambda result: result is None,
    lambda directory, bibliography, stem, log_path, force, result:
    log_path.is_file(),
)


_DEAL_POLICY_TYPESET: Final[DealPolicyTypeset] = (
    DealPolicyTypeset(*_DEAL_ARGS_TYPESET)
)


# Contract: Before call: (directory is an instance of Path; and bibliography is
#   an instance of Path; and stem is an instance of str; and log_path is an
#   instance of Path).
@deal.pre(_DEAL_POLICY_TYPESET.pre_types)
# Contract: Before call: directory is an existing directory.
@deal.pre(_DEAL_POLICY_TYPESET.pre_directory)
# Contract: Before call: bibliography is an existing directory.
@deal.pre(_DEAL_POLICY_TYPESET.pre_bibliography)
# Contract: Before call: (directory is an absolute path; and bibliography is an
#   absolute path; and log_path is an absolute path).
@deal.pre(_DEAL_POLICY_TYPESET.pre_absolute)
# Contract: Before call: (stem is truthy (nonempty or nonzero); and it is not
#   the case that stem starts with '-'; and stem does not belong to ('.',
#   '..')).
@deal.pre(_DEAL_POLICY_TYPESET.pre_stem)
# Contract: Before call: (Path(stem).name equals stem; and '\x00' does not
#   belong to stem).
@deal.pre(_DEAL_POLICY_TYPESET.pre_plain)
# Contract: Before call: directory.joinpath(stem + '.tex') is an existing file.
@deal.pre(_DEAL_POLICY_TYPESET.pre_source)
# Contract: Before call: log_path.parent is an existing directory.
@deal.pre(_DEAL_POLICY_TYPESET.pre_log_parent)
# Contract: Before call: it is not the case that log_path is an existing
#   directory.
@deal.pre(_DEAL_POLICY_TYPESET.pre_log_file)
# Contract: Before call: the resolved path of log_path differs from the
#   resolved path of directory.joinpath(stem + '.tex').
@deal.pre(_DEAL_POLICY_TYPESET.pre_distinct)
# Contract: Before call: force is an instance of bool.
@deal.pre(_DEAL_POLICY_TYPESET.pre_force)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_TYPESET.post_none)
# Contract: Input/output relation: log_path is an existing file.
@deal.ensure(_DEAL_POLICY_TYPESET.ensure_evidence)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, TypeError, ValueError, SubprocessError,
#   CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    SubprocessError, CalledProcessError, TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: network, read, write,
#   syscall.
@deal.has('network', 'read', 'write', 'syscall')
def typeset_report(
    directory: Path, bibliography: Path, stem: str, log_path: Path,
    *, force: bool,
) -> None:
    """Run the fixed XeLaTeX build and retain its combined compiler output.

    The output directory, bibliography search order, compiler flags, working
    directory and timeouts are the shared historical build policy. Force a
    rebuild only for document-only revisions. Reject unsafe stems and protect
    the source file from accidental truncation by the log destination.
    """
    if (
        not stem or stem.startswith('-') or stem in ('.', '..')
        or Path(stem).name != stem or '\x00' in stem
    ):
        raise ValueError('Expected a single report source stem')
    source = directory.joinpath(stem + '.tex')
    if log_path.resolve() == source.resolve():
        raise ValueError('Build log must not overwrite the report source')
    if not source.is_file():
        raise FileNotFoundError(str(source))
    # Preserve the previous ordering, including the forced rebuild flag.
    flags = ['-g'] if force else []
    with log_path.open('w', encoding='utf-8') as stream:
        run_binary_report_command(
            [
                executable_path('latexmk'),
                *flags,
                '-xelatex',
                '-outdir=output/pdf',
                '-interaction=nonstopmode',
                '-halt-on-error',
                stem + '.tex',
            ],
            cwd=directory,
            env={
                **os.environ,
                'BIBINPUTS': str(bibliography)
                + os.pathsep + str(directory) + os.pathsep,
            },
            log=stream,
            timeout=240 if force else 180,
        )


# Keep native text and binary capture contracts separate. All callers own
# their fixed command selection; this boundary never interprets shell text.
type _Command = list[str | Path]


# The two public adapters retain their existing contracts. This immutable
# request captures the common process protocol once, including the output
# mode, so there is only one audited native subprocess execution boundary.
class NativeCommand(NamedTuple):
    """A checked shell-free process request with explicit output routing."""

    argv: _Command
    cwd: Path | None
    env: Mapping[str, str] | None
    log: TextIO | None
    timeout: int
    text: bool


type _NativeResult = subprocess.CompletedProcess[str | bytes]
type _NativePre = Callable[[NativeCommand], bool | str]
type _NativePost = Callable[[_NativeResult], bool | str]
type _NativeEnsure = Callable[[NativeCommand, _NativeResult], bool | str]


class DealPolicyNativeCommand(NamedTuple):
    """Named predicates for native command inputs and captured evidence."""

    pre_argv: _NativePre
    pre_absolute: _NativePre
    pre_no_nul: _NativePre
    pre_cwd: _NativePre
    pre_cwd_absolute: _NativePre
    pre_env_keys: _NativePre
    pre_env_values: _NativePre
    pre_log_open: _NativePre
    pre_log_writable: _NativePre
    pre_log_cwd: _NativePre
    pre_log_env: _NativePre
    pre_text_mode: _NativePre
    pre_timeout_type: _NativePre
    pre_timeout_positive: _NativePre
    post_type: Callable[[object], bool | str]
    post_status: _NativePost
    ensure_argv: _NativeEnsure
    ensure_stdout: _NativeEnsure
    ensure_stderr: _NativeEnsure


_DEAL_ARGS_NATIVE_COMMAND: Final[
    tuple[
        _NativePre, _NativePre, _NativePre, _NativePre, _NativePre,
        _NativePre, _NativePre, _NativePre, _NativePre, _NativePre,
        _NativePre, _NativePre, _NativePre, _NativePre,
        Callable[[object], bool | str], _NativePost,
        _NativeEnsure, _NativeEnsure, _NativeEnsure,
    ]
] = (
    lambda request: bool(request.argv),
    lambda request: not request.argv or Path(request.argv[0]).is_absolute(),
    lambda request: all('\x00' not in str(arg) for arg in request.argv),
    lambda request: request.cwd is None or request.cwd.is_dir(),
    lambda request: request.cwd is None or request.cwd.is_absolute(),
    lambda request: request.env is None or all(
        bool(key) and '=' not in key and '\x00' not in key
        for key in request.env
    ),
    lambda request: request.env is None or all(
        '\x00' not in value for value in request.env.values()
    ),
    lambda request: request.log is None or not request.log.closed,
    lambda request: request.log is None or request.log.writable(),
    lambda request: request.log is None or request.cwd is not None,
    lambda request: request.log is None or request.env is not None,
    lambda request: not request.text or request.log is None,
    lambda request: not isinstance(cast(object, request.timeout), bool),
    lambda request: request.timeout > 0,
    lambda result: isinstance(result, subprocess.CompletedProcess),
    lambda result: result.returncode == 0,
    lambda request, result: cast(object, result.args) == request.argv,
    lambda request, result: (
        cast(object, result.stdout) is None if request.log is not None
        else isinstance(
            cast(object, result.stdout), str if request.text else bytes,
        )
    ),
    lambda request, result: (
        cast(object, result.stderr) is None if request.log is not None
        else isinstance(
            cast(object, result.stderr), str if request.text else bytes,
        )
    ),
)
_DEAL_POLICY_NATIVE_COMMAND: Final[DealPolicyNativeCommand] = (
    DealPolicyNativeCommand(*_DEAL_ARGS_NATIVE_COMMAND)
)


# Contract: Before call: request.argv is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_argv)
# Contract: Before call: if request.argv is truthy, then Path(request.argv[0])
#   is an absolute path.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_absolute)
# Contract: Before call: for every arg in request.argv, '\x00' does not belong
#   to the string form of arg.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_no_nul)
# Contract: Before call: if request.cwd is not identical to None, then
#   request.cwd is an existing directory.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_cwd)
# Contract: Before call: if request.cwd is not identical to None, then
#   request.cwd is an absolute path.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_cwd_absolute)
# Contract: Before call: if request.env is not identical to None, then for
#   every key in request.env, (key is truthy (nonempty or nonzero); and '='
#   does not belong to key; and '\x00' does not belong to key).
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_env_keys)
# Contract: Before call: if request.env is not identical to None, then for
#   every value in the values of request.env, '\x00' does not belong to value.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_env_values)
# Contract: Before call: if request.log is not identical to None, then it is
#   not the case that request.log.closed is truthy.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_open)
# Contract: Before call: if request.log is not identical to None, then
#   request.log is writable.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_writable)
# Contract: Before call: if request.log is not identical to None, then
#   request.cwd is not identical to None.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_cwd)
# Contract: Before call: if request.log is not identical to None, then
#   request.env is not identical to None.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_env)
# Contract: Before call: if request.text is truthy, then request.log is
#   identical to None.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_text_mode)
# Contract: Before call: request.timeout is not an instance of bool.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_timeout_type)
# Contract: Before call: request.timeout is greater than 0.
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_timeout_positive)
# Contract: On return: result is an instance of subprocess.CompletedProcess.
@deal.post(_DEAL_POLICY_NATIVE_COMMAND.post_type)
# Contract: On return: result.returncode equals 0.
@deal.post(_DEAL_POLICY_NATIVE_COMMAND.post_status)
# Contract: Input/output relation: result.args equals request.argv.
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_argv)
# Contract: Input/output relation: if request.log is not identical to None,
#   result.stdout is identical to None; otherwise result.stdout is an instance
#   of str if request.text else bytes.
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_stdout)
# Contract: Input/output relation: if request.log is not identical to None,
#   result.stderr is identical to None; otherwise result.stderr is an instance
#   of str if request.text else bytes.
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_stderr)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, ValueError, TypeError,
#   UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired,
)
# The native boundary never opens a file for writing. The binary wrapper's
# caller owns the already-open descriptor and its write effect; the process
# itself is the explicit syscall effect, including inherited descriptor I/O.
# Contract: Allow only these declared Deal effects: read, syscall, network.
@deal.has('read', 'syscall', 'network')
def run_native_command(request: NativeCommand) -> _NativeResult:
    """Execute a fixed argument vector with explicit checked native capture.

    Text capture preserves universal newline decoding. Binary capture
    preserves bytes; a compiler log instead receives both native streams.
    The caller retains executable selection and the native timeout/error
    semantics. No shell, parsing, retry or implicit command is introduced.
    """
    return subprocess.run(
        request.argv, cwd=request.cwd, env=request.env,
        stdout=subprocess.PIPE if request.log is None else request.log,
        stderr=subprocess.PIPE if request.log is None else subprocess.STDOUT,
        text=request.text, check=True, timeout=request.timeout,
    )


type _TextCommandCheck = Callable[[_Command, Path | None, int], bool | str]
type _TextCommandResult = Callable[
    [subprocess.CompletedProcess[str]], bool | str,
]


class DealPolicyTextCommand(NamedTuple):
    """Guard an absolute argument-vector command and native text capture."""

    pre_argv: _TextCommandCheck
    pre_absolute: _TextCommandCheck
    pre_no_nul: _TextCommandCheck
    pre_cwd: _TextCommandCheck
    pre_cwd_absolute: _TextCommandCheck
    pre_timeout_type: _TextCommandCheck
    pre_timeout_positive: _TextCommandCheck
    post_type: Callable[[object], bool | str]
    post_status: _TextCommandResult
    post_stdout: _TextCommandResult
    post_stderr: _TextCommandResult
    post_stdout_newlines: _TextCommandResult
    post_stderr_newlines: _TextCommandResult
    ensure_argv: Callable[
        [_Command, Path | None, int, subprocess.CompletedProcess[str]],
        bool | str,
    ]


_DEAL_ARGS_TEXT_COMMAND: Final[
    tuple[
        _TextCommandCheck, _TextCommandCheck, _TextCommandCheck,
        _TextCommandCheck, _TextCommandCheck, _TextCommandCheck,
        _TextCommandCheck, Callable[[object], bool | str],
        _TextCommandResult, _TextCommandResult, _TextCommandResult,
        _TextCommandResult, _TextCommandResult,
        Callable[
            [_Command, Path | None, int, subprocess.CompletedProcess[str]],
            bool | str,
        ],
    ]
] = (
    lambda argv, cwd, timeout: bool(argv),
    lambda argv, cwd, timeout: not argv or Path(argv[0]).is_absolute(),
    lambda argv, cwd, timeout: all('\x00' not in str(arg) for arg in argv),
    lambda argv, cwd, timeout: cwd is None or cwd.is_dir(),
    lambda argv, cwd, timeout: cwd is None or cwd.is_absolute(),
    lambda argv, cwd, timeout: not isinstance(cast(object, timeout), bool),
    lambda argv, cwd, timeout: timeout > 0,
    lambda result: isinstance(result, subprocess.CompletedProcess),
    lambda result: result.returncode == 0,
    lambda result: isinstance(cast(object, result.stdout), str),
    lambda result: isinstance(cast(object, result.stderr), str),
    lambda result: '\r' not in result.stdout,
    lambda result: '\r' not in result.stderr,
    lambda argv, cwd, timeout, result: cast(object, result.args) == argv,
)


_DEAL_POLICY_TEXT_COMMAND: Final[DealPolicyTextCommand] = (
    DealPolicyTextCommand(*_DEAL_ARGS_TEXT_COMMAND)
)


# Contract: Before call: argv is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_argv)
# Contract: Before call: if argv is truthy, then Path(argv[0]) is an absolute
#   path.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_absolute)
# Contract: Before call: for every arg in argv, '\x00' does not belong to the
#   string form of arg.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_no_nul)
# Contract: Before call: if cwd is not identical to None, then cwd is an
#   existing directory.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_cwd)
# Contract: Before call: if cwd is not identical to None, then cwd is an
#   absolute path.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_cwd_absolute)
# Contract: Before call: timeout is not an instance of bool.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_timeout_type)
# Contract: Before call: timeout is greater than 0.
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_timeout_positive)
# Contract: On return: result is an instance of subprocess.CompletedProcess.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_type)
# Contract: On return: result.returncode equals 0.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_status)
# Contract: On return: result.stdout is an instance of str.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stdout)
# Contract: On return: result.stderr is an instance of str.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stderr)
# Contract: On return: '\r' does not belong to result.stdout.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stdout_newlines)
# Contract: On return: '\r' does not belong to result.stderr.
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stderr_newlines)
# Contract: Input/output relation: result.args equals argv.
@deal.ensure(_DEAL_POLICY_TEXT_COMMAND.ensure_argv)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, ValueError, TypeError,
#   UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError,
    TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: read, syscall, network.
@deal.has('read', 'syscall', 'network')
def run_captured_text(
    argv: _Command, *, cwd: Path | None, timeout: int,
) -> subprocess.CompletedProcess[str]:
    """Execute a caller-owned absolute argv and capture exact native text.

    Git inventory, the Deal lint subprocess and Poppler observations use
    the same no-shell, checked-status, universal-newlines invocation.
    Each caller supplies its own fixed program, arguments and timeout;
    a nonzero exit retains the native CalledProcessError diagnostics.
    """
    completed = run_native_command(
        NativeCommand(argv, cwd, None, None, timeout, True),
    )
    # The native mode contracts establish string capture before narrowing.
    return cast(subprocess.CompletedProcess[str], completed)


# A binary command is either captured or redirects combined output to the
# compiler log. No text decoding is imposed on the renderer's diagnostics.
type _BinaryCommandCheck = Callable[
    [_Command, Path | None, Mapping[str, str] | None, TextIO | None, int],
    bool | str,
]


class DealPolicyBinaryCommand(NamedTuple):
    """Protect compiler-log redirection versus captured renderer evidence."""

    pre_argv: _BinaryCommandCheck
    pre_absolute: _BinaryCommandCheck
    pre_no_nul: _BinaryCommandCheck
    pre_cwd: _BinaryCommandCheck
    pre_cwd_absolute: _BinaryCommandCheck
    pre_env_keys: _BinaryCommandCheck
    pre_env_values: _BinaryCommandCheck
    pre_log_open: _BinaryCommandCheck
    pre_log_writable: _BinaryCommandCheck
    pre_log_cwd: _BinaryCommandCheck
    pre_log_env: _BinaryCommandCheck
    pre_timeout_type: _BinaryCommandCheck
    pre_timeout_positive: _BinaryCommandCheck
    post_none: Callable[[object], bool | str]


_DEAL_ARGS_BINARY_COMMAND: Final[
    tuple[
        _BinaryCommandCheck, _BinaryCommandCheck, _BinaryCommandCheck,
        _BinaryCommandCheck, _BinaryCommandCheck, _BinaryCommandCheck,
        _BinaryCommandCheck, _BinaryCommandCheck, _BinaryCommandCheck,
        _BinaryCommandCheck, _BinaryCommandCheck, _BinaryCommandCheck,
        _BinaryCommandCheck, Callable[[object], bool | str],
    ]
] = (
    lambda argv, cwd, env, log, timeout: bool(argv),
    lambda argv, cwd, env, log, timeout:
    not argv or Path(argv[0]).is_absolute(),
    lambda argv, cwd, env, log, timeout:
    all('\x00' not in str(arg) for arg in argv),
    lambda argv, cwd, env, log, timeout: cwd is None or cwd.is_dir(),
    lambda argv, cwd, env, log, timeout: cwd is None or cwd.is_absolute(),
    lambda argv, cwd, env, log, timeout: env is None or all(
        bool(key) and '=' not in key and '\x00' not in key for key in env
    ),
    lambda argv, cwd, env, log, timeout: env is None or all(
        '\x00' not in value for value in env.values()
    ),
    lambda argv, cwd, env, log, timeout: log is None or not log.closed,
    lambda argv, cwd, env, log, timeout: log is None or log.writable(),
    lambda argv, cwd, env, log, timeout: log is None or cwd is not None,
    lambda argv, cwd, env, log, timeout: log is None or env is not None,
    lambda argv, cwd, env, log, timeout:
    not isinstance(cast(object, timeout), bool),
    lambda argv, cwd, env, log, timeout: timeout > 0,
    lambda result: result is None,
)


_DEAL_POLICY_BINARY_COMMAND: Final[DealPolicyBinaryCommand] = (
    DealPolicyBinaryCommand(*_DEAL_ARGS_BINARY_COMMAND)
)


# Contract: Before call: argv is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_argv)
# Contract: Before call: if argv is truthy, then Path(argv[0]) is an absolute
#   path.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_absolute)
# Contract: Before call: for every arg in argv, '\x00' does not belong to the
#   string form of arg.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_no_nul)
# Contract: Before call: if cwd is not identical to None, then cwd is an
#   existing directory.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_cwd)
# Contract: Before call: if cwd is not identical to None, then cwd is an
#   absolute path.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_cwd_absolute)
# Contract: Before call: if env is not identical to None, then for every key in
#   env, (key is truthy (nonempty or nonzero); and '=' does not belong to key;
#   and '\x00' does not belong to key).
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_env_keys)
# Contract: Before call: if env is not identical to None, then for every value
#   in the values of env, '\x00' does not belong to value.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_env_values)
# Contract: Before call: if log is not identical to None, then it is not the
#   case that log.closed is truthy.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_open)
# Contract: Before call: if log is not identical to None, then log is writable.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_writable)
# Contract: Before call: if log is not identical to None, then cwd is not
#   identical to None.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_cwd)
# Contract: Before call: if log is not identical to None, then env is not
#   identical to None.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_env)
# Contract: Before call: timeout is not an instance of bool.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_timeout_type)
# Contract: Before call: timeout is greater than 0.
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_timeout_positive)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_BINARY_COMMAND.post_none)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, ValueError, TypeError,
#   UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError,
    TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: read, write, syscall,
#   network.
@deal.has('read', 'write', 'syscall', 'network')
def run_binary_report_command(
    argv: _Command, *, cwd: Path | None, env: Mapping[str, str] | None,
    log: TextIO | None, timeout: int,
) -> None:
    """Execute a checked binary report command, optionally redirecting output.

    The compiler sends both streams to its existing text-file descriptor;
    the renderer instead captures bytes. Forward its native nonzero exit
    evidence without decoding, changing the environment, or using a shell.
    """
    run_native_command(NativeCommand(argv, cwd, env, log, timeout, False))


# Poppler runs text-mode commands only for document metadata and title
# extraction. Keeping this boundary separate preserves binary render stderr.
type _PDFTextCheck = Callable[[Path, bool], bool | str]
type _PDFTextResult = Callable[[subprocess.CompletedProcess[str]], bool | str]
type _PDFTextEnsure = Callable[
    [Path, bool, subprocess.CompletedProcess[str]], bool | str,
]


class DealPolicyPDFText(NamedTuple):
    """Require a readable report and a successful text-mode observation."""

    pre_types: Callable[[object, object], bool | str]
    pre_absolute: _PDFTextCheck
    pre_suffix: _PDFTextCheck
    pre_file: _PDFTextCheck
    pre_size: _PDFTextCheck
    pre_readable: _PDFTextCheck
    pre_nul: _PDFTextCheck
    post_type: Callable[[object], bool | str]
    post_status: _PDFTextResult
    post_stdout: _PDFTextResult
    post_stderr: _PDFTextResult
    post_nonempty: _PDFTextResult
    post_newlines: _PDFTextResult
    ensure_metadata: _PDFTextEnsure
    ensure_pages: _PDFTextEnsure
    ensure_preserved: _PDFTextEnsure


_DEAL_ARGS_PDF_TEXT: Final[
    tuple[
        Callable[[object, object], bool | str],
        _PDFTextCheck, _PDFTextCheck, _PDFTextCheck, _PDFTextCheck,
        _PDFTextCheck, _PDFTextCheck, Callable[[object], bool | str],
        _PDFTextResult, _PDFTextResult, _PDFTextResult, _PDFTextResult,
        _PDFTextResult,
        _PDFTextEnsure, _PDFTextEnsure, _PDFTextEnsure,
    ]
] = (
    lambda pdf, first_page:
    isinstance(pdf, Path) and isinstance(first_page, bool),
    lambda pdf, first_page: pdf.is_absolute(),
    lambda pdf, first_page: pdf.suffix == '.pdf',
    lambda pdf, first_page: pdf.is_file(),
    lambda pdf, first_page: pdf.stat().st_size > 0,
    lambda pdf, first_page: os.access(pdf, os.R_OK),
    lambda pdf, first_page: '\x00' not in str(pdf),
    lambda result: isinstance(result, subprocess.CompletedProcess),
    lambda result: result.returncode == 0,
    lambda result: isinstance(cast(object, result.stdout), str),
    lambda result: isinstance(cast(object, result.stderr), str),
    lambda result: bool(result.stdout.strip()),
    lambda result: '\r' not in result.stdout,
    lambda pdf, first_page, result: first_page or sum(
        line.startswith('Pages:') for line in result.stdout.splitlines()
    ) == 1,
    lambda pdf, first_page, result: first_page or any(
        line.startswith('Pages:') and line.split(':', 1)[1].strip().isdigit()
        and int(line.split(':', 1)[1]) >= 1
        for line in result.stdout.splitlines()
    ),
    lambda pdf, first_page, result: pdf.is_file(),
)


_DEAL_POLICY_PDF_TEXT: Final[DealPolicyPDFText] = (
    DealPolicyPDFText(*_DEAL_ARGS_PDF_TEXT)
)


# Contract: Before call: (pdf is an instance of Path; and first_page is an
#   instance of bool).
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_types)
# Contract: Before call: pdf is an absolute path.
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_absolute)
# Contract: Before call: pdf.suffix equals '.pdf'.
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_suffix)
# Contract: Before call: pdf is an existing file.
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_file)
# Contract: Before call: pdf.stat().st_size is greater than 0.
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_size)
# Contract: Before call: os.access(pdf, os.R_OK) succeeds (returns a truthy
#   value).
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_readable)
# Contract: Before call: '\x00' does not belong to the string form of pdf.
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_nul)
# Contract: On return: result is an instance of subprocess.CompletedProcess.
@deal.post(_DEAL_POLICY_PDF_TEXT.post_type)
# Contract: On return: result.returncode equals 0.
@deal.post(_DEAL_POLICY_PDF_TEXT.post_status)
# Contract: On return: result.stdout is an instance of str.
@deal.post(_DEAL_POLICY_PDF_TEXT.post_stdout)
# Contract: On return: result.stderr is an instance of str.
@deal.post(_DEAL_POLICY_PDF_TEXT.post_stderr)
# Contract: On return: the stripped text of result.stdout is truthy (nonempty
#   or nonzero).
@deal.post(_DEAL_POLICY_PDF_TEXT.post_nonempty)
# Contract: On return: '\r' does not belong to result.stdout.
@deal.post(_DEAL_POLICY_PDF_TEXT.post_newlines)
# Contract: Input/output relation: (first_page is truthy; or the sum of
#   (line.startswith('Pages:') for line in result.stdout.splitlines()) equals
#   1).
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_metadata)
# Contract: Input/output relation: (first_page is truthy; or for at least one
#   line in result.stdout.splitlines(), (line starts with 'Pages:'; and the
#   stripped text of line.split(':', 1)[1] contains only digits; and
#   int(line.split(':', 1)[1]) is at least 1)).
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_pages)
# Contract: Input/output relation: pdf is an existing file.
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_preserved)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, TypeError, ValueError,
#   UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    UnicodeDecodeError, SubprocessError,
    CalledProcessError, TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: network, read, syscall.
@deal.has('network', 'read', 'syscall')
def report_pdf_text(
    pdf: Path, *, first_page: bool,
) -> subprocess.CompletedProcess[str]:
    """Read PDF metadata or extract the title page with the fixed Poppler CLI.

    Both text operations use the original 30-second timeout and universal
    newline decoding. Metadata must contain a positive page count; a report
    title page cannot be empty. Return the typed native process evidence,
    including stdout, stderr and exit status. No report bytes are modified.
    """
    if not pdf.is_absolute() or pdf.suffix != '.pdf':
        raise ValueError('Expected an absolute report PDF path')
    argv: list[str | Path]
    if first_page:
        argv = [
            executable_path('pdftotext'), '-f', '1', '-l', '1', str(pdf), '-',
        ]
    else:
        argv = [executable_path('pdfinfo'), str(pdf)]
    completed = run_captured_text(argv, cwd=None, timeout=30)
    # Retain the typed native result object; callers consume its exact
    # stdout without stripping or changing any metadata.
    return completed


# Rendering remains a binary-capture operation. The two report entry points
# use different timeouts and cleanup policies; keep those differences explicit.
type _RenderCheck = Callable[[Path, Path, bool], bool | str]
type _RenderEnsure = Callable[[Path, Path, bool, None], bool | str]


class DealPolicyRender(NamedTuple):
    """Protect source and page destinations at the binary renderer boundary."""

    pre_types: Callable[[object, object, object], bool | str]
    pre_absolute: _RenderCheck
    pre_pdf_suffix: _RenderCheck
    pre_pdf_file: _RenderCheck
    pre_pdf_size: _RenderCheck
    pre_pdf_readable: _RenderCheck
    pre_render_dir: _RenderCheck
    pre_separate_output: _RenderCheck
    pre_path_nul: _RenderCheck
    post_none: Callable[[object], bool | str]
    ensure_pdf: _RenderEnsure
    ensure_directory: _RenderEnsure
    ensure_images: _RenderEnsure


_DEAL_ARGS_RENDER: Final[
    tuple[
        Callable[[object, object, object], bool | str],
        _RenderCheck, _RenderCheck, _RenderCheck, _RenderCheck, _RenderCheck,
        _RenderCheck, _RenderCheck, _RenderCheck,
        Callable[[object], bool | str],
        _RenderEnsure, _RenderEnsure, _RenderEnsure,
    ]
] = (
    lambda pdf, render, clean_stale: isinstance(pdf, Path)
    and isinstance(render, Path) and isinstance(clean_stale, bool),
    lambda pdf, render, clean_stale:
    pdf.is_absolute() and render.is_absolute(),
    lambda pdf, render, clean_stale: pdf.suffix == '.pdf',
    lambda pdf, render, clean_stale: pdf.is_file(),
    lambda pdf, render, clean_stale: pdf.stat().st_size > 0,
    lambda pdf, render, clean_stale: os.access(pdf, os.R_OK),
    lambda pdf, render, clean_stale: not render.exists() or render.is_dir(),
    lambda pdf, render, clean_stale:
    not pdf.resolve().is_relative_to(render.resolve()),
    lambda pdf, render, clean_stale:
    '\x00' not in str(pdf) and '\x00' not in str(render),
    lambda result: result is None,
    lambda pdf, render, clean_stale, result: pdf.is_file(),
    lambda pdf, render, clean_stale, result: render.is_dir(),
    lambda pdf, render, clean_stale, result:
    any(page.is_file() for page in render.glob('page-*.png')),
)


_DEAL_POLICY_RENDER: Final[DealPolicyRender] = (
    DealPolicyRender(*_DEAL_ARGS_RENDER)
)


# Contract: Before call: (pdf is an instance of Path; and render is an instance
#   of Path; and clean_stale is an instance of bool).
@deal.pre(_DEAL_POLICY_RENDER.pre_types)
# Contract: Before call: (pdf is an absolute path; and render is an absolute
#   path).
@deal.pre(_DEAL_POLICY_RENDER.pre_absolute)
# Contract: Before call: pdf.suffix equals '.pdf'.
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_suffix)
# Contract: Before call: pdf is an existing file.
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_file)
# Contract: Before call: pdf.stat().st_size is greater than 0.
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_size)
# Contract: Before call: os.access(pdf, os.R_OK) succeeds (returns a truthy
#   value).
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_readable)
# Contract: Before call: if render exists, then render is an existing
#   directory.
@deal.pre(_DEAL_POLICY_RENDER.pre_render_dir)
# Contract: Before call: it is not the case that the resolved path of pdf lies
#   within the resolved path of render.
@deal.pre(_DEAL_POLICY_RENDER.pre_separate_output)
# Contract: Before call: ('\x00' does not belong to the string form of pdf; and
#   '\x00' does not belong to the string form of render).
@deal.pre(_DEAL_POLICY_RENDER.pre_path_nul)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_RENDER.post_none)
# Contract: Input/output relation: pdf is an existing file.
@deal.ensure(_DEAL_POLICY_RENDER.ensure_pdf)
# Contract: Input/output relation: render is an existing directory.
@deal.ensure(_DEAL_POLICY_RENDER.ensure_directory)
# Contract: Input/output relation: for at least one page in
#   render.glob('page-*.png'), page is an existing file.
@deal.ensure(_DEAL_POLICY_RENDER.ensure_images)
# Contract: Permit only these exception types to escape: OSError,
#   FileNotFoundError, PermissionError, TypeError, ValueError, SubprocessError,
#   CalledProcessError, TimeoutExpired.
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    SubprocessError, CalledProcessError, TimeoutExpired,
)
# Contract: Allow only these declared Deal effects: network, read, write,
#   syscall.
@deal.has('network', 'read', 'write', 'syscall')
def render_report_pages(
    pdf: Path, render: Path, *, clean_stale: bool,
) -> None:
    """Render all report pages at the historical 1200-pixel output scale.

    The document-only workflow clears only its own generated page files
    before rendering and allows 180 seconds. The simulation workflow retains
    its existing cleanup policy and 120-second timeout. Both use binary
    capture and fail on a nonzero renderer exit.
    """
    if (
        not pdf.is_absolute() or not render.is_absolute()
        or pdf.suffix != '.pdf'
    ):
        raise ValueError('Expected absolute report and render paths')
    if pdf.resolve().is_relative_to(render.resolve()):
        raise ValueError('Render directory must not contain the report PDF')
    render.mkdir(parents=True, exist_ok=True)
    if clean_stale:
        for stale in render.glob('page-*.png'):
            stale.unlink()
    run_binary_report_command(
        [
            executable_path('pdftoppm'), '-scale-to', '1200', '-png',
            str(pdf), str(render.joinpath('page')),
        ],
        cwd=None, env=None, log=None,
        timeout=180 if clean_stale else 120,
    )

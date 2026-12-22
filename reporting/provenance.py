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
import hashlib
import json
import os
import shutil
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final, NamedTuple, TextIO, TypedDict, cast

import deal

# Process exceptions retain their native identities across all callers.
CalledProcessError = subprocess.CalledProcessError
SubprocessError = subprocess.SubprocessError
TimeoutExpired = subprocess.TimeoutExpired


class InputDigest(TypedDict):
    """Repository-relative artifact path and hexadecimal SHA-256 digest.

    Used by simulation and document-only manifests. The hash identifies
    bytes, not the validity of the mathematical claims in those bytes.
    """

    path: str
    sha256: str


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool | str]
type _PolicyValidator2 = Callable[[Path], bool | str]
type _PolicyValidator3 = Callable[[str], bool | str]


# Typed predicates for digest; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyDigest(NamedTuple):
    """Immutable named validators for digest callable boundaries."""

    pre_01: _PolicyValidator1
    pre_02: _PolicyValidator2
    pre_03: _PolicyValidator2
    pre_04: _PolicyValidator2
    pre_05: _PolicyValidator2
    pre_06: _PolicyValidator2
    pre_07: _PolicyValidator2
    pre_08: _PolicyValidator2
    post_11: _PolicyValidator1
    post_12: _PolicyValidator3
    post_13: _PolicyValidator3
    post_14: _PolicyValidator3
    post_15: _PolicyValidator3


_DEAL_ARGS_01: Final[
    tuple[
        _PolicyValidator1, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator2,
        _PolicyValidator2, _PolicyValidator2, _PolicyValidator1,
        _PolicyValidator3, _PolicyValidator3, _PolicyValidator3,
        _PolicyValidator3,
    ]
] = (
    # pre_01
    (lambda path: isinstance(path, Path)),
    # pre_02
    (lambda path: path.is_file()),
    # pre_03
    (lambda path: not path.is_dir()),
    # pre_04
    (lambda path: path.stat().st_size < 1 << 31),
    # pre_05
    (lambda path: path.stat().st_size >= 0),
    # pre_06
    (lambda path: path.exists()),
    # pre_07
    (lambda path: bool(path.name)),
    # pre_08
    (lambda path: path.resolve().is_file()),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    # post_11
    (lambda result: isinstance(result, str)),
    # post_12
    (lambda result: not result or len(result) == 64),
    # post_13
    (lambda result: result.isascii()),
    # post_14
    (lambda result: result == result.lower()),
    # post_15
    (
        lambda result: all(
            (character in '0123456789abcdef' for character in result),
        )
    ),
)


_DEAL_POLICY_01: Final[DealPolicyDigest] = (
    DealPolicyDigest(*_DEAL_ARGS_01)
)


@deal.pre(_DEAL_POLICY_01.pre_01)
@deal.pre(_DEAL_POLICY_01.pre_02)
@deal.pre(_DEAL_POLICY_01.pre_03)
@deal.pre(_DEAL_POLICY_01.pre_04)
@deal.pre(_DEAL_POLICY_01.pre_05)
@deal.pre(_DEAL_POLICY_01.pre_06)
@deal.pre(_DEAL_POLICY_01.pre_07)
@deal.pre(_DEAL_POLICY_01.pre_08)
@deal.raises(OSError, ValueError)
@deal.has('network', 'read')
@deal.post(_DEAL_POLICY_01.post_11)
@deal.post(_DEAL_POLICY_01.post_12)
@deal.post(_DEAL_POLICY_01.post_13)
@deal.post(_DEAL_POLICY_01.post_14)
@deal.post(_DEAL_POLICY_01.post_15)
def digest(path: Path) -> str:
    """Return the SHA-256 of file bytes without inferring source version."""
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    # Runtime remains strict even when the Deal linter substitutes an
    # abstract empty string for an external hashlib call.
    if len(checksum) != 64:
        raise ValueError('SHA-256 digest is not 64 hexadecimal characters')
    return checksum


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator4 = Callable[[Path, Mapping[str, object]], bool | str]
type _PolicyValidator5 = (
    Callable[[Path, Mapping[str, object], None], bool | str]
)


# Typed predicates for dump; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
class DealPolicyDump(NamedTuple):
    """Immutable named validators for dump callable boundaries."""

    pre_01: Callable[[object, Mapping[str, object]], bool | str]
    pre_02: _PolicyValidator4
    pre_03: _PolicyValidator4
    pre_04: _PolicyValidator4
    pre_05: _PolicyValidator4
    post_06: Callable[[None], bool | str]
    ensure_07: _PolicyValidator5
    ensure_08: _PolicyValidator5
    ensure_09: _PolicyValidator5
    ensure_12: _PolicyValidator5
    ensure_13: _PolicyValidator5
    ensure_14: _PolicyValidator5
    ensure_15: _PolicyValidator5


_DEAL_ARGS_02: Final[
    tuple[
        Callable[[object, Mapping[str, object]], bool | str],
        _PolicyValidator4, _PolicyValidator4, _PolicyValidator4,
        _PolicyValidator4, Callable[[None], bool | str], _PolicyValidator5,
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator5,
        _PolicyValidator5, _PolicyValidator5, _PolicyValidator5,
    ]
] = (
    # pre_01
    (lambda path, value: isinstance(path, Path)),
    # pre_02
    (lambda path, value: path.suffix == '.json'),
    # pre_03
    (lambda path, value: path.parent.is_dir()),
    # pre_04
    (lambda path, value: isinstance(value, dict)),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    # pre_05
    (
        lambda path, value: all(
            (isinstance(cast(object, key), str) and key for key in value),
        )
    ),
    # post_06
    (lambda result: result is None),
    # ensure_07
    (
        lambda path, value, result: path.is_file() and path.stat().st_size > 2
    ),
    # ensure_08
    (
        lambda path, value, result: path.read_text(encoding='utf-8').endswith(
            '\n',
        )
    ),
    # ensure_09
    (
        lambda path, value, result: cast(
            object, json.loads(path.read_text(encoding='utf-8')),
        )
        == value
    ),
    # ensure_12
    (
        lambda path, value, result: path.read_text(encoding='utf-8')
        == json.dumps(value, indent=2, allow_nan=False) + '\n'
    ),
    # ensure_13
    (lambda path, value, result: path.read_bytes().startswith(b'{')),
    # ensure_14
    (
        lambda path, value, result: path.stat().st_size
        == len(path.read_text(encoding='utf-8').encode('utf-8'))
    ),
    # ensure_15
    (
        lambda path, value, result: path.read_text(encoding='utf-8')
        .lstrip()
        .startswith('{')
    ),
)


_DEAL_POLICY_02: Final[DealPolicyDump] = (
    DealPolicyDump(*_DEAL_ARGS_02)
)


@deal.pre(_DEAL_POLICY_02.pre_01)
@deal.pre(_DEAL_POLICY_02.pre_02)
@deal.pre(_DEAL_POLICY_02.pre_03)
@deal.pre(_DEAL_POLICY_02.pre_04)
@deal.pre(_DEAL_POLICY_02.pre_05)
@deal.post(_DEAL_POLICY_02.post_06)
@deal.ensure(_DEAL_POLICY_02.ensure_07)
@deal.ensure(_DEAL_POLICY_02.ensure_08)
@deal.ensure(_DEAL_POLICY_02.ensure_09)
@deal.raises(OSError, TypeError, ValueError)
@deal.has('network', 'read', 'write')
@deal.ensure(_DEAL_POLICY_02.ensure_12)
@deal.ensure(_DEAL_POLICY_02.ensure_13)
@deal.ensure(_DEAL_POLICY_02.ensure_14)
@deal.ensure(_DEAL_POLICY_02.ensure_15)
def dump(path: Path, value: Mapping[str, object]) -> None:
    """Write one UTF-8 JSON record; verification uses the parsed exact payload.

    The read-only mapping annotation preserves heterogeneous payload types.
    The runtime Deal precondition still requires a dictionary, and the
    standard JSON encoder checks serializability and finite numbers.
    """
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )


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


@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_type)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_name)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_plain)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_nul)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_option)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_line)
@deal.pre(_DEAL_POLICY_EXECUTABLE.pre_whitespace)
@deal.post(_DEAL_POLICY_EXECUTABLE.post_type)
@deal.post(_DEAL_POLICY_EXECUTABLE.post_absolute)
@deal.post(_DEAL_POLICY_EXECUTABLE.post_file)
@deal.post(_DEAL_POLICY_EXECUTABLE.post_access)
@deal.post(_DEAL_POLICY_EXECUTABLE.post_normal)
@deal.ensure(_DEAL_POLICY_EXECUTABLE.ensure_basename)
@deal.raises(OSError, FileNotFoundError, ValueError, TypeError)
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
type _TypesetCheck = Callable[[Path, Path, str, Path, bool], bool | str]


class DealPolicyTypeset(NamedTuple):
    """Validate report input, destination isolation, and build-log creation."""

    pre_types: Callable[[object, object, object, object, object], bool | str]
    pre_directory: _TypesetCheck
    pre_bibliography: _TypesetCheck
    pre_absolute: _TypesetCheck
    pre_stem: _TypesetCheck
    pre_plain: _TypesetCheck
    pre_source: _TypesetCheck
    pre_log_parent: _TypesetCheck
    pre_log_file: _TypesetCheck
    pre_distinct: _TypesetCheck
    pre_force: _TypesetCheck
    post_none: Callable[[object], bool | str]
    ensure_evidence: Callable[
        [Path, Path, str, Path, bool, None], bool | str,
    ]


_DEAL_ARGS_TYPESET: Final[
    tuple[
        Callable[[object, object, object, object, object], bool | str],
        _TypesetCheck, _TypesetCheck, _TypesetCheck, _TypesetCheck,
        _TypesetCheck, _TypesetCheck, _TypesetCheck, _TypesetCheck,
        _TypesetCheck, _TypesetCheck, Callable[[object], bool | str],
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


@deal.pre(_DEAL_POLICY_TYPESET.pre_types)
@deal.pre(_DEAL_POLICY_TYPESET.pre_directory)
@deal.pre(_DEAL_POLICY_TYPESET.pre_bibliography)
@deal.pre(_DEAL_POLICY_TYPESET.pre_absolute)
@deal.pre(_DEAL_POLICY_TYPESET.pre_stem)
@deal.pre(_DEAL_POLICY_TYPESET.pre_plain)
@deal.pre(_DEAL_POLICY_TYPESET.pre_source)
@deal.pre(_DEAL_POLICY_TYPESET.pre_log_parent)
@deal.pre(_DEAL_POLICY_TYPESET.pre_log_file)
@deal.pre(_DEAL_POLICY_TYPESET.pre_distinct)
@deal.pre(_DEAL_POLICY_TYPESET.pre_force)
@deal.post(_DEAL_POLICY_TYPESET.post_none)
@deal.ensure(_DEAL_POLICY_TYPESET.ensure_evidence)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    SubprocessError, CalledProcessError, TimeoutExpired,
)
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


@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_argv)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_absolute)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_no_nul)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_cwd)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_cwd_absolute)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_env_keys)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_env_values)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_open)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_writable)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_cwd)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_log_env)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_text_mode)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_timeout_type)
@deal.pre(_DEAL_POLICY_NATIVE_COMMAND.pre_timeout_positive)
@deal.post(_DEAL_POLICY_NATIVE_COMMAND.post_type)
@deal.post(_DEAL_POLICY_NATIVE_COMMAND.post_status)
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_argv)
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_stdout)
@deal.ensure(_DEAL_POLICY_NATIVE_COMMAND.ensure_stderr)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError, TimeoutExpired,
)
# The native boundary never opens a file for writing. The binary wrapper's
# caller owns the already-open descriptor and its write effect; the process
# itself is the explicit syscall effect, including inherited descriptor I/O.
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


@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_argv)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_absolute)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_no_nul)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_cwd)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_cwd_absolute)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_timeout_type)
@deal.pre(_DEAL_POLICY_TEXT_COMMAND.pre_timeout_positive)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_type)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_status)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stdout)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stderr)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stdout_newlines)
@deal.post(_DEAL_POLICY_TEXT_COMMAND.post_stderr_newlines)
@deal.ensure(_DEAL_POLICY_TEXT_COMMAND.ensure_argv)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError,
    TimeoutExpired,
)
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


@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_argv)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_absolute)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_no_nul)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_cwd)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_cwd_absolute)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_env_keys)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_env_values)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_open)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_writable)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_cwd)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_log_env)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_timeout_type)
@deal.pre(_DEAL_POLICY_BINARY_COMMAND.pre_timeout_positive)
@deal.post(_DEAL_POLICY_BINARY_COMMAND.post_none)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, ValueError, TypeError,
    UnicodeDecodeError, SubprocessError, CalledProcessError,
    TimeoutExpired,
)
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


@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_types)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_absolute)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_suffix)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_file)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_size)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_readable)
@deal.pre(_DEAL_POLICY_PDF_TEXT.pre_nul)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_type)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_status)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_stdout)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_stderr)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_nonempty)
@deal.post(_DEAL_POLICY_PDF_TEXT.post_newlines)
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_metadata)
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_pages)
@deal.ensure(_DEAL_POLICY_PDF_TEXT.ensure_preserved)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    UnicodeDecodeError, SubprocessError,
    CalledProcessError, TimeoutExpired,
)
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


@deal.pre(_DEAL_POLICY_RENDER.pre_types)
@deal.pre(_DEAL_POLICY_RENDER.pre_absolute)
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_suffix)
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_file)
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_size)
@deal.pre(_DEAL_POLICY_RENDER.pre_pdf_readable)
@deal.pre(_DEAL_POLICY_RENDER.pre_render_dir)
@deal.pre(_DEAL_POLICY_RENDER.pre_separate_output)
@deal.pre(_DEAL_POLICY_RENDER.pre_path_nul)
@deal.post(_DEAL_POLICY_RENDER.post_none)
@deal.ensure(_DEAL_POLICY_RENDER.ensure_pdf)
@deal.ensure(_DEAL_POLICY_RENDER.ensure_directory)
@deal.ensure(_DEAL_POLICY_RENDER.ensure_images)
@deal.raises(
    OSError, FileNotFoundError, PermissionError, TypeError, ValueError,
    SubprocessError, CalledProcessError, TimeoutExpired,
)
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

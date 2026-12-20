"""Content-addressed provenance for the active Python/Dask/Deal workflow.

This module replaces the earlier build-system-specific hashing helper.
Only Python standard-library SHA-256 and JSON serialization are used.
Both functions are annotated with explicit contracts and return no
probability-model or numerical-validity guarantees.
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
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final, NamedTuple, TypedDict, cast

import deal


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
    if (
        not name or name in ('.', '..') or Path(name).name != name
        or name.startswith('-') or name.strip() != name
        or any(character in name for character in ('\x00', '\n', '\r'))
    ):
        raise ValueError('Expected one plain program name')
    found = shutil.which(name)
    if found is None:
        raise FileNotFoundError(f'Executable not found on PATH: {name}')
    selected = Path(found)
    return selected.parent.resolve() / selected.name

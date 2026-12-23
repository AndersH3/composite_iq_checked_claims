"""Resolve a plain program name without launching it or invoking a shell.

The PATH lookup and executable spelling checks are shared by native report
commands. Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple

import deal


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

"""Content-addressed metadata and deterministic JSON serialization.

Own the byte-level evidence schema, SHA-256 digest and JSON writer
independently
of subprocess execution. The public provenance facade reexports their
identities.
Author/requester: Anders Hellström. AI-assisted development.
"""

import hashlib
import json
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


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_01.pre_01)
# Contract: Before call: path is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_02)
# Contract: Before call: it is not the case that path is an existing directory.
@deal.pre(_DEAL_POLICY_01.pre_03)
# Contract: Before call: path.stat().st_size is less than 1 << 31.
@deal.pre(_DEAL_POLICY_01.pre_04)
# Contract: Before call: path.stat().st_size is at least 0.
@deal.pre(_DEAL_POLICY_01.pre_05)
# Contract: Before call: path must exist on the filesystem.
@deal.pre(_DEAL_POLICY_01.pre_06)
# Contract: Before call: path.name is truthy (nonempty or nonzero).
@deal.pre(_DEAL_POLICY_01.pre_07)
# Contract: Before call: the resolved path of path is an existing file.
@deal.pre(_DEAL_POLICY_01.pre_08)
# Contract: Permit only these exception types to escape: OSError, ValueError.
@deal.raises(OSError, ValueError)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Contract: On return: result is an instance of str.
@deal.post(_DEAL_POLICY_01.post_11)
# Contract: On return: if result is truthy, then the number of items in result
#   equals 64.
@deal.post(_DEAL_POLICY_01.post_12)
# Contract: On return: result contains only ASCII characters.
@deal.post(_DEAL_POLICY_01.post_13)
# Contract: On return: result equals result.lower().
@deal.post(_DEAL_POLICY_01.post_14)
# Contract: On return: for every character in result, character belongs to
#   '0123456789abcdef'.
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


# Contract: Before call: path is an instance of Path.
@deal.pre(_DEAL_POLICY_02.pre_01)
# Contract: Before call: path.suffix equals '.json'.
@deal.pre(_DEAL_POLICY_02.pre_02)
# Contract: Before call: path.parent is an existing directory.
@deal.pre(_DEAL_POLICY_02.pre_03)
# Contract: Before call: value is an instance of dict.
@deal.pre(_DEAL_POLICY_02.pre_04)
# Contract: Before call: for every key in value, (key is an instance of str;
#   and key is truthy).
@deal.pre(_DEAL_POLICY_02.pre_05)
# Contract: On return: result is identical to None.
@deal.post(_DEAL_POLICY_02.post_06)
# Contract: Input/output relation: (path is an existing file; and
#   path.stat().st_size is greater than 2).
@deal.ensure(_DEAL_POLICY_02.ensure_07)
# Contract: Input/output relation: path.read_text(encoding='utf-8') ends with
#   '\n'.
@deal.ensure(_DEAL_POLICY_02.ensure_08)
# Contract: Input/output relation: json.loads(path.read_text(encoding='utf-8'))
#   equals value.
@deal.ensure(_DEAL_POLICY_02.ensure_09)
# Contract: Permit only these exception types to escape: OSError, TypeError,
#   ValueError.
@deal.raises(OSError, TypeError, ValueError)
# Contract: Allow only these declared Deal effects: network, read, write.
@deal.has('network', 'read', 'write')
# Contract: Input/output relation: path.read_text(encoding='utf-8') equals
#   json.dumps(value, indent=2, allow_nan=False) + '\n'.
@deal.ensure(_DEAL_POLICY_02.ensure_12)
# Contract: Input/output relation: path.read_bytes() starts with b'{'.
@deal.ensure(_DEAL_POLICY_02.ensure_13)
# Contract: Input/output relation: path.stat().st_size equals the number of
#   items in path.read_text(encoding='utf-8').encode('utf-8').
@deal.ensure(_DEAL_POLICY_02.ensure_14)
# Contract: Input/output relation: path.read_text(encoding='utf-8').lstrip()
#   starts with '{'.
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

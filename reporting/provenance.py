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
from collections.abc import Callable
from typing import Final, cast
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

import deal


class InputDigest(TypedDict):
    """Repository-relative artifact path and hexadecimal SHA-256 digest.

    Used by simulation and document-only manifests. The hash identifies
    bytes, not the validity of the mathematical claims in those bytes.
    """

    path: str
    sha256: str


# Typed predicates for digest; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
_check_digest_pre_01: Final[Callable[[object], bool | str]] = (
    lambda path: isinstance(path, Path)
)

_check_digest_pre_02: Final[Callable[[Path], bool | str]] = (
    lambda path: path.is_file()
)

_check_digest_pre_03: Final[Callable[[Path], bool | str]] = (
    lambda path: not path.is_dir()
)

_check_digest_pre_04: Final[Callable[[Path], bool | str]] = (
    lambda path: path.stat().st_size < (1 << 31)
)

_check_digest_pre_05: Final[Callable[[Path], bool | str]] = (
    lambda path: path.stat().st_size >= 0
)

_check_digest_pre_06: Final[Callable[[Path], bool | str]] = (
    lambda path: path.exists()
)

_check_digest_pre_07: Final[Callable[[Path], bool | str]] = lambda path: bool(
    path.name,
)

_check_digest_pre_08: Final[Callable[[Path], bool | str]] = (
    lambda path: path.resolve().is_file()
)

# Runtime return-class validation must be able to inspect an arbitrary object.
_check_digest_post_11: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, str)
)

_check_digest_post_12: Final[Callable[[str], bool | str]] = (
    lambda result: not result or len(result) == 64
)

_check_digest_post_13: Final[Callable[[str], bool | str]] = (
    lambda result: result.isascii()
)

_check_digest_post_14: Final[Callable[[str], bool | str]] = (
    lambda result: result == result.lower()
)

_check_digest_post_15: Final[Callable[[str], bool | str]] = lambda result: all(
    character in '0123456789abcdef' for character in result
)


@deal.pre(_check_digest_pre_01)
@deal.pre(_check_digest_pre_02)
@deal.pre(_check_digest_pre_03)
@deal.pre(_check_digest_pre_04)
@deal.pre(_check_digest_pre_05)
@deal.pre(_check_digest_pre_06)
@deal.pre(_check_digest_pre_07)
@deal.pre(_check_digest_pre_08)
@deal.raises(OSError, ValueError)
@deal.has('network', 'read')
@deal.post(_check_digest_post_11)
@deal.post(_check_digest_post_12)
@deal.post(_check_digest_post_13)
@deal.post(_check_digest_post_14)
@deal.post(_check_digest_post_15)
def digest(path: Path) -> str:
    """SHA-256 of exactly the file bytes; no source-version claim is
    inferred.
    """
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    # Runtime remains strict even when the Deal linter substitutes an
    # abstract empty string for an external hashlib call.
    if len(checksum) != 64:
        raise ValueError('SHA-256 digest is not 64 hexadecimal characters')
    return checksum


# Typed predicates for dump; input and result types mirror its signature.
# Preserve the complete original lambda and its runtime argument names.
# The runtime class check accepts an arbitrary object before any domain check.
_check_dump_pre_01: Final[
    Callable[[object, Mapping[str, object]], bool | str]
] = lambda path, value: isinstance(path, Path)

_check_dump_pre_02: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = (lambda path, value: path.suffix == '.json')

_check_dump_pre_03: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: path.parent.is_dir()

_check_dump_pre_04: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: isinstance(value, dict)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_check_dump_pre_05: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: all(
    isinstance(cast(object, key), str) and key for key in value
)

_check_dump_post_06: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_check_dump_ensure_07: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (lambda path, value, result: path.is_file() and path.stat().st_size > 2)

_check_dump_ensure_08: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.read_text(encoding='utf-8').endswith('\n')

_check_dump_ensure_09: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: cast(
        object, json.loads(path.read_text(encoding='utf-8')),
    )
    == value
)

_check_dump_ensure_12: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: path.read_text(encoding='utf-8')
    == json.dumps(value, indent=2, allow_nan=False) + '\n'
)

_check_dump_ensure_13: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.read_bytes().startswith(b'{')

_check_dump_ensure_14: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.stat().st_size == len(
    path.read_text(encoding='utf-8').encode('utf-8'),
)

_check_dump_ensure_15: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: path.read_text(encoding='utf-8')
    .lstrip()
    .startswith('{')
)


@deal.pre(_check_dump_pre_01)
@deal.pre(_check_dump_pre_02)
@deal.pre(_check_dump_pre_03)
@deal.pre(_check_dump_pre_04)
@deal.pre(_check_dump_pre_05)
@deal.post(_check_dump_post_06)
@deal.ensure(_check_dump_ensure_07)
@deal.ensure(_check_dump_ensure_08)
@deal.ensure(_check_dump_ensure_09)
@deal.raises(OSError, TypeError, ValueError)
@deal.has('network', 'read', 'write')
@deal.ensure(_check_dump_ensure_12)
@deal.ensure(_check_dump_ensure_13)
@deal.ensure(_check_dump_ensure_14)
@deal.ensure(_check_dump_ensure_15)
def dump(path: Path, value: Mapping[str, object]) -> None:
    """Write one UTF-8 JSON record; verification uses the parsed exact payload.

    The read-only mapping annotation preserves heterogeneous payload types.
    The runtime Deal precondition still requires a dictionary, and the
    standard JSON encoder checks serializability and finite numbers.
    """
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )

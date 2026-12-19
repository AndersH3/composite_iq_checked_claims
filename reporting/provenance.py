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
_CHECK_DIGEST_PRE_01: Final[Callable[[object], bool | str]] = (
    lambda path: isinstance(path, Path)
)

_CHECK_DIGEST_PRE_02: Final[Callable[[Path], bool | str]] = (
    lambda path: path.is_file()
)

_CHECK_DIGEST_PRE_03: Final[Callable[[Path], bool | str]] = (
    lambda path: not path.is_dir()
)

_CHECK_DIGEST_PRE_04: Final[Callable[[Path], bool | str]] = (
    lambda path: path.stat().st_size < (1 << 31)
)

_CHECK_DIGEST_PRE_05: Final[Callable[[Path], bool | str]] = (
    lambda path: path.stat().st_size >= 0
)

_CHECK_DIGEST_PRE_06: Final[Callable[[Path], bool | str]] = (
    lambda path: path.exists()
)

_CHECK_DIGEST_PRE_07: Final[Callable[[Path], bool | str]] = lambda path: bool(
    path.name,
)

_CHECK_DIGEST_PRE_08: Final[Callable[[Path], bool | str]] = (
    lambda path: path.resolve().is_file()
)

# Runtime return-class validation must be able to inspect an arbitrary object.
_CHECK_DIGEST_POST_11: Final[Callable[[object], bool | str]] = (
    lambda result: isinstance(result, str)
)

_CHECK_DIGEST_POST_12: Final[Callable[[str], bool | str]] = (
    lambda result: not result or len(result) == 64
)

_CHECK_DIGEST_POST_13: Final[Callable[[str], bool | str]] = (
    lambda result: result.isascii()
)

_CHECK_DIGEST_POST_14: Final[Callable[[str], bool | str]] = (
    lambda result: result == result.lower()
)

_CHECK_DIGEST_POST_15: Final[Callable[[str], bool | str]] = lambda result: all(
    character in '0123456789abcdef' for character in result
)


@deal.pre(_CHECK_DIGEST_PRE_01)
@deal.pre(_CHECK_DIGEST_PRE_02)
@deal.pre(_CHECK_DIGEST_PRE_03)
@deal.pre(_CHECK_DIGEST_PRE_04)
@deal.pre(_CHECK_DIGEST_PRE_05)
@deal.pre(_CHECK_DIGEST_PRE_06)
@deal.pre(_CHECK_DIGEST_PRE_07)
@deal.pre(_CHECK_DIGEST_PRE_08)
@deal.raises(OSError, ValueError)
@deal.has('network', 'read')
@deal.post(_CHECK_DIGEST_POST_11)
@deal.post(_CHECK_DIGEST_POST_12)
@deal.post(_CHECK_DIGEST_POST_13)
@deal.post(_CHECK_DIGEST_POST_14)
@deal.post(_CHECK_DIGEST_POST_15)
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
_CHECK_DUMP_PRE_01: Final[
    Callable[[object, Mapping[str, object]], bool | str]
] = lambda path, value: isinstance(path, Path)

_CHECK_DUMP_PRE_02: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = (lambda path, value: path.suffix == '.json')

_CHECK_DUMP_PRE_03: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: path.parent.is_dir()

_CHECK_DUMP_PRE_04: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: isinstance(value, dict)

# Runtime class checks widen the inspected value to object; no schema
# or narrower type is asserted, and Deal still evaluates isinstance.
_CHECK_DUMP_PRE_05: Final[
    Callable[[Path, Mapping[str, object]], bool | str]
] = lambda path, value: all(
    isinstance(cast(object, key), str) and key for key in value
)

_CHECK_DUMP_POST_06: Final[Callable[[None], bool | str]] = (
    lambda result: result is None
)

_CHECK_DUMP_ENSURE_07: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (lambda path, value, result: path.is_file() and path.stat().st_size > 2)

_CHECK_DUMP_ENSURE_08: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.read_text(encoding='utf-8').endswith('\n')

_CHECK_DUMP_ENSURE_09: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: cast(
        object, json.loads(path.read_text(encoding='utf-8')),
    )
    == value
)

_CHECK_DUMP_ENSURE_12: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: path.read_text(encoding='utf-8')
    == json.dumps(value, indent=2, allow_nan=False) + '\n'
)

_CHECK_DUMP_ENSURE_13: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.read_bytes().startswith(b'{')

_CHECK_DUMP_ENSURE_14: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = lambda path, value, result: path.stat().st_size == len(
    path.read_text(encoding='utf-8').encode('utf-8'),
)

_CHECK_DUMP_ENSURE_15: Final[
    Callable[[Path, Mapping[str, object], None], bool | str]
] = (
    lambda path, value, result: path.read_text(encoding='utf-8')
    .lstrip()
    .startswith('{')
)


@deal.pre(_CHECK_DUMP_PRE_01)
@deal.pre(_CHECK_DUMP_PRE_02)
@deal.pre(_CHECK_DUMP_PRE_03)
@deal.pre(_CHECK_DUMP_PRE_04)
@deal.pre(_CHECK_DUMP_PRE_05)
@deal.post(_CHECK_DUMP_POST_06)
@deal.ensure(_CHECK_DUMP_ENSURE_07)
@deal.ensure(_CHECK_DUMP_ENSURE_08)
@deal.ensure(_CHECK_DUMP_ENSURE_09)
@deal.raises(OSError, TypeError, ValueError)
@deal.has('network', 'read', 'write')
@deal.ensure(_CHECK_DUMP_ENSURE_12)
@deal.ensure(_CHECK_DUMP_ENSURE_13)
@deal.ensure(_CHECK_DUMP_ENSURE_14)
@deal.ensure(_CHECK_DUMP_ENSURE_15)
def dump(path: Path, value: Mapping[str, object]) -> None:
    """Write one UTF-8 JSON record; verification uses the parsed exact payload.

    The read-only mapping annotation preserves heterogeneous payload types.
    The runtime Deal precondition still requires a dictionary, and the
    standard JSON encoder checks serializability and finite numbers.
    """
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )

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
from dataclasses import dataclass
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
@dataclass(frozen=True, slots=True)
class DealPolicyDigest:

    """Immutable named validators for digest callable boundaries."""

    pre_01: Callable[[object], bool | str]
    pre_02: Callable[[Path], bool | str]
    pre_03: Callable[[Path], bool | str]
    pre_04: Callable[[Path], bool | str]
    pre_05: Callable[[Path], bool | str]
    pre_06: Callable[[Path], bool | str]
    pre_07: Callable[[Path], bool | str]
    pre_08: Callable[[Path], bool | str]
    post_11: Callable[[object], bool | str]
    post_12: Callable[[str], bool | str]
    post_13: Callable[[str], bool | str]
    post_14: Callable[[str], bool | str]
    post_15: Callable[[str], bool | str]


_DEAL_POLICY_01: Final[DealPolicyDigest] = DealPolicyDigest(
    pre_01=(lambda path: isinstance(path, Path)),
    pre_02=(lambda path: path.is_file()),
    pre_03=(lambda path: not path.is_dir()),
    pre_04=(lambda path: path.stat().st_size < 1 << 31),
    pre_05=(lambda path: path.stat().st_size >= 0),
    pre_06=(lambda path: path.exists()),
    pre_07=(lambda path: bool(path.name)),
    pre_08=(lambda path: path.resolve().is_file()),
    # Runtime return-class validation must be able to inspect an arbitrary
    # object.
    post_11=(lambda result: isinstance(result, str)),
    post_12=(lambda result: not result or len(result) == 64),
    post_13=(lambda result: result.isascii()),
    post_14=(lambda result: result == result.lower()),
    post_15=(
        lambda result: all(
            (character in '0123456789abcdef' for character in result),
        )
    ),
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
@dataclass(frozen=True, slots=True)
class DealPolicyDump:

    """Immutable named validators for dump callable boundaries."""

    pre_01: Callable[[object, Mapping[str, object]], bool | str]
    pre_02: Callable[[Path, Mapping[str, object]], bool | str]
    pre_03: Callable[[Path, Mapping[str, object]], bool | str]
    pre_04: Callable[[Path, Mapping[str, object]], bool | str]
    pre_05: Callable[[Path, Mapping[str, object]], bool | str]
    post_06: Callable[[None], bool | str]
    ensure_07: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_08: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_09: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_12: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_13: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_14: Callable[[Path, Mapping[str, object], None], bool | str]
    ensure_15: Callable[[Path, Mapping[str, object], None], bool | str]


_DEAL_POLICY_02: Final[DealPolicyDump] = DealPolicyDump(
    pre_01=(lambda path, value: isinstance(path, Path)),
    pre_02=(lambda path, value: path.suffix == '.json'),
    pre_03=(lambda path, value: path.parent.is_dir()),
    pre_04=(lambda path, value: isinstance(value, dict)),
    # Runtime class checks widen the inspected value to object; no schema
    # or narrower type is asserted, and Deal still evaluates isinstance.
    pre_05=(
        lambda path, value: all(
            (isinstance(cast(object, key), str) and key for key in value),
        )
    ),
    post_06=(lambda result: result is None),
    ensure_07=(
        lambda path, value, result: path.is_file() and path.stat().st_size > 2
    ),
    ensure_08=(
        lambda path, value, result: path.read_text(encoding='utf-8').endswith(
            '\n',
        )
    ),
    ensure_09=(
        lambda path, value, result: cast(
            object, json.loads(path.read_text(encoding='utf-8')),
        )
        == value
    ),
    ensure_12=(
        lambda path, value, result: path.read_text(encoding='utf-8')
        == json.dumps(value, indent=2, allow_nan=False) + '\n'
    ),
    ensure_13=(lambda path, value, result: path.read_bytes().startswith(b'{')),
    ensure_14=(
        lambda path, value, result: path.stat().st_size
        == len(path.read_text(encoding='utf-8').encode('utf-8'))
    ),
    ensure_15=(
        lambda path, value, result: path.read_text(encoding='utf-8')
        .lstrip()
        .startswith('{')
    ),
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

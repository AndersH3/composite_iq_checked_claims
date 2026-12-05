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


@deal.pre(lambda path: isinstance(path, Path))
@deal.pre(lambda path: path.is_file())
@deal.pre(lambda path: not path.is_dir())
@deal.pre(lambda path: path.stat().st_size < 2 ** 31)
@deal.pre(lambda path: path.stat().st_size >= 0)
@deal.pre(lambda path: path.exists())
@deal.pre(lambda path: bool(path.name))
@deal.pre(lambda path: path.resolve().is_file())
@deal.raises(OSError, ValueError)
@deal.has("network", "read")
@deal.post(lambda result: isinstance(result, str))
@deal.post(lambda result: not result or len(result) == 64)
@deal.post(lambda result: result.isascii())
@deal.post(lambda result: result == result.lower())
@deal.post(lambda result: all(character in "0123456789abcdef" for character in result))
def digest(path: Path) -> str:
    """SHA-256 of exactly the file bytes; no source-version claim is inferred."""
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    # Runtime remains strict even when the Deal linter substitutes an
    # abstract empty string for an external hashlib call.
    if len(checksum) != 64:
        raise ValueError("SHA-256 digest is not 64 hexadecimal characters")
    return checksum


@deal.pre(lambda path, value: isinstance(path, Path))
@deal.pre(lambda path, value: path.suffix == ".json")
@deal.pre(lambda path, value: path.parent.is_dir())
@deal.pre(lambda path, value: isinstance(value, dict))
@deal.pre(lambda path, value: all(isinstance(key, str) and key for key in value))
@deal.post(lambda result: result is None)
@deal.ensure(lambda path, value, result: path.is_file() and path.stat().st_size > 2)
@deal.ensure(lambda path, value, result: path.read_text(encoding="utf-8").endswith("\n"))
@deal.ensure(lambda path, value, result: json.loads(path.read_text(encoding="utf-8")) == value)
@deal.raises(OSError, TypeError, ValueError)
@deal.has("network", "read", "write")
@deal.ensure(lambda path, value, result: path.read_text(encoding="utf-8") == json.dumps(value, indent=2, allow_nan=False) + "\n")
@deal.ensure(lambda path, value, result: path.read_bytes().startswith(b"{"))
@deal.ensure(lambda path, value, result: path.stat().st_size == len(path.read_text(encoding="utf-8").encode("utf-8")))
@deal.ensure(lambda path, value, result: path.read_text(encoding="utf-8").lstrip().startswith("{"))
def dump(path: Path, value: Mapping[str, object]) -> None:
    """Write one UTF-8 JSON record; verification uses the parsed exact payload.

    The read-only mapping annotation preserves heterogeneous payload types.
    The runtime Deal precondition still requires a dictionary, and the
    standard JSON encoder checks serializability and finite numbers.
    """
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")

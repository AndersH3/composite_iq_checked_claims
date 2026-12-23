"""Validate retained numerical evidence and the canonical book inventory.

This document-build input layer hashes existing simulation files, never
reruns a numerical experiment, and preserves the exact source manifest.
Researcher/requester: Anders Hellström. AI-assisted refactoring.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from json import JSONDecodeError
from pathlib import Path
from typing import Final, Literal, NamedTuple, TypedDict, cast

import deal

from reporting.provenance import InputDigest, digest

ROOT = Path(__file__).resolve().parents[1]
BOOK_MANIFEST = ROOT.joinpath('library', 'latex', 'books.txt')
# The structural audit validates both book types per project; this consumer
# preserves manifest order and refuses an incomplete or duplicate inventory.
BOOK_ROWS = tuple(
    tuple(line.split())
    for line in BOOK_MANIFEST.read_text(encoding='utf-8').splitlines()
)
if len(BOOK_ROWS) != 8 or any(len(row) != 3 for row in BOOK_ROWS):
    raise ValueError('Expected eight unique books, two styles per project')
if (
    len({(row[0], row[1]) for row in BOOK_ROWS}) != 8
    or len({(row[0], row[2]) for row in BOOK_ROWS}) != 8
    or len({row[0] for row in BOOK_ROWS}) != 4
    or any(
        row[2] not in ('report_style', 'simulation_style') for row in BOOK_ROWS
    )
):
    raise ValueError('Expected eight unique books, two styles per project')
DOCUMENTS = tuple((project, stem) for project, stem, _ in BOOK_ROWS)
CAMPAIGN: Final[Path] = ROOT.joinpath('reporting', 'run.json')


class RetainedData(TypedDict):
    """Evidence of a checked numerical-input inventory for document rebuilds.

    The manifest describes the retained simulation files, not a newly
    executed simulation or a proof of the underlying statistical model.
    """

    verified: bool
    campaign_sha256: str
    run_schema: Literal['dask-simulation-reports-v1']
    inputs: list[InputDigest]


# Shared exact callable signatures for record fields and tuple slots.
type _PolicyValidator1 = Callable[[object], bool | str]
type _PolicyValidator2 = Callable[[RetainedData], bool | str]


# Typed predicates for retained_data; input and result types mirror its
# signature.
# Preserve the complete original lambda and its runtime argument names.
class DealPolicyRetainedData(NamedTuple):
    """Immutable named validators for retained data."""

    post_03: _PolicyValidator1 = lambda result: (
        isinstance(result, dict)
        and cast(Mapping[object, object], result)['verified'] is True
    )
    # Runtime class checks widen the inspected value to object; no schema

    # or narrower type is asserted, and Deal still evaluates isinstance.
    post_04: _PolicyValidator2 = lambda result: (
        isinstance(cast(object, result['inputs']), list)
        and len(result['inputs']) >= 20
    )
    post_08: _PolicyValidator2 = lambda result: (
        result['run_schema'] == 'dask-simulation-reports-v1'
    )
    ensure_09: _PolicyValidator2 = lambda result: (
        result['campaign_sha256'] == digest(CAMPAIGN)
    )


_DEAL_POLICY_01: Final[DealPolicyRetainedData] = DealPolicyRetainedData()


@dataclass(frozen=True, slots=True)
class DealPolicyRetainedDataCollectionChecks:
    """Typed collection and nested-scope predicate checks."""

    post_05: _PolicyValidator2
    post_06: _PolicyValidator2
    post_07: _PolicyValidator2
    post_12: _PolicyValidator2
    post_13: _PolicyValidator2
    post_14: _PolicyValidator2
    post_15: _PolicyValidator2


_DEAL_POLICY_01_COLLECTION: Final[DealPolicyRetainedDataCollectionChecks] = (
    DealPolicyRetainedDataCollectionChecks(
        post_05=(
            lambda result: all(
                (
                    '/simulation-data/' in row['path']
                    for row in result['inputs']
                ),
            )
        ),
        post_06=(
            lambda result: all(
                (len(row['sha256']) == 64 for row in result['inputs']),
            )
        ),
        post_07=(
            lambda result: (
                len({row['path'] for row in result['inputs']})
                == len(result['inputs'])
            )
        ),
        post_12=(
            lambda result: all(
                (
                    row['path'].startswith('analyses/')
                    for row in result['inputs']
                ),
            )
        ),
        post_13=(
            lambda result: all(
                (
                    row['path'].endswith(('.csv', '.tex', '.json'))
                    for row in result['inputs']
                ),
            )
        ),
        post_14=(
            lambda result: all(
                (set(row) == {'path', 'sha256'} for row in result['inputs']),
            )
        ),
        post_15=(
            lambda result: all(
                (
                    all(
                        (
                            character in '0123456789abcdef'
                            for character in row['sha256']
                        ),
                    )
                    for row in result['inputs']
                ),
            )
        ),
    )
)


# Contract: Before call: CAMPAIGN is an existing file.
@deal.pre(CAMPAIGN.is_file)
# Contract: Before call: (ROOT is an existing directory; and
#   ROOT.joinpath('analyses') is an existing directory).
@deal.pre(lambda: ROOT.is_dir() and ROOT.joinpath('analyses').is_dir())
# Contract: On return: (result is an instance of dict; and cast(Mapping[object,
#   object], result)['verified'] is identical to True).
@deal.post(_DEAL_POLICY_01.post_03)
# Contract: On return: (result['inputs'] is an instance of list; and the number
#   of items in result['inputs'] is at least 20).
@deal.post(_DEAL_POLICY_01.post_04)
# Contract: On return: for every row in result['inputs'], '/simulation-data/'
#   belongs to row['path'].
@deal.post(_DEAL_POLICY_01_COLLECTION.post_05)
# Contract: On return: for every row in result['inputs'], the number of items
#   in row['sha256'] equals 64.
@deal.post(_DEAL_POLICY_01_COLLECTION.post_06)
# Contract: On return: the number of items in {row['path'] for row in
#   result['inputs']} equals the number of items in result['inputs'].
@deal.post(_DEAL_POLICY_01_COLLECTION.post_07)
# Contract: On return: result['run_schema'] equals
#   'dask-simulation-reports-v1'.
@deal.post(_DEAL_POLICY_01.post_08)
# Contract: Input/output relation: result['campaign_sha256'] equals
#   digest(CAMPAIGN).
@deal.ensure(_DEAL_POLICY_01.ensure_09)
# Contract: Permit only these exception types to escape: OSError, ValueError,
#   TypeError, KeyError, JSONDecodeError.
@deal.raises(OSError, ValueError, TypeError, KeyError, JSONDecodeError)
# Contract: Allow only these declared Deal effects: network, read.
@deal.has('network', 'read')
# Contract: On return: for every row in result['inputs'], row['path'] starts
#   with 'analyses/'.
@deal.post(_DEAL_POLICY_01_COLLECTION.post_12)
# Contract: On return: for every row in result['inputs'], row['path'] ends with
#   ('.csv', '.tex', '.json').
@deal.post(_DEAL_POLICY_01_COLLECTION.post_13)
# Contract: On return: for every row in result['inputs'], the set of row equals
#   {'path', 'sha256'}.
@deal.post(_DEAL_POLICY_01_COLLECTION.post_14)
# Contract: On return: for every row in result['inputs'], for every character
#   in row['sha256'], character belongs to '0123456789abcdef'.
@deal.post(_DEAL_POLICY_01_COLLECTION.post_15)
def retained_data() -> RetainedData:
    """Snapshot current Python/Dask data without calling a native simulator.

    Input contents are version-controlled and hashed at build time. This
    function checks that the source manifest describes a Dask experiment;
    it does not assert unchanged bytes from an earlier removed campaign.
    """
    # The retained file is decoded data, not a typed manifest until
    # checked. Only its schema discriminator is consumed here.
    raw_run: object = cast(
        object, json.loads(CAMPAIGN.read_text(encoding='utf-8')),
    )
    if not isinstance(raw_run, dict):
        raise ValueError('Expected a JSON object for the simulation manifest')
    run = cast(dict[object, object], raw_run)
    if run['schema'] != 'dask-simulation-reports-v1':
        raise ValueError('Expected the Python/Dask simulation source manifest')
    paths: list[Path] = []
    for project in sorted({row[0] for row in DOCUMENTS}):
        folder = ROOT.joinpath('analyses', project, 'simulation-data')
        # A draft may legitimately have no new numerical assets yet.
        if project == 'iq-test-differences' and not folder.exists():
            continue
        paths.extend(
            path
            for path in folder.iterdir()
            if path.is_file()
            and path.suffix in {'.csv', '.tex', '.json'}
            and not path.name.startswith('historical')
        )
    if len(paths) < 20:
        raise ValueError('Missing active Dask simulation assets')
    inputs: list[InputDigest] = [
        {'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(path)}
        for path in sorted(set(paths))
    ]
    return {
        'verified': True,
        'campaign_sha256': digest(CAMPAIGN),
        'run_schema': 'dask-simulation-reports-v1',
        'inputs': inputs,
    }


# Shared exact callable signatures for record fields and tuple slots.

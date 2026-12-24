#!/usr/bin/env bash
# Enforce canonical Python statistical sources and Rocq library ownership.
# This is a structural audit, not a proof of model correctness.
set -euo pipefail
cd "$(dirname "$0")/.."
python="${1:-python3}"

for source in \
  library/python/numeric.py library/python/statistics.py library/python/moments.py \
  proofs/rocq/library/FiniteSum.v proofs/rocq/library/FiniteConditionalCovariance.v \
  proofs/rocq/library/ListPoolingAlgebra.v proofs/rocq/library/FourContrastCovariance.v \
  proofs/rocq/library/SampleContrastCauchy.v \
  reporting/simulate.py reporting/assets.py reporting/provenance.py
do
  test -f "$source" || { echo "Missing canonical source: $source" >&2; exit 1; }
done

# Every maintained proof belongs to the language-specific tree. Reject
# stray tracked Rocq modules rather than silently ignoring them.
outside_proofs=$(git ls-files -- '*.v' ':(exclude)proofs/rocq/**')
if [[ -n "$outside_proofs" ]]; then
  printf 'Rocq sources outside proofs/rocq:\n%s\n' "$outside_proofs" >&2
  exit 1
fi

for project in hoeflin-ferguson towers-multiple-test-admissions sequential-conditional-means iq-test-differences
do
  test -d "proofs/rocq/analyses/$project" || exit 1
  if test -d "analyses/$project/scripts"; then
    # Inspect the actual import statement, not the formatting of its
    # imported names. This accepts grouped and multiline imports without
    # counting comments or strings as canonical-library dependencies.
    if ! "$python" - "analyses/$project/scripts/"*.py <<'PYTHON'
"""Require an absolute import of the canonical finite-real predicate."""
import ast
import sys
import tokenize

consumer = False
for path in sys.argv[1:]:
    with tokenize.open(path) as source:
        syntax = ast.parse(source.read(), filename=path)
    consumer |= any(
        isinstance(node, ast.ImportFrom)
        and node.level == 0
        and node.module == "library.python.numeric"
        and any(alias.name == "finite_real" for alias in node.names)
        for node in ast.walk(syntax)
    )
raise SystemExit(0 if consumer else 1)
PYTHON
    then
      echo "Missing shared numeric consumer or invalid Python source: $project" >&2
      exit 1
    fi
    # Reject duplicate implementations under either the old private or
    # the new public spelling. Importing the shared function is allowed.
    if grep -Eq '^[[:space:]]*def[[:space:]]+(_finite|finite_real)[[:space:]]*\(' "analyses/$project/scripts/"*.py; then
      echo "Duplicate finite-real helper in $project" >&2
      exit 1
    fi
  fi
done

if git grep -n -E '^def (partial_moment|merge_moments)\(' -- '*.py' ':(exclude)library/python/moments.py'; then
  echo 'Duplicate centered-moment implementation outside canonical library' >&2
  exit 1
fi

# Stop find itself at the first match rather than terminating the consumer
# early and risking SIGPIPE in the producer under pipefail.
retired_source=$(find . -path './.git' -prune -o -type f \( -name '*.adb' -o -name '*.ads' -o -name '*.gpr' \) -print -quit)
if [[ -n "$retired_source" ]]; then
  echo "Retired compiler source or intermediate found in the working tree" >&2
  exit 1
fi
echo "Canonical Python/Rocq source ownership and retired-source exclusion: OK"

#!/usr/bin/env bash
# Validate a numbered repository-wide refactoring revision and retain
# diagnostic evidence even when a lint, regression or analyzer gate fails.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
set -Eeuo pipefail

# The caller must ShellCheck and syntax-check this file before execution.
# Pulling, merging and selecting the branch are explicit caller actions.
cd "$(dirname "$0")/.."
revision=${1:?Usage: bash scripts/validate_refactor.sh REVISION}
[[ "$revision" =~ ^[1-9][0-9]*$ ]] || {
    echo 'Revision must be a positive decimal integer' >&2
    exit 2
}
test "$(git branch --show-current)" = "refactor/repository-wide-20261128"
python="$PWD/.venv/bin/python"
prospector_python="$PWD/.venv-prospector/bin/python"
test -x "$python"
test -x "$prospector_python"
logdir="$HOME/validation-logs/repository-refactor-20261128"
mkdir -p "$logdir"
run_dir=$(mktemp -d "$logdir/r$revision-XXXXXXXX")
archive="$HOME/python-analysis-r$revision.tar.gz"

git log -5 --oneline | tee "$run_dir/git-log.txt"
git status -sb | tee "$run_dir/git-status.txt"
git rev-parse HEAD > "$run_dir/source-commit.txt"

# Preserve the status of the first failed phase. The full check itself
# retains all static-analysis findings, including expected negatives.
status=0
if make lint PYTHON="$python" \
    2>&1 | tee "$run_dir/deal-lint-r$revision.log" &&
    "$python" -m pytest -vv \
    tests/test_numeric_contracts.py \
    tests/test_static_lint_contracts.py \
    tests/test_contract_coverage.py \
    tests/test_sequential_arbitrary_n.py \
    tests/test_dask_block_scale.py \
    tests/test_dask_simulations.py \
    2>&1 | tee "$run_dir/statistics-test-r$revision.log" &&
    /usr/bin/time -v make check PYTHON="$python" \
    PROSPECTOR_PYTHON="$prospector_python" \
    ANALYSIS_OUTPUT="$run_dir/python-analysis-r$revision" \
    LATEX_ANALYSIS_OUTPUT="$run_dir/latex-analysis-r$revision" \
    2>&1 | tee "$run_dir/python-analysis-r$revision.log"
then
    printf 'R%s validation: PASS\n' "$revision"
else
    status=$?
    printf 'R%s validation: FAIL (%s)\n' "$revision" "$status"
fi

printf '%s\n' "$status" > "$run_dir/exit-status.txt"
# Write a fresh archive atomically so an interrupted tar does not destroy
# the last successful archive for this revision.
temporary=$(mktemp "$HOME/.python-analysis-r$revision-XXXXXXXX.tar.gz")
trap 'rm -f -- "$temporary"' EXIT
tar -czf "$temporary" -C "$run_dir" .
gzip -t "$temporary"
mv -f -- "$temporary" "$archive"
ls -lh "$archive"
printf 'Diagnostic directory: %s\n' "$run_dir"
exit "$status"

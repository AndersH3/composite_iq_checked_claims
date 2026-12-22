#!/usr/bin/env bash
# Run native validation against one explicitly approved repository commit
# on computer5, without GitHub Actions, credentials, or remote job execution.
# Researcher/requester: Anders Hellström. AI-assisted development.
set -Eeuo pipefail
umask 077

if [[ $# -lt 2 || $# -gt 3 ]]; then
    echo 'Usage: bash scripts/run_computer5_validation.sh REVISION EXPECTED_COMMIT [BASELINE_RUN]' >&2
    exit 2
fi
revision=$1
expected=$2
[[ "$revision" =~ ^[1-9][0-9]*$ && "$expected" =~ ^[0-9a-f]{40}$ ]]
baseline=
if [[ $# -eq 3 ]]; then
    baseline=$(realpath -- "$3")
    [[ -d "$baseline" ]]
fi
cd "$(dirname "$0")/.."
for tool in git make shellcheck flock jq chktex lacheck; do
    command -v "$tool" >/dev/null
done
# This is deliberately not a GitHub agent: only checked-out, reviewed commits
# are accepted. No fork refs, PR jobs, arbitrary expressions or auto-pull.
[[ $(git branch --show-current) == refactor/repository-wide-20261128 ]]
[[ $(git rev-parse HEAD) == "$expected" ]]
[[ -z $(git status --porcelain) ]]
test -x .venv/bin/python
test -x .venv-prospector/bin/python
.venv/bin/python -c 'import sys; raise SystemExit(sys.version_info[:2] != (3, 13))'
logdir="$HOME/validation-logs/repository-refactor-20261128"
mkdir -p "$logdir"
exec 9>"$logdir/computer5.lock"
flock -n 9 || { echo 'Another native validation is running' >&2; exit 2; }
archive="$HOME/python-analysis-r$revision.tar.gz"
if [[ -e "$archive" ]]; then
    echo "Refusing to overwrite existing native evidence: $archive" >&2
    exit 2
fi

# Check ALL tracked shell scripts, including this runner, before invoking
# any subordinate repository script. Never modify the checked-out source.
git ls-files -z '*.sh' | xargs -0 -r shellcheck --severity=warning
bash -n scripts/validate_refactor.sh
bash -n scripts/compare_lint_cycles.sh
status=0
bash scripts/validate_refactor.sh "$revision" || status=$?
[[ $(git rev-parse HEAD) == "$expected" && -z $(git status --porcelain) ]] || {
    echo 'Source changed during validation; evidence is ineligible.' >&2
    exit 2
}
(( status == 0 )) || exit "$status"
if [[ -z "$baseline" ]]; then
    echo 'Native validation complete. No comparison baseline supplied; this is calibration only.'
    exit 0
fi

# Locate the freshly generated run by its exact evidence archive, without
# inferring which potentially older rN directory was produced.
comparison=$(mktemp -d "$logdir/comparison-r$revision-XXXXXXXX")
tar -xzf "$archive" -C "$comparison"
bash scripts/compare_lint_cycles.sh "$baseline" "$comparison" \
    2>&1 | tee "$comparison/50-percent-gate.txt"

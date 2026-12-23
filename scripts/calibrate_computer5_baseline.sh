#!/usr/bin/env bash
# Measure the already accepted R83 source in the current computer5 analysis
# environments. Never use a candidate as its own baseline or advance R83.
# Researcher/requester: Anders Hellström. AI-assisted implementation.
set -Eeuo pipefail
umask 077

if [[ $# -ne 3 ]]; then
    echo 'Usage: calibrate_computer5_baseline.sh LOG_ROOT PYTHON PROSPECTOR_PYTHON' >&2
    exit 2
fi
root=$1
python=$2
prospector_python=$3
[[ "$root" == /* && "$python" == /* && "$prospector_python" == /* ]]
[[ -x "$python" && -x "$prospector_python" ]]
mkdir -p "$root"
expected=0775549c1cb8fc7bccd7ec741ffca12999f27347
baseline="$root/accepted-baseline"

# An existing baseline is never replaced silently. The comparator later
# checks its complete native evidence, exact file inventory and environment.
if [[ -e "$baseline" || -L "$baseline" ]]; then
    [[ -d "$baseline" && ! -L "$baseline" ]]
    [[ $(cat "$baseline/source-commit.txt") == "$expected" ]]
    [[ $(cat "$baseline/exit-status.txt") == 0 ]]
    printf 'Retaining existing R83 baseline: %s\n' "$baseline"
    exit 0
fi

git cat-file -e "$expected^{commit}"
git merge-base --is-ancestor "$expected" HEAD
run=$(mktemp -d "$root/calibration-r83-XXXXXXXX")
tree=$(mktemp -d "${RUNNER_TEMP:?Runner temporary directory is required}/iq-r83-XXXXXXXX")
# Work only in a disposable detached checkout. The installed interpreter
# paths remain absolute, preserving their virtual environments.
git worktree add --detach "$tree" "$expected"
cleanup() {
    git worktree remove --force "$tree"
}
trap cleanup EXIT
(
    cd "$tree"
    test "$(git rev-parse HEAD)" = "$expected"
    printf '%s\n' "$expected" > "$run/source-commit.txt"
    git status -sb > "$run/git-status.txt"
    test -z "$(git status --porcelain)"
    git ls-files -z '*.sh' | xargs -0 -r shellcheck --severity=warning
    status=0
    /usr/bin/time -v make check PYTHON="$python" \
        PROSPECTOR_PYTHON="$prospector_python" \
        ANALYSIS_OUTPUT="$run/python-analysis-r83" \
        LATEX_ANALYSIS_OUTPUT="$run/latex-analysis-r83" \
        2>&1 | tee "$run/full-check.log" || status=$?
    if [[ "$(git rev-parse HEAD)" != "$expected" || -n "$(git status --porcelain)" ]]; then
        status=2
    fi
    printf '%s\n' "$status" > "$run/exit-status.txt"
    tar -czf "$run.tar.gz" -C "$run" .
    gzip -t "$run.tar.gz"
    (( status == 0 )) || exit "$status"
)
# Preserve the calibration archive and publish only the successful,
# preapproved R83 measurement, not a new source revision.
[[ ! -e "$baseline" && ! -L "$baseline" ]]
mv -T --no-clobber -- "$run" "$baseline"
[[ ! -e "$run" ]]
printf 'Calibrated R83 on computer5: %s (archive %s.tar.gz)\n' "$baseline" "$run"

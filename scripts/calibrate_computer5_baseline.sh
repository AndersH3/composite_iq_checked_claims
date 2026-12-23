#!/usr/bin/env bash
# Register or measure the independently accepted R88 source on computer5.
# Keep R83 evidence and never use a future candidate as its own baseline.
# Researcher/requester: Anders Hellström. AI-assisted implementation.
set -Eeuo pipefail
umask 077

# The admission-only workflow must use the previously successful native run.
# Normal validation may measure the accepted source if that run is absent.
reuse_only=0
if [[ $# -eq 2 && "$1" == --reuse-only ]]; then
    reuse_only=1
    root=$2
elif [[ $# -eq 3 ]]; then
    root=$1
    python=$2
    prospector_python=$3
    [[ "$python" == /* && "$prospector_python" == /* ]]
    [[ -x "$python" && -x "$prospector_python" ]]
else
    echo 'Usage: calibrate_computer5_baseline.sh LOG_ROOT PYTHON PROSPECTOR_PYTHON' >&2
    echo '   or: calibrate_computer5_baseline.sh --reuse-only LOG_ROOT' >&2
    exit 2
fi
[[ "$root" == /* ]]
mkdir -p "$root"
expected=025f9a291ad1ce37a06ea93f3a8e6865517f9f25
baseline="$root/accepted-baseline-r88"
previous="$root/accepted-baseline"
validated="$root/actions-51459854419-1"
previous_commit=0775549c1cb8fc7bccd7ec741ffca12999f27347
git cat-file -e "$expected^{commit}"
git merge-base --is-ancestor "$expected" HEAD

# An existing baseline is never replaced silently. The comparator later
# checks its complete native evidence, exact file inventory and environment.
if [[ -e "$baseline" || -L "$baseline" ]]; then
    [[ -d "$baseline" && ! -L "$baseline" ]]
    [[ $(cat "$baseline/source-commit.txt") == "$expected" ]]
    [[ $(cat "$baseline/exit-status.txt") == 0 ]]
    if (( reuse_only )); then
        [[ $(cat "$previous/source-commit.txt") == "$previous_commit" ]]
        bash -n scripts/compare_lint_cycles.sh
        bash scripts/compare_lint_cycles.sh "$previous" "$baseline"
    fi
    printf 'Retaining existing independently accepted R88 baseline: %s\n' "$baseline"
    exit 0
fi

# Reuse the precise native computer5 R88 evidence that was independently
# confirmed on computer10; compare it once more against its original R83
# baseline. Preserve original directories, archives, and gate evidence.
if [[ -d "$previous" && -d "$validated" ]]; then
    [[ ! -L "$previous" && ! -L "$validated" ]]
    [[ $(cat "$previous/source-commit.txt") == "$previous_commit" ]]
    [[ $(cat "$validated/source-commit.txt") == "$expected" ]]
    [[ $(cat "$validated/exit-status.txt") == 0 ]]
    grep -Fxq 'Actionable 50% gate: PASS; candidate eligible for baseline review.' \
        "$validated/50-percent-gate.txt"
    gzip -t "$validated.tar.gz"
    run=$(mktemp -d "$root/admission-r88-XXXXXXXX")
    cp -a -- "$validated/." "$run/"
    bash -n scripts/compare_lint_cycles.sh
    bash scripts/compare_lint_cycles.sh "$previous" "$run" \
        2>&1 | tee "$run/baseline-admission-gate.txt"
    [[ ! -e "$baseline" && ! -L "$baseline" ]]
    mv -T --no-clobber -- "$run" "$baseline"
    [[ ! -e "$run" ]]
    printf 'Admitted independently accepted R88 baseline: %s\n' "$baseline"
    exit 0
fi
if (( reuse_only )); then
    echo 'Original computer5 R83 or R88 evidence is absent; no baseline admitted.' >&2
    exit 2
fi

run=$(mktemp -d "$root/calibration-r88-XXXXXXXX")
tree=$(mktemp -d "${RUNNER_TEMP:?Runner temporary directory is required}/iq-r88-XXXXXXXX")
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
        ANALYSIS_OUTPUT="$run/python-analysis-r88" \
        LATEX_ANALYSIS_OUTPUT="$run/latex-analysis-r88" \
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
# preapproved R88 measurement, not a new source revision.
[[ ! -e "$baseline" && ! -L "$baseline" ]]
mv -T --no-clobber -- "$run" "$baseline"
[[ ! -e "$run" ]]
printf 'Calibrated R88 on computer5: %s (archive %s.tar.gz)\n' "$baseline" "$run"

#!/usr/bin/env bash
# Admit the independently verified R89 evidence without rerunning or
# replacing a previously accepted native source. Researcher/requester:
# Anders Hellström. AI-assisted development.
set -Eeuo pipefail
umask 077

[[ $# == 1 && "$1" == /* ]]
root=$1
expected=3c13ccc872faab7c8c20385c62b5080ee74ee30b
previous_commit=025f9a291ad1ce37a06ea93f3a8e6865517f9f25
baseline="$root/accepted-baseline-r89"
previous="$root/accepted-baseline-r88"
validated="$root/actions-51481190512-1"

git cat-file -e "$expected^{commit}"
git merge-base --is-ancestor "$expected" HEAD
[[ -d "$previous" && ! -L "$previous" ]]
[[ $(cat "$previous/source-commit.txt") == "$previous_commit" ]]
[[ $(cat "$previous/exit-status.txt") == 0 ]]
bash -n scripts/compare_lint_cycles.sh

# Revalidate an existing registration rather than replacing its archive.
if [[ -e "$baseline" || -L "$baseline" ]]; then
    [[ -d "$baseline" && ! -L "$baseline" ]]
    [[ $(cat "$baseline/source-commit.txt") == "$expected" ]]
    [[ $(cat "$baseline/exit-status.txt") == 0 ]]
    bash scripts/compare_lint_cycles.sh "$previous" "$baseline"
    printf 'Retaining independently accepted R89 baseline: %s\n' "$baseline"
    exit 0
fi

# Only the exact successful run independently checked on computer10 is
# eligible for registration; no candidate can calibrate itself.
[[ -d "$validated" && ! -L "$validated" ]]
[[ $(cat "$validated/source-commit.txt") == "$expected" ]]
[[ $(cat "$validated/exit-status.txt") == 0 ]]
grep -Fxq 'Actionable 50% gate: PASS; candidate eligible for baseline review.' \
    "$validated/50-percent-gate.txt"
gzip -t "$validated.tar.gz"
run=$(mktemp -d "$root/admission-r89-XXXXXXXX")
cp -a -- "$validated/." "$run/"
bash scripts/compare_lint_cycles.sh "$previous" "$run" \
    2>&1 | tee "$run/baseline-admission-gate.txt"
[[ ! -e "$baseline" && ! -L "$baseline" ]]
mv -T --no-clobber -- "$run" "$baseline"
[[ ! -e "$run" ]]
printf 'Admitted independently accepted R89 baseline: %s\n' "$baseline"

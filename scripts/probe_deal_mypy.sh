#!/usr/bin/env bash
# Compare Deal's upstream Mypy plugin with the existing strict configuration.
# This diagnostic experiment never runs the mutated Python fixture, modifies
# tracked files, or changes the mandatory analysis gates.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
python=$1
out=$2
mkdir -p "$out"
out=$(cd "$out" && pwd)
work=$(mktemp -d "$out/deal-mypy-XXXXXXXX")
fixture=tests/fixtures/nonzero_division_lint_probe.py
cp "$fixture" "$work/positive.py"

# Mutate exactly one validator in an isolated copy. A float has no upper()
# method. All other decorators and the implementation remain unchanged.
sed 's/^@deal.post(lambda result: result.hex() == .*$/@deal.post(lambda result: result.upper() == "X")/' \
    "$work/positive.py" > "$work/negative.py"
grep -Fqx '@deal.post(lambda result: result.upper() == "X")' "$work/negative.py"
test "$(grep -Fc 'result.upper()' "$work/negative.py")" = 1

# Keep the original strict rules; relocate only the relative test path.
# The generated plugin configuration stays outside tracked source.
export MYPYPATH="$PWD/tests"
sed '/^mypy_path = /d' mypy.ini > "$work/plain.ini"
sed '/^\[mypy\]$/a plugins = deal.mypy' "$work/plain.ini" > "$work/plugin.ini"
git rev-parse HEAD > "$work/source-commit.txt"
"$python" -m mypy --version > "$work/mypy-version.txt"
"$python" -m pip show deal > "$work/deal.package.txt"
printf 'configuration\tinput\texit_code\n' > "$work/status.tsv"

# Preserve native results even if the plugin crashes or reports findings.
# A plugin-only negative diagnostic must actually refer to upper(), rather
# than an unrelated import or configuration error, to demonstrate value.
for config in plain plugin; do
    for input in positive negative hoeflin towers; do
        case "$input" in
            positive|negative) source="$work/$input.py" ;;
            hoeflin) source=analyses/hoeflin-ferguson/scripts/verify_calculations.py ;;
            towers) source=analyses/towers-multiple-test-admissions/scripts/verify_calculations.py ;;
        esac
        rc=0
        "$python" -m mypy --config-file "$work/$config.ini" \
            --no-incremental --cache-dir /dev/null "$source" \
            > "$work/$config-$input.log" 2> "$work/$config-$input.stderr" || rc=$?
        printf '%s\t%s\t%s\n' "$config" "$input" "$rc" >> "$work/status.tsv"
    done
done
cat "$work/status.tsv"
printf 'Diagnostic evidence: %s\n' "$work"

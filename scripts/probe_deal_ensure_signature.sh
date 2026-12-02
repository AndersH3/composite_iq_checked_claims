#!/usr/bin/env bash
# Compare the upstream Deal 4.24.6 Mypy plugin against the validated
# signature correction in an isolated experiment. Both the probe and the
# mandatory runner share one preparation script. Never execute negatives.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
python=$1
out=$2
mkdir -p "$out"
out=$(cd "$out" && pwd)
work=$(mktemp -d "$out/ensure-signature-XXXXXXXX")

# Reuse the established fully contracted positive control, changing only
# the denominator default and corresponding explicit validator signatures.
fixture=tests/fixtures/nonzero_division_lint_probe.py
cp "$fixture" "$work/ordinary_positive.py"
sed 's/^@deal.post(lambda result: result.hex() == .*$/@deal.post(lambda result: result.upper() == "X")/' \
    "$fixture" > "$work/ordinary_negative.py"
# Reuse the digest-checked preparation also used by mandatory verification.
shellcheck scripts/prepare_deal_ensure_plugin.sh
bash -n scripts/prepare_deal_ensure_plugin.sh
bash scripts/prepare_deal_ensure_plugin.sh "$python" "$work"
test "$(grep -Fc 'result.upper()' "$work/ordinary_negative.py")" = 1

# Copy the maintained keyword-only seed validators. The sed also supports
# reproducing the original R31 experiment on a pre-R32 source snapshot.
sed 's/lambda seeds, offset=0, result=None:/lambda seeds, offset=0, *, result:/g' \
    library/python/numeric.py > "$work/numeric_kwonly.py"
test "$(grep -Fc 'lambda seeds, offset=0, *, result:' "$work/numeric_kwonly.py")" = 9

# Execute only the positive copied sources. Omitted, positional, and
# keyword arguments must yield the same contracted runtime result.
"$python" -c 'import runpy, sys; f=runpy.run_path(sys.argv[1])["positive_ratio"]; assert f(0.5) == f(0.5, 2.0) == f(numerator=0.5, denominator=2.0) == 0.25; assert f(0.5, 1.0) == 0.5; print("defaulted positive runtime control: PASS")' \
    "$work/default_positive.py" > "$work/runtime-positive.log" 2>&1
"$python" -c 'import runpy, sys; f=runpy.run_path(sys.argv[1])["valid_seed_values"]; assert f([0, 2**32-1]); assert f([0], 0) == f([0], offset=0); assert f([2**32-2], offset=1); assert not f([2**32-1], offset=1); assert not f([True]); assert not f(["1"]); print("seed keyword-result runtime control: PASS")' \
    "$work/numeric_kwonly.py" > "$work/runtime-seeds.log" 2>&1

# Preserve identical strict options and both upstream/patched logs.
# The temporary module is importable only within this probe process.
export MYPYPATH="$PWD/tests"
export PYTHONPATH="$work${PYTHONPATH:+:$PYTHONPATH}"
sed '/^mypy_path = /d' mypy.ini > "$work/plain.ini"
sed '/^\[mypy\]$/a plugins = deal.mypy' "$work/plain.ini" > "$work/upstream.ini"
git rev-parse HEAD > "$work/source-commit.txt"
"$python" -m mypy --version > "$work/mypy-version.txt"
"$python" -m pip show deal > "$work/deal.package.txt"
printf 'configuration\tinput\texit_code\n' > "$work/status.tsv"
for config in upstream patched; do
    for input in ordinary_positive ordinary_negative default_positive default_negative numeric_kwonly towers moments; do
        case "$input" in
            towers) source=analyses/towers-multiple-test-admissions/scripts/verify_calculations.py ;;
            moments) source=library/python/moments.py ;;
            *) source="$work/$input.py" ;;
        esac
        rc=0
        "$python" -m mypy --config-file "$work/$config.ini" \
            --no-incremental --cache-dir /dev/null "$source" \
            > "$work/$config-$input.log" 2> "$work/$config-$input.stderr" || rc=$?
        printf '%s\t%s\t%s\n' "$config" "$input" "$rc" >> "$work/status.tsv"
    done
done
cat "$work/runtime-positive.log" "$work/runtime-seeds.log" "$work/status.tsv"
printf 'Experimental evidence: %s\n' "$work"

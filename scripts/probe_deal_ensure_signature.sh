#!/usr/bin/env bash
# Investigate Deal 4.24.6's Mypy ensure-signature inference for optional
# input parameters. This is an isolated experiment, not a production
# plugin replacement. Do not execute deliberately mistyped fixtures.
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
sed -e 's/denominator: float) -> float:/denominator: float = 2.0) -> float:/' \
    -e 's/lambda numerator, denominator, result:/lambda numerator, denominator=2.0, *, result:/g' \
    -e 's/lambda numerator, denominator:/lambda numerator, denominator=2.0:/g' \
    "$fixture" > "$work/default_positive.py"
sed 's/result: result <= numerator)/result: result.upper() == "X")/' \
    "$work/default_positive.py" > "$work/default_negative.py"
test "$(grep -Fc 'result.upper()' "$work/ordinary_negative.py")" = 1
test "$(grep -Fc 'result.upper()' "$work/default_negative.py")" = 1
grep -Fq 'denominator: float = 2.0' "$work/default_positive.py"
grep -Fq 'denominator=2.0, *, result:' "$work/default_positive.py"

# Canonicalize the seed validator's result parameter only in a temporary
# copy, preserving its public offset default and all nine expressions.
sed 's/lambda seeds, offset=0, result=None:/lambda seeds, offset=0, *, result:/g' \
    library/python/numeric.py > "$work/numeric_kwonly.py"
test "$(grep -Fc 'lambda seeds, offset=0, *, result:' "$work/numeric_kwonly.py")" = 9

# Execute only the positive copied sources. Omitted, positional, and
# keyword arguments must yield the same contracted runtime result.
"$python" -c 'import runpy, sys; f=runpy.run_path(sys.argv[1])["positive_ratio"]; assert f(0.5) == f(0.5, 2.0) == f(numerator=0.5, denominator=2.0) == 0.25; assert f(0.5, 1.0) == 0.5; print("defaulted positive runtime control: PASS")' \
    "$work/default_positive.py" > "$work/runtime-positive.log" 2>&1
"$python" -c 'import runpy, sys; f=runpy.run_path(sys.argv[1])["valid_seed_values"]; assert f([0, 2**32-1]); assert f([0], 0) == f([0], offset=0); assert f([2**32-2], offset=1); assert not f([2**32-1], offset=1); assert not f([True]); assert not f(["1"]); print("seed keyword-result runtime control: PASS")' \
    "$work/numeric_kwonly.py" > "$work/runtime-seeds.log" 2>&1

# The installed plugin's ensure hook appends a required positional
# parameter to a possibly defaulted signature. Probe a keyword-only
# result for functions with optional inputs. Keep nondefaulted signatures
# and every other hook unchanged. Never modify site-packages.
plugin=$("$python" -c 'from importlib.util import find_spec; s=find_spec("deal.mypy"); assert s is not None and s.origin is not None; print(s.origin)')
test "$(grep -Fc 'arg_kinds=ftype.arg_kinds + [nodes.ARG_POS],' "$plugin")" = 1
cp "$plugin" "$work/upstream_mypy.py"
sed 's/arg_kinds=ftype.arg_kinds + \[nodes.ARG_POS\],/arg_kinds=ftype.arg_kinds + [nodes.ARG_NAMED if any(kind in (nodes.ARG_OPT, nodes.ARG_NAMED_OPT) for kind in ftype.arg_kinds) else nodes.ARG_POS],/' \
    "$plugin" > "$work/deal_ensure_probe_plugin.py"
test "$(grep -Fc 'arg_kinds=ftype.arg_kinds + [nodes.ARG_NAMED if' "$work/deal_ensure_probe_plugin.py")" = 1
sha256sum "$plugin" "$work/deal_ensure_probe_plugin.py" > "$work/plugin-digests.txt"
diff -u "$work/upstream_mypy.py" "$work/deal_ensure_probe_plugin.py" > "$work/plugin.patch" || test "$?" = 1

# Preserve identical strict options and both upstream/patched logs.
# The temporary module is importable only within this probe process.
export MYPYPATH="$PWD/tests"
export PYTHONPATH="$work${PYTHONPATH:+:$PYTHONPATH}"
sed '/^mypy_path = /d' mypy.ini > "$work/plain.ini"
sed '/^\[mypy\]$/a plugins = deal.mypy' "$work/plain.ini" > "$work/upstream.ini"
sed '/^\[mypy\]$/a plugins = deal_ensure_probe_plugin' "$work/plain.ini" > "$work/patched.ini"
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

#!/usr/bin/env bash
# Prepare the exact R31-validated Deal Mypy compatibility correction and
# its defaulted positive/negative controls in an isolated evidence folder.
# No installed files or tracked Python sources are modified.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
python=$1
work=$2
mkdir -p "$work"
work=$(cd "$work" && pwd)

# Refuse unknown upstream implementations and unexpected transformations.
# These digests identify the exact upstream and patched R31 probe bytes.
plugin=$("$python" -c 'from importlib.util import find_spec; s=find_spec("deal.mypy"); assert s is not None and s.origin is not None; print(s.origin)')
printf '%s  %s\n' 'eb53eb858a799d5a6ee63f331bb4330ec1684f824be1036caf2d464074d7cb48' "$plugin" | sha256sum -c -
cp "$plugin" "$work/upstream_mypy.py"
sed 's/arg_kinds=ftype.arg_kinds + \[nodes.ARG_POS\],/arg_kinds=ftype.arg_kinds + [nodes.ARG_NAMED if any(kind in (nodes.ARG_OPT, nodes.ARG_NAMED_OPT) for kind in ftype.arg_kinds) else nodes.ARG_POS],/' \
    "$plugin" > "$work/deal_ensure_probe_plugin.py"
printf '%s  %s\n' 'f7f7ab5b1c5094a61a5504f8dd0acf35097c8362ef12ecb9e4091327904020f0' "$work/deal_ensure_probe_plugin.py" | sha256sum -c -
sha256sum "$work/upstream_mypy.py" "$work/deal_ensure_probe_plugin.py" > "$work/plugin-digests.txt"
diff -u "$work/upstream_mypy.py" "$work/deal_ensure_probe_plugin.py" > "$work/plugin.patch" || test "$?" = 1

# Derive defaulted controls from the maintained, fully contracted fixture.
# The negative copy changes exactly one ensure expression. Never run it.
# Restore inline validators before changing the signature in the scratch
# copy; the maintained fixture may use typed, named lambda bindings.
shellcheck scripts/prepare_deal_inline_control.sh
bash -n scripts/prepare_deal_inline_control.sh
fixture="$work/inline_positive.py"
bash scripts/prepare_deal_inline_control.sh "$python" \
    tests/fixtures/nonzero_division_lint_probe.py "$fixture"
test "$(grep -Fc 'result: result <= numerator)' "$fixture")" = 1
sed -e 's/denominator: float) -> float:/denominator: float = 2.0) -> float:/' \
    -e 's/lambda numerator, denominator, result:/lambda numerator, denominator=2.0, *, result:/g' \
    -e 's/lambda numerator, denominator:/lambda numerator, denominator=2.0:/g' \
    "$fixture" > "$work/default_positive.py"
sed 's/result: result <= numerator)/result: result.upper() == "X")/' \
    "$work/default_positive.py" > "$work/default_negative.py"
test "$(grep -Fc 'result.upper()' "$work/default_negative.py")" = 1
grep -Fq 'denominator: float = 2.0' "$work/default_positive.py"
grep -Fq 'denominator=2.0, *, result:' "$work/default_positive.py"
sed -e '/^mypy_path = /d' \
    -e '/^\[mypy\]$/a plugins = deal_ensure_probe_plugin' mypy.ini > "$work/patched.ini"

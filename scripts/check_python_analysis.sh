#!/usr/bin/env bash
# Run independent Python static analyzers against the exact tracked inventory.
# Keep all findings and native exit codes; separate baseline findings from
# mandatory correctness/security gates. Never install or auto-fix source here.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
set -euo pipefail
cd "$(dirname "$0")/.."

# The Makefile and CI must ShellCheck this script before invoking it.
python=$1
prospector_python=$2
out=$3
mode=$4
[[ "$mode" == baseline || "$mode" == strict ]] || exit 2
mkdir -p "$out"
out=$(cd "$out" && pwd)
# Prevent stale reports from being mistaken for fresh successful executions.
: > "$out/status.tsv"
printf 'check\tpolicy\texit_code\tresult\n' > "$out/status.tsv"
git rev-parse HEAD > "$out/source-commit.txt"
git status --porcelain > "$out/source-status.txt"
git ls-files -z -- '*.py' > "$out/python-files.nul"
mapfile -d '' -t files < "$out/python-files.nul"
(("${#files[@]}" > 0)) || { echo 'Empty Python inventory' >&2; exit 2; }
printf '%s\n' "${files[@]}" > "$out/python-files.txt"
# Include tests, fixtures and compatibility imports. The Deal negative
# control is intentionally included; only Deal interprets its DEL012 result.
"$python" -m pip check > "$out/pip-check.txt" 2>&1
"$prospector_python" -m pip check > "$out/prospector-pip-check.txt" 2>&1
"$python" -m pip freeze > "$out/environment.txt"
"$prospector_python" -m pip freeze > "$out/prospector-environment.txt"
# Missing distributions must not masquerade as a tool finding (exit 1).
for tool in pylint flake8 pyflakes bandit vulture radon ruff mypy basedpyright scipy-stubs optype numpy-typing-compat; do
  "$python" -m pip show "$tool" > "$out/$tool.package.txt" || exit 2
done
"$prospector_python" -m pip show prospector > "$out/prospector.package.txt" || exit 2

failed=0
# Execute every analyzer even if an earlier one reports findings.
# The allowed finding exit code is tool-specific. Other nonzero codes
# are execution errors. Pylint uses a bit mask, not a single finding code.
run_check() {
  local name=$1 policy=$2 finding=$3 rc=0 result=clean
  shift 3
  printf 'Running %s (%s)\n' "$name" "$policy"
  "$@" > "$out/$name.log" 2> "$out/$name.stderr" || rc=$?
  if (( rc != 0 )); then
    if [[ "$finding" == pylint ]] && (( rc < 64 && (rc & 33) == 0 )); then
      result=findings
    elif [[ "$finding" != pylint && "$rc" == "$finding" ]]; then
      result=findings
    else
      result=execution-error
    fi
    # A traceback or missing module is an execution error even when its
    # exit status happens to coincide with the tool's findings status.
    if grep -Eq 'Traceback \(most recent call last\)|No module named |^Fatal Python error:' "$out/$name.stderr"; then
      result=execution-error
    fi
    if [[ "$result" == execution-error || "$policy" == gate || "$mode" == strict ]]; then
      failed=1
    fi
  fi
  printf '%s\t%s\t%s\t%s\n' "$name" "$policy" "$rc" "$result" >> "$out/status.tsv"
}

# Full reports are retained even where existing debt is not yet a gate.
# Pylint's fatal (1) and usage (32) bits always fail the run.
run_check pylint baseline pylint "$python" -m pylint --reports=y --score=y --persistent=n "${files[@]}"
# Deal registers a Flake8 AST plugin through package entry points. Apply
# the same already-tested location repair as the standalone Deal audit.
# Serial execution keeps the process-local compatibility patch active
# regardless of multiprocessing start method. Deal diagnostics (including
# DEL012) remain the responsibility of the separate mandatory Deal audit.
# Deal also evaluates concrete fixture postconditions through Flake8.
# Match the standalone lint runner's repository-owned test import path.
flake8_bootstrap='import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd().joinpath("tests")))
from deal._cached_property import cached_property
from deal.linter._contract import Contract
from verification.deal_lint_compat import compile_fixed_locations
from flake8.main.cli import main
Contract.bytecode = cached_property(compile_fixed_locations)
raise SystemExit(main())'
run_check flake8 baseline 1 "$python" -c "$flake8_bootstrap" --isolated --jobs=1 --extend-ignore=DEL --max-complexity=10 --statistics "${files[@]}"
run_check pyflakes gate 1 "$python" -m pyflakes "${files[@]}"
run_check bandit baseline 1 "$python" -m bandit -f json "${files[@]}"
run_check vulture baseline 3 "$python" -m vulture --min-confidence 60 "${files[@]}"
# Resolve Radon's installed console entry point in the selected environment.
radon=$("$python" -c 'import sysconfig; print(sysconfig.get_path("scripts") + "/radon")')
# Radon reports metrics, not a zero-complexity policy. It does not return
# a nonzero status simply because a function is complex.
run_check radon-cc metrics 999 "$radon" cc -s -j "${files[@]}"
run_check radon-mi metrics 999 "$radon" mi -s -j "${files[@]}"
run_check radon-raw metrics 999 "$radon" raw -j "${files[@]}"
run_check radon-hal metrics 999 "$radon" hal -j "${files[@]}"
run_check prospector baseline 1 "$prospector_python" -m prospector --strictness high --test-warnings --doc-warnings --no-autodetect --no-blending --die-on-tool-error --output-format json "${files[@]}"

# Supplement the unchanged raw scan. The extra profile is explicitly
# applied after the same default and CLI strictness profiles; it is never
# auto-loaded by the raw invocation.
run_check prospector-coherent baseline 1 "$prospector_python" -m prospector --profile default --profile "$PWD/verification/prospector-coherent.yml" --strictness high --test-warnings --doc-warnings --no-autodetect --no-blending --die-on-tool-error --output-format json "${files[@]}"
# Independently verify the second native run differs only by the two
# explicitly approved contradictory formatting diagnostics. Compare
# multisets, not output order or timestamps. Never report a partial scan
# as a successful normalized count.
if "$python" - "$out/prospector.log" "$out/prospector-coherent.log" <<'PYTHON'
"""Check exact diagnostic equivalence of the supplemental Prospector run."""
import json
import sys
from collections import Counter
from pathlib import Path

raw, coherent = [
    json.loads(Path(path).read_text(encoding="utf-8"))
    for path in sys.argv[1:]
]
for report in (raw, coherent):
    if report["summary"]["message_count"] != len(report["messages"]):
        raise SystemExit("Prospector message inventory is incomplete")
for field in ("tools", "libraries", "strictness"):
    if raw["summary"][field] != coherent["summary"][field]:
        raise SystemExit(f"Prospector profiles differ unexpectedly: {field}")
if (
    "prospector-coherent.yml" in raw["summary"]["profiles"]
    or "prospector-coherent.yml" not in coherent["summary"]["profiles"]
):
    raise SystemExit("Prospector supplemental profile identity is incorrect")
expected = Counter(
    json.dumps(message, sort_keys=True)
    for message in raw["messages"]
    if not (
        message["source"] == "pydocstyle"
        and message["code"] in {"D203", "D213"}
    )
)
actual = Counter(
    json.dumps(message, sort_keys=True)
    for message in coherent["messages"]
)
if actual != expected:
    print("Missing supplemental diagnostics:", expected - actual, file=sys.stderr)
    print("Extra supplemental diagnostics:", actual - expected, file=sys.stderr)
    raise SystemExit("Prospector profiles differ beyond approved rules")
print("Prospector raw:", len(raw["messages"]))
print("Prospector coherent:", len(coherent["messages"]))
print("Contradictory formatting findings:", len(raw["messages"]) - len(coherent["messages"]))
PYTHON
then
  printf 'prospector-coherent-equivalence\tgate\t0\tclean\n' >> "$out/status.tsv"
else
  printf 'prospector-coherent-equivalence\tgate\t1\tunexpected-result\n' >> "$out/status.tsv"
  failed=1
fi

run_check ruff baseline 1 "$python" -m ruff check --isolated --target-version py313 --select E,F,W,I,UP,B,S,SIM,C90 --output-format json "${files[@]}"

# Dedicated type checking. Use the selected environment's installed CLI,
# not a downloaded-on-demand executable or the system interpreter.
basedpyright=$("$python" -c 'import sysconfig; print(sysconfig.get_path("scripts") + "/basedpyright")')
mypy_command=("$python" -m mypy --config-file mypy.ini --no-incremental --cache-dir /dev/null)
basedpyright_command=("$basedpyright" --project pyrightconfig.json --pythonpath "$python" --warnings --outputjson)
# R66: retain an independent raw upstream scan alongside the focused
# partial stub. Both scans cover the exact same runtime Python inventory
# with the same strict rules. Only the source of Deal annotations differs.
# Never modify the installed package or overwrite the uncorrected evidence.
[[ "$("$python" -c 'from importlib.metadata import version; print(version("deal"))')" == 4.24.6 ]] || {
  echo 'Review the Deal partial stub against the installed version' >&2
  exit 2
}
raw_stubs=$(mktemp -d "$out/raw-stubs-XXXXXXXX")
raw_config="$out/pyright-upstream.json"
# The child config lives outside the checkout. Explicitly preserve the
# repository execution root and original extraPaths; otherwise local imports
# can silently resolve differently from the annotated scan (R37: 27 missing).
"$python" -c 'import json, sys; from pathlib import Path; root=Path.cwd(); base=root/"pyrightconfig.json"; cfg=json.loads(base.read_text(encoding="utf-8")); extra=[str(root/p) for p in cfg.get("extraPaths", [])]; print(json.dumps({"extends":str(base), "stubPath":sys.argv[1], "extraPaths":extra, "executionEnvironments":[{"root":str(root),"extraPaths":extra}]}))' "$raw_stubs" > "$raw_config"
run_check basedpyright-upstream baseline 1 "$basedpyright" --project "$raw_config" --pythonpath "$python" --warnings --outputjson "${files[@]}"
run_check basedpyright baseline 1 "${basedpyright_command[@]}" "${files[@]}"

# Mypy cannot assign a unique module name to standalone scripts sharing a
# basename beneath hyphenated directories. Check each analysis entry point
# separately; the core/test inventory is still analyzed as one project.
core=()
for file in "${files[@]}"; do
  if [[ "$file" == analyses/* ]]; then
    name="mypy-${file//\//_}"
    # R56 measured every maintained entry point clean under strict Mypy.
    # Require the exact successful inventory summary as well as exit zero.
    run_check "$name" gate 1 "${mypy_command[@]}" "$file"
    if ! grep -Fxq 'Success: no issues found in 1 source file' "$out/$name.log"; then
      echo "$name: incomplete Mypy scan" >&2
      failed=1
    fi
  else
    core+=("$file")
  fi
done
run_check mypy-core gate 1 "${mypy_command[@]}" "${core[@]}"
if ! grep -Fxq "Success: no issues found in ${#core[@]} source files" "$out/mypy-core.log"; then
  echo 'Incomplete core Mypy scan' >&2
  failed=1
fi

# Independent positive/negative controls are generated in a fresh output
# directory, never in tracked source. They contain no callable definitions.
# The negative example must fail for the assignment mismatch, not merely
# for a missing interpreter, broken configuration or syntax error.
control_dir=$(mktemp -d "$out/type-controls-XXXXXXXX")
printf '%s\n' '# Positive static typing control.' 'value: int = 1' > "$control_dir/positive.py"
printf '%s\n' '# Deliberate incompatible assignment; never execute.' 'value: int = "wrong"' > "$control_dir/negative.py"
run_check mypy-positive gate 1 "${mypy_command[@]}" "$control_dir/positive.py"
run_check basedpyright-positive gate 1 "${basedpyright_command[@]}" "$control_dir/positive.py"
rc=0
"${mypy_command[@]}" "$control_dir/negative.py" > "$out/mypy-negative.log" 2> "$out/mypy-negative.stderr" || rc=$?
if [[ "$rc" == 1 ]] && grep -Eq 'error: .* \[assignment\]$' "$out/mypy-negative.log" &&
    grep -Eq 'Found 1 error in 1 file \(checked 1 source file\)' "$out/mypy-negative.log"; then
  printf 'mypy-negative\tgate\t%s\texpected-finding\n' "$rc" >> "$out/status.tsv"
else
  printf 'mypy-negative\tgate\t%s\tunexpected-result\n' "$rc" >> "$out/status.tsv"
  failed=1
fi
rc=0
"${basedpyright_command[@]}" "$control_dir/negative.py" > "$out/basedpyright-negative.log" 2> "$out/basedpyright-negative.stderr" || rc=$?
if [[ "$rc" == 1 ]] && "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); s=d["summary"]; sys.exit(not (s["filesAnalyzed"] == 1 and s["errorCount"] == 1 and any(x.get("severity") == "error" and x.get("rule") == "reportAssignmentType" for x in d["generalDiagnostics"])))' "$out/basedpyright-negative.log"; then
  printf 'basedpyright-negative\tgate\t%s\texpected-finding\n' "$rc" >> "$out/status.tsv"
else
  printf 'basedpyright-negative\tgate\t%s\tunexpected-result\n' "$rc" >> "$out/status.tsv"
  failed=1
fi
# The new library annotation must accept well-typed callbacks and retain
# the original callable signature. Negative controls are inspected only;
# they contain no new executable function definitions or runtime patches.
cat > "$control_dir/deal_interface_positive.py" <<'PY'
from collections.abc import Callable
from math import isclose
from typing import assert_type
import deal

ordered: Callable[[float, float], bool] = lambda a, b: a <= b
returned: Callable[[bool], bool] = lambda result: result
related: Callable[[float, float, bool], bool] = lambda a, b, result: not result or a <= b
checked = deal.pre(ordered)(isclose)
checked_post = deal.post(returned)(checked)
checked_ensure = deal.ensure(related)(checked_post)
assert_type(checked_ensure(1.0, 2.0, abs_tol=0.1), bool)
PY
run_check basedpyright-deal-interface-positive gate 1 "${basedpyright_command[@]}" "$control_dir/deal_interface_positive.py"
if ! "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); s=d["summary"]; sys.exit(not (s["filesAnalyzed"] == 1 and s["errorCount"] == 0 and not d["generalDiagnostics"]))' "$out/basedpyright-deal-interface-positive.log"; then
  echo 'Incomplete Deal interface positive control' >&2
  failed=1
fi

cat > "$control_dir/deal_interface_negative.py" <<'PY'
from collections.abc import Callable
from math import isclose
import deal

deal.pre(42)
deal.post(lambda: 123)
ordered: Callable[[float, float], bool] = lambda a, b: a <= b
checked = deal.pre(ordered)(isclose)
checked("wrong", 1.0)
invalid: Callable[[float], bool] = lambda result: result.upper() == "X"
deal.post(invalid)
PY
rc=0
"${basedpyright_command[@]}" "$control_dir/deal_interface_negative.py" > "$out/basedpyright-deal-interface-negative.log" 2> "$out/basedpyright-deal-interface-negative.stderr" || rc=$?
if [[ "$rc" == 1 && ! -s "$out/basedpyright-deal-interface-negative.stderr" ]] && "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); found={(x["range"]["start"]["line"], x.get("rule")) for x in d["generalDiagnostics"] if x.get("severity") == "error"}; expected={(4,"reportArgumentType"),(5,"reportArgumentType"),(8,"reportArgumentType"),(9,"reportAttributeAccessIssue")}; sys.exit(not (d["summary"]["filesAnalyzed"] == 1 and expected <= found))' "$out/basedpyright-deal-interface-negative.log"; then
  printf 'basedpyright-deal-interface-negative\tgate\t%s\texpected-finding\n' "$rc" >> "$out/status.tsv"
else
  printf 'basedpyright-deal-interface-negative\tgate\t%s\tunexpected-result\n' "$rc" >> "$out/status.tsv"
  failed=1
fi

# An uncontextualized contract must still report its unresolved input
# type; a partial stub is not permission to hide unknown or Any values.
printf '%s\n' 'import deal' 'deal.pre(lambda value: value.missing_member())' > "$control_dir/deal_interface_unknown.py"
rc=0
"${basedpyright_command[@]}" "$control_dir/deal_interface_unknown.py" > "$out/basedpyright-deal-interface-unknown.log" 2> "$out/basedpyright-deal-interface-unknown.stderr" || rc=$?
if [[ "$rc" == 1 && ! -s "$out/basedpyright-deal-interface-unknown.stderr" ]] && "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); sys.exit(not (d["summary"]["filesAnalyzed"] == 1 and any(x.get("severity") == "error" and x.get("rule") in {"reportUnknownLambdaType","reportAny","reportUnknownMemberType"} and x["range"]["start"]["line"] == 1 for x in d["generalDiagnostics"])))' "$out/basedpyright-deal-interface-unknown.log"; then
  printf 'basedpyright-deal-interface-unknown\tgate\t%s\texpected-finding\n' "$rc" >> "$out/status.tsv"
else
  printf 'basedpyright-deal-interface-unknown\tgate\t%s\tunexpected-result\n' "$rc" >> "$out/status.tsv"
  failed=1
fi

# A valid JSON document alone is not evidence of complete type analysis.
if ! "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); s=d["summary"]; sys.exit(not (isinstance(d["generalDiagnostics"], list) and s["filesAnalyzed"] >= int(sys.argv[2])))' "$out/basedpyright.log" "${#files[@]}"; then
  echo 'Incomplete BasedPyright source scan' >&2
  failed=1
fi
if ! "$python" -c 'import json, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); s=d["summary"]; sys.exit(not (isinstance(d["generalDiagnostics"], list) and s["filesAnalyzed"] >= int(sys.argv[2])))' "$out/basedpyright-upstream.log" "${#files[@]}"; then
  echo 'Incomplete upstream BasedPyright source scan' >&2
  failed=1
fi

# The independent scans must resolve repository-owned imports. Missing
# local modules invalidate a numerical comparison even when JSON and
# file counts are correct. Keep the diagnostics in the original reports.
for scan in basedpyright basedpyright-upstream; do
  if ! "$python" -c 'import json, re, sys; d=json.load(open(sys.argv[1], encoding="utf-8")); missing=[x for x in d["generalDiagnostics"] if x.get("rule") in {"reportMissingImports", "reportMissingModuleSource"} and re.search(r"Import \"(?:library|reporting|verification|conftest)(?:[.\"])", x["message"])]; print(json.dumps(missing, indent=2)); sys.exit(bool(missing))' "$out/$scan.log" > "$out/$scan-local-imports.json"; then
    echo "$scan: unresolved repository imports; comparison invalid" >&2
    failed=1
  fi
done

# Deal's upstream Mypy plugin caught the invalid float validator in R26.
# Preserve ordinary Mypy as an independent scan. R38 measured the
# unmodified Deal plugin clean across all sources; enforce that result
# independently of the corrected plugin and its regression controls.
deal_config="$out/mypy-deal.ini"
sed -e '/^mypy_path = /d' \
    -e '/^\[mypy\]$/a plugins = deal.mypy' mypy.ini > "$deal_config"
deal_mypy_command=(env "MYPYPATH=$PWD/tests" "$python" -m mypy --config-file "$deal_config" --no-incremental --cache-dir /dev/null)

for file in "${files[@]}"; do
  if [[ "$file" == analyses/* ]]; then
    name="deal-mypy-${file//\//_}"
    run_check "$name" gate 1 "${deal_mypy_command[@]}" "$file"
    if ! grep -Fxq 'Success: no issues found in 1 source file' "$out/$name.log"; then
      echo "$name: incomplete contract-aware Mypy scan" >&2
      failed=1
    fi
  fi
done
run_check deal-mypy-core gate 1 "${deal_mypy_command[@]}" "${core[@]}"
if ! grep -Fxq "Success: no issues found in ${#core[@]} source files" "$out/deal-mypy-core.log"; then
  echo 'Incomplete contract-aware core Mypy scan' >&2
  failed=1
fi

# Resolve maintained typed predicates to inline lambdas in the scratch
# fixture. This tests Deal's plugin inference, not just ordinary Mypy
# checking of explicitly annotated callables. Never execute the negative.
shellcheck scripts/prepare_deal_inline_control.sh
bash -n scripts/prepare_deal_inline_control.sh
bash scripts/prepare_deal_inline_control.sh "$python" \
    tests/fixtures/nonzero_division_lint_probe.py "$control_dir/deal_positive.py"
test "$(grep -c '^@deal.post(lambda result: result.hex() == ' "$control_dir/deal_positive.py")" = 1
sed 's/^@deal.post(lambda result: result.hex() == .*$/@deal.post(lambda result: result.upper() == "X")/' \
    "$control_dir/deal_positive.py" > "$control_dir/deal_negative.py"
if ! grep -Fqx '@deal.post(lambda result: result.upper() == "X")' "$control_dir/deal_negative.py" ||
    [[ "$(grep -Fc 'result.upper()' "$control_dir/deal_negative.py")" != 1 ]]; then
  echo 'Failed to generate the intended Deal validator control' >&2
  failed=1
fi
run_check deal-mypy-positive gate 1 "${deal_mypy_command[@]}" "$control_dir/deal_positive.py"
if [[ -s "$out/deal-mypy-positive.stderr" ]] ||
    ! grep -Fxq 'Success: no issues found in 1 source file' "$out/deal-mypy-positive.log"; then
  echo 'Incomplete Deal Mypy positive control' >&2
  failed=1
fi
rc=0
"${deal_mypy_command[@]}" "$control_dir/deal_negative.py" > "$out/deal-mypy-negative.log" 2> "$out/deal-mypy-negative.stderr" || rc=$?
if [[ "$rc" == 1 && ! -s "$out/deal-mypy-negative.stderr" ]] &&
    grep -Fq 'error: "float" has no attribute "upper"  [attr-defined]' "$out/deal-mypy-negative.log" &&
    grep -Fxq 'Found 1 error in 1 file (checked 1 source file)' "$out/deal-mypy-negative.log"; then
  printf 'deal-mypy-negative\tgate\t%s\texpected-finding\n' "$rc" >> "$out/status.tsv"
else
  printf 'deal-mypy-negative\tgate\t%s\tunexpected-result\n' "$rc" >> "$out/status.tsv"
  failed=1
fi

# R31 verified this exact correction against positive/negative controls.
# Retain all unmodified upstream diagnostics above for independent comparison.
# The corrected scan uses a fresh digest-checked copy, never site-packages.
compat_dir=$(mktemp -d "$out/deal-ensure-XXXXXXXX")
shellcheck scripts/prepare_deal_ensure_plugin.sh
bash -n scripts/prepare_deal_ensure_plugin.sh
bash scripts/prepare_deal_ensure_plugin.sh "$python" "$compat_dir" > "$out/deal-ensure-prepare.log" 2>&1
compat_command=(env "MYPYPATH=$PWD/tests" "PYTHONPATH=$compat_dir" "$python" -m mypy --config-file "$compat_dir/patched.ini" --no-incremental --cache-dir /dev/null)

# Both ordinary and defaulted validator controls must still detect real
# errors under the corrected plugin. Only inspect the negative sources.
for kind in ordinary default; do
  if [[ "$kind" == ordinary ]]; then
    positive="$control_dir/deal_positive.py"
    negative="$control_dir/deal_negative.py"
  else
    positive="$compat_dir/default_positive.py"
    negative="$compat_dir/default_negative.py"
  fi
  name="deal-compat-$kind-positive"
  run_check "$name" gate 1 "${compat_command[@]}" "$positive"
  if [[ -s "$out/$name.stderr" ]] ||
      ! grep -Fxq 'Success: no issues found in 1 source file' "$out/$name.log"; then
    echo "$name: incomplete corrected Deal positive control" >&2
    failed=1
  fi
  name="deal-compat-$kind-negative"
  rc=0
  "${compat_command[@]}" "$negative" > "$out/$name.log" 2> "$out/$name.stderr" || rc=$?
  if [[ "$rc" == 1 && ! -s "$out/$name.stderr" ]] &&
      grep -Fq 'error: "float" has no attribute "upper"  [attr-defined]' "$out/$name.log" &&
      grep -Fxq 'Found 1 error in 1 file (checked 1 source file)' "$out/$name.log"; then
    printf '%s\tgate\t%s\texpected-finding\n' "$name" "$rc" >> "$out/status.tsv"
  else
    printf '%s\tgate\t%s\tunexpected-result\n' "$name" "$rc" >> "$out/status.tsv"
    failed=1
  fi
done

# Validate the real defaulted contracts at runtime too, not only their
# statically inferred signature. These positive controls use the actual
# maintained seed function and a temporary copy of the division fixture.
run_check deal-compat-runtime gate 1 "$python" -c 'import deal, runpy, sys; from library.python.numeric import valid_seed_values as s; deal.enable(warn=False); f=runpy.run_path(sys.argv[1])["positive_ratio"]; assert f(0.5) == f(0.5, 2.0) == f(numerator=0.5, denominator=2.0) == 0.25; assert f(0.5, 1.0) == 0.5; assert s([0, 2**32-1]); assert s([0], 0) == s([0], offset=0); assert s([2**32-2], offset=1); assert not s([2**32-1], offset=1); assert not s([True]); assert not s(["1"]); print("Defaulted validator runtime controls: PASS")' "$compat_dir/default_positive.py"

# R56 measured the entire corrected Deal scan clean. Enforce it while
# retaining the unmodified upstream plugin's independent baseline above.
for file in "${files[@]}"; do
  if [[ "$file" == analyses/* ]]; then
    name="deal-compat-${file//\//_}"
    run_check "$name" gate 1 "${compat_command[@]}" "$file"
    if [[ -s "$out/$name.stderr" ]] ||
        ! grep -Fxq 'Success: no issues found in 1 source file' "$out/$name.log"; then
      echo "$name: incomplete corrected Deal scan" >&2
      failed=1
    fi
  fi
done
run_check deal-compat-core gate 1 "${compat_command[@]}" "${core[@]}"
if [[ -s "$out/deal-compat-core.stderr" ]] ||
    ! grep -Fxq "Success: no issues found in ${#core[@]} source files" "$out/deal-compat-core.log"; then
  echo 'Incomplete corrected Deal core scan' >&2
  failed=1
fi
# R31 independently verified the real shared moment library as clean.
run_check deal-compat-moments gate 1 "${compat_command[@]}" library/python/moments.py
if [[ -s "$out/deal-compat-moments.stderr" ]] ||
    ! grep -Fxq 'Success: no issues found in 1 source file' "$out/deal-compat-moments.log"; then
  echo 'Incomplete corrected Deal moment-library gate' >&2
  failed=1
fi

# Enforce serious, relatively low-ambiguity findings from the first run.
# Ruff reports syntax errors unconditionally. Undefined names, invalid
# control flow and high-confidence/high-
# severity security findings are not merely style debt.
run_check pylint-errors gate pylint "$python" -m pylint --errors-only --persistent=n "${files[@]}"
run_check ruff-correctness gate 1 "$python" -m ruff check --isolated --target-version py313 --select F63,F7,F82,B905 "${files[@]}"
run_check bandit-high gate 1 "$python" -m bandit -lll -iii "${files[@]}"

# Validate machine-readable report structure; malformed reports fail,
# without creating another custom Python analyzer or uncontracted functions.
for name in bandit radon-cc radon-mi radon-raw radon-hal prospector prospector-coherent ruff basedpyright basedpyright-positive basedpyright-negative; do
  if ! "$python" -m json.tool "$out/$name.log" > /dev/null 2>&1; then
    printf '%s: report was not valid JSON; inspect native output\n' "$name" >&2
    failed=1
  fi
done

# Radon can report syntax errors inside otherwise valid JSON. Reject these
# and any incomplete Bandit scan even if the tool itself returned zero.
if ! "$python" -c 'import json, pathlib, sys; root=pathlib.Path(sys.argv[1]); data=[json.loads((root / (name + ".log")).read_text()) for name in ("radon-cc","radon-mi","radon-raw","radon-hal")]; bandit=json.loads((root / "bandit.log").read_text()); sys.exit(int(any(isinstance(value, dict) and "error" in value for report in data for value in report.values()) or bool(bandit.get("errors"))))' "$out"; then
  echo 'Incomplete Radon or Bandit scan; inspect reports' >&2
  failed=1
fi
cat "$out/status.tsv"
printf 'Reports: %s\n' "$out"
exit "$failed"

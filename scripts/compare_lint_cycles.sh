#!/usr/bin/env bash
# Compare two complete, native validation directories; preserve raw rules.
# Researcher/requester: Anders Hellström. AI-assisted development.
# This is a release gate, not a linter. It never promotes a failed candidate.
set -euo pipefail
export LC_ALL=C

if [[ $# -ne 2 ]]; then
    echo 'Usage: bash scripts/compare_lint_cycles.sh BASELINE_RUN CANDIDATE_RUN' >&2
    exit 2
fi
for tool in jq awk cmp git sort comm; do
    command -v "$tool" >/dev/null
done
baseline=$(realpath -- "$1")
candidate=$(realpath -- "$2")
[[ "$baseline" != "$candidate" ]]
declare -a analyses=() commits=()
# Verify exact Git inventories rather than trusting a candidate report's
# denominator. An additive split is allowed only with full source coverage.
inventory_tmp=$(mktemp -d)
trap 'rm -rf -- "$inventory_tmp"' EXIT

# The enclosed validator has already checked all mandatory controls.
# Refuse incomplete, dirty, mismatched-inventory or failed evidence.
for run in "$baseline" "$candidate"; do
    [[ $(cat "$run/exit-status.txt") == 0 ]]
    commit=$(cat "$run/source-commit.txt")
    [[ "$commit" =~ ^[0-9a-f]{40}$ ]]
    shopt -s nullglob
    reports=("$run"/python-analysis-r*/)
    shopt -u nullglob
    [[ ${#reports[@]} -eq 1 ]]
    report=${reports[0]}
    [[ $(cat "$report/source-commit.txt") == "$commit" ]]
    [[ -f "$report/source-status.txt" && ! -s "$report/source-status.txt" ]]
    [[ -s "$report/python-files.txt" && -s "$report/status.tsv" ]]
    git cat-file -e "$commit^{commit}"
    git ls-tree -r --name-only "$commit" -- | awk '/\.py$/ {print}' \
        | sort > "$inventory_tmp/$commit.git"
    sort "$report/python-files.txt" > "$inventory_tmp/$commit.report"
    if ! cmp -s "$inventory_tmp/$commit.git" "$inventory_tmp/$commit.report"; then
        printf 'Incomplete tracked Python inventory for %s\n' "$commit" >&2
        exit 2
    fi
    [[ -s "$report/environment.txt" && -s "$report/prospector-environment.txt" ]]
    [[ -f "$report/flake8.log" ]]
    for name in ruff prospector prospector-coherent pylint basedpyright basedpyright-upstream; do
        [[ -s "$report/$name.log" ]]
    done
    awk -F '\t' '
        NR == 1 {
            if ($0 != "check\tpolicy\texit_code\tresult") exit 1
            next
        }
        NF != 4 || seen[$1]++ || $4 == "execution-error" ||
            $4 == "unexpected-result" { exit 1 }
        $2 == "gate" && $4 != "clean" && $4 != "expected-finding" { exit 1 }
        $1 ~ /^(flake8|ruff|prospector|prospector-coherent|pylint|basedpyright|basedpyright-upstream)$/ {
            if ($2 != "baseline" || ($4 != "clean" && $4 != "findings")) exit 1
            count++
        }
        $1 == "prospector-coherent-equivalence" && $4 == "clean" { coherent=1 }
        $1 == "basedpyright-annotated-exact-control" && $4 == "clean" { control=1 }
        END { if (count != 7 || !coherent || !control) exit 1 }
    ' "$report/status.tsv"
    jq -e '.accepted == true and .actual_count == .expected_count and
           (.missing | length) == 0 and (.unexpected | length) == 0' \
        "$report/basedpyright-annotated-gate.json" >/dev/null
    analyses+=("$report")
    commits+=("$commit")
done

[[ ${commits[0]} != "${commits[1]}" ]]
comm -23 "$inventory_tmp/${commits[0]}.git" "$inventory_tmp/${commits[1]}.git" \
    > "$inventory_tmp/removed"
comm -13 "$inventory_tmp/${commits[0]}.git" "$inventory_tmp/${commits[1]}.git" \
    > "$inventory_tmp/added"
if [[ -s "$inventory_tmp/removed" ]]; then
    echo 'Previously analyzed files cannot be removed:' >&2
    cat "$inventory_tmp/removed" >&2
    exit 2
fi
printf 'Python inventory: %s baseline, %s candidate; added files:\n' \
    "$(wc -l < "$inventory_tmp/${commits[0]}.git")" \
    "$(wc -l < "$inventory_tmp/${commits[1]}.git")"
if [[ -s "$inventory_tmp/added" ]]; then
    cat "$inventory_tmp/added"
else
    echo '(none)'
fi
for name in environment.txt prospector-environment.txt; do
    if ! cmp -s "${analyses[0]}/$name" "${analyses[1]}/$name"; then
        printf 'Incomparable native evidence: %s differs\n' "$name" >&2
        exit 2
    fi
done
printf 'Baseline: %s\nCandidate: %s\n' "${commits[@]}"

# Count location-bearing diagnostics, never Pylint report/Flake8 summary rows.
# The complete Flake8 inventory includes the unchanged deliberate fixtures.
declare -a before=() after=()
for report in "${analyses[@]}"; do
    values=(
        "$(awk '/^.+\.py:[0-9]+:[0-9]+: [A-Z][0-9]+ / && !/^tests\/fixtures\// {n++} END {print n+0}' "$report/flake8.log")"
        "$(awk '/^.+\.py:[0-9]+:[0-9]+: [A-Z][0-9]+ / {n++} END {print n+0}' "$report/flake8.log")"
        "$(jq -er 'if type=="array" then length else error("invalid Ruff report") end' "$report/ruff.log")"
        "$(jq -er 'if .summary.message_count == (.messages|length) then .summary.message_count else error("incomplete Prospector") end' "$report/prospector.log")"
        "$(awk '/^.+\.py:[0-9]+:[0-9]+: [A-Z][0-9]+:/ {n++} END {print n+0}' "$report/pylint.log")"
        "$(jq -er '.summary.errorCount as $n | if $n == ([.generalDiagnostics[] | select(.severity=="error")]|length) then $n else error("incomplete BasedPyright") end' "$report/basedpyright.log")"
        "$(jq -er 'if .summary.message_count == (.messages|length) then .summary.message_count else error("incomplete Prospector") end' "$report/prospector-coherent.log")"
        "$(jq -er '.summary.errorCount' "$report/basedpyright-upstream.log")"
    )
    # A native nonzero finding status cannot correspond to zero findings.
    # This catches missing or malformed location records (not just missing logs).
    for index in 1 2 3 4 5 6 7; do
        name=(unused flake8 ruff prospector pylint basedpyright prospector-coherent basedpyright-upstream)
        result=$(awk -F '\t' -v name="${name[index]}" '$1 == name {print $4}' "$report/status.tsv")
        if [[ "$result" == findings ]]; then
            [[ "${values[index]}" =~ ^[1-9][0-9]*$ ]]
        elif [[ "$result" == clean ]]; then
            [[ "${values[index]}" == 0 ]]
        else
            exit 2
        fi
    done
    for n in "${values[@]}"; do
        [[ "$n" =~ ^(0|[1-9][0-9]*)$ ]]
    done
    if [[ "$report" == "${analyses[0]}" ]]; then
        before=("${values[@]}")
    else
        after=("${values[@]}")
    fi
done

# An individual review is valid only for the exact Git blob and exact native
# diagnostic location. A changed blob must be reviewed again; an unlisted
# type-check or small-class warning remains actionable. The same register is
# applied independently to both reports, not just the proposed revision.
review_register=verification/reviewed-lint-findings.json
jq -e '
    type == "array" and
    all(.[];
        (.tool == "pylint" or .tool == "prospector-coherent") and
        (.path | type == "string" and endswith(".py")) and
        (.blob | type == "string" and test("^[0-9a-f]{40}$")) and
        (.line | type == "number" and . > 0 and . == floor) and
        (.column | type == "number" and . >= 0 and . == floor) and
        (.reason | type == "string" and length > 0) and
        (.anchor | type == "string" and length > 0) and
        ((.tool == "pylint" and (.code == "C0123" or .code == "R0903")) or
         (.tool == "prospector-coherent" and .code == "unidiomatic-typecheck"))
    ) and
    (length == (unique_by([.tool,.blob,.path,.line,.column,.code]) | length))
' "$review_register" >/dev/null

# Read one exact reviewed diagnostic at most. In particular, neither an
# entire rule nor a class of files is excluded from the raw inventory.
reviewed_structural_count() {
    local report=$1 tool=$2 commit path blob line column code actual matches
    local total=0
    commit=$(cat "$report/source-commit.txt")
    while IFS=$'\t' read -r path blob line column code; do
        actual=$(git rev-parse --verify "$commit:$path" 2>/dev/null) || continue
        [[ "$actual" == "$blob" ]] || continue
        if [[ "$tool" == pylint ]]; then
            matches=$(awk -v prefix="$path:$line:$column: $code:" \
                'index($0, prefix) == 1 {n++} END {print n+0}' \
                "$report/pylint.log")
        else
            matches=$(jq -er --arg path "$path" --arg code "$code" \
                --argjson line "$line" --argjson column "$column" \
                '[.messages[] | select(.source == "pylint" and .code == $code and
                   .location.path == $path and .location.line == $line and
                   .location.character == $column)] | length' \
                "$report/prospector-coherent.log")
        fi
        if (( matches > 1 )); then
            printf 'Ambiguous reviewed diagnostic: %s %s:%s:%s\n' \
                "$tool" "$path" "$line" "$column" >&2
            return 2
        fi
        total=$((total + matches))
    done < <(jq -r --arg tool "$tool" \
        '.[] | select(.tool == $tool) | [.path,.blob,.line,.column,.code] | @tsv' \
        "$review_register")
    printf '%s\n' "$total"
}

# Preserve raw evidence and derive only the explicitly approved actionable
# series. Do not omit other warnings in fixture files. Cap the exceptions
# at their reviewed known multiplicities so newly introduced findings count.
# Coherent Prospector is an independent run whose exact raw equivalence
# was checked by the mandatory native gate.
declare -a actionable_before=() actionable_after=()
for report in "${analyses[@]}"; do
    reviewed_ruff=$(jq -er '[.[] | select(
        .code == "S603" and
        (.filename | endswith("/reporting/provenance.py")) and
        .message == "`subprocess` call: check for execution of untrusted input"
    )] | length | if . > 1 then 1 else . end' "$report/ruff.log")
    prospector_controls=$(jq -er '[.messages[] | select(
        .source == "pydocstyle" and .code == "D103" and
        (.location.path == "tests/fixtures/contract_negative_control.py" or
         .location.path == "tests/fixtures/nonzero_division_lint_probe.py")
    )] | group_by(.location.path) | map(length | if . > 2 then 2 else . end) | add // 0' \
        "$report/prospector-coherent.log")
    pylint_controls=$(awk '
        /^tests\/fixtures\/contract_negative_control\.py:[0-9]+:[0-9]+: R0902:/ {a++}
        /^tests\/fixtures\/contract_negative_control\.py:[0-9]+:[0-9]+: R0124:/ {b++}
        /^tests\/fixtures\/nonzero_division_lint_probe\.py:[0-9]+:[0-9]+: R0902:/ {c++}
        /^tests\/fixtures\/nonzero_division_lint_probe\.py:[0-9]+:[0-9]+: R0124:/ {d++}
        /^tests\/fixtures\/nonzero_division_lint_probe\.py:[0-9]+:[0-9]+: R1716:/ {e++}
        END {print (a>2?2:a)+(b>1?1:b)+(c>2?2:c)+(d>1?1:d)+(e>1?1:e)}
    ' "$report/pylint.log")
    structural_pylint=$(reviewed_structural_count "$report" pylint)
    structural_prospector=$(reviewed_structural_count "$report" prospector-coherent)
    control_count=$(jq -er '.actual_count' "$report/basedpyright-annotated-gate.json")
    # Pinned reviewed exceptions must still be scrutinized in source review;
    # the original diagnostic logs and all mandatory controls are unchanged.
    if [[ "$report" == "${analyses[0]}" ]]; then
        raw=("${before[@]}")
    else
        raw=("${after[@]}")
    fi
    actionable=(
        "${raw[0]}" "${raw[1]}" "$((raw[2] - reviewed_ruff))"
        "$((raw[6] - prospector_controls - structural_prospector))" "$((raw[4] - pylint_controls - structural_pylint))"
        "$((raw[5] - control_count))"
    )
    for n in "${actionable[@]}"; do
        (( n >= 0 ))
    done
    printf 'Reviewed exceptions for %s: Ruff=%s Prospector-style=%s Prospector-controls=%s Pylint-controls=%s BasedPyright-controls=%s\n' \
        "$(cat "$report/source-commit.txt")" "$reviewed_ruff" "$((raw[3] - raw[6]))" \
        "$prospector_controls" "$pylint_controls" "$control_count"
    printf 'Individually reviewed exact-type/interface diagnostics: Prospector=%s Pylint=%s\n' \
        "$structural_prospector" "$structural_pylint"
    if [[ "$report" == "${analyses[0]}" ]]; then
        actionable_before=("${actionable[@]}")
    else
        actionable_after=("${actionable[@]}")
    fi
done

names=(flake8-maintained flake8-complete ruff prospector-raw pylint basedpyright-annotated prospector-coherent basedpyright-upstream)
printf '%-26s %10s %10s %10s %s\n' 'Raw metric' Baseline Candidate '50% max' Result
for i in "${!names[@]}"; do
    maximum=$((before[i] / 2))
    result=PASS
    if (( i >= 6 )); then
        maximum=-
        result=REPORTED
    elif (( after[i] > maximum )); then
        result=FAIL
    fi
    printf '%-26s %10s %10s %10s %s\n' "${names[i]}" "${before[i]}" "${after[i]}" "$maximum" "$result"
done
printf '\n%-26s %10s %10s %10s %s\n' 'Actionable metric' Baseline Candidate Maximum Result
failed=0
for i in "${!actionable_before[@]}"; do
    maximum=$((actionable_before[i] / 2))
    result=PASS
    if (( actionable_after[i] > maximum )); then
        result=FAIL
        failed=1
    fi
    printf '%-26s %10s %10s %10s %s\n' "${names[i]/prospector-raw/prospector}" \
        "${actionable_before[i]}" "${actionable_after[i]}" "$maximum" "$result"
done
if (( failed )); then
    echo 'Actionable 50% gate: FAIL; retain the prior fully validated baseline.' >&2
else
    echo 'Actionable 50% gate: PASS; candidate eligible for baseline review.'
fi
exit "$failed"

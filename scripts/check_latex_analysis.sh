#!/usr/bin/env bash
# Audit tracked LaTeX sources with ChkTeX and the canonical books with LaCheck.
# Researcher/requester: Anders Hellström. AI-assisted tooling.
# Preserve native diagnostics without changing source, proof or simulation data.
set -euo pipefail
cd "$(dirname "$0")/.."

output=${1:-.latex-analysis-results}
mode=${2:-baseline}
case "$mode" in
    baseline|strict) ;;
    *) echo "Usage: bash scripts/check_latex_analysis.sh OUTPUT baseline|strict" >&2; exit 2 ;;
esac
mkdir -p -- "$output"
output=$(realpath -- "$output")
run=$(mktemp -d "$output/run-XXXXXXXX")
printf '%s\n' "${run##*/}" > "$output/latest-run.txt"
printf 'LaTeX analysis reports: %s\n' "$run"
printf 'scope\ttool\tsource\texit_code\tdiagnostics\tresult\n' > "$run/status.tsv"
git rev-parse HEAD > "$run/source-commit.txt"
git status -sb > "$run/source-status.txt"
printf '%s\n' "$mode" > "$run/mode.txt"

# Missing executables are infrastructure failures, not zero diagnostics.
missing=0
for tool in chktex lacheck; do
    if executable=$(command -v "$tool"); then
        printf '%s\t%s\n' "$tool" "$executable" >> "$run/tools.txt"
        sha256sum -- "$executable" >> "$run/tool-digests.txt"
    else
        printf '%s\tMISSING\n' "$tool" >> "$run/tools.txt"
        printf 'Required LaTeX analyzer not installed: %s\n' "$tool" >&2
        missing=1
    fi
done
if (( missing )); then
    echo 'Install chktex and lacheck, then rerun the same source revision.' >&2
    exit 2
fi
if command -v dpkg-query >/dev/null; then
    dpkg-query -W chktex lacheck > "$run/package-versions.txt" 2> "$run/package-versions.stderr" || true
fi

# Enumerate the complete tracked source inventory once, including generated
# table fragments and shared styles. NUL separation preserves path names.
git ls-files -z -- '*.tex' '*.sty' '*.cls' > "$run/latex-files.nul"
test -s "$run/latex-files.nul"
tr '\0' '\n' < "$run/latex-files.nul" > "$run/latex-files.txt"
cp library/latex/books.txt "$run/books.txt"
mkdir -p "$run/controls" "$run/tool-home"

# ChkTeX's default rules and global rc remain in effect. A private HOME
# avoids user-specific rc overrides, and -L keeps line suppressions inactive.
# Do not recurse through inputs here: every tracked source is visited once.
# LaCheck follows includes, so run it from the book's actual build directory.
# Raw streams and exit codes are kept even when a tool fails or times out.
operational_failure=0
control_failure=0
run_analyzer() {
    local scope=$1 tool=$2 source=$3 directory=$4 argument=$5
    local log="$run/$tool/$scope/$source" rc=0 diagnostics=0 result=clean
    mkdir -p -- "$(dirname "$log")"
    if [[ "$tool" == chktex ]]; then
        if (cd "$directory" && env -u CHKTEXRC HOME="$run/tool-home" LC_ALL=C.UTF-8 \
            timeout 60s chktex -q -I0 -H1 -L -v0 -V0 -s ':' "$argument") \
            > "$log.stdout" 2> "$log.stderr"; then
            rc=0
        else
            rc=$?
        fi
        # ChkTeX v0: file:line:column:warning number:message.
        diagnostics=$(awk '/:[0-9]+:[0-9]+:[0-9]+:/ {n++} END {print n+0}' "$log.stdout")
        # Modern ChkTeX: 0 clean, 2 warnings, 3 errors, 1 execution failure.
        # Legacy versions may return 0 even when there are warning records.
        if [[ "$rc" -ne 0 && "$rc" -ne 2 && "$rc" -ne 3 ]] ||
            [[ "$rc" -ne 0 && "$diagnostics" -eq 0 ]]; then
            result=execution-error
        fi
    else
        if (cd "$directory" && env HOME="$run/tool-home" LC_ALL=C.UTF-8 \
            timeout 60s lacheck "$argument") > "$log.stdout" 2> "$log.stderr"; then
            rc=0
        else
            rc=$?
        fi
        # LaCheck normally returns zero even on warnings, and can print
        # include-trace lines. Count location-bearing diagnostics, not traces.
        diagnostics=$(awk '/^".+", line [0-9]+:/ {n++} END {print n+0}' "$log.stdout")
        if [[ "$rc" -ne 0 || -s "$log.stderr" ]]; then
            result=execution-error
        fi
    fi

    if [[ "$result" == execution-error ]]; then
        operational_failure=1
    elif (( diagnostics > 0 )); then
        result=findings
    fi
    if [[ "$scope" == clean-control && "$result" != clean ]] ||
        [[ "$scope" == negative-control && "$result" != findings ]]; then
        control_failure=1
        result="unexpected-$result"
    fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
        "$scope" "$tool" "$source" "$rc" "$diagnostics" "$result" >> "$run/status.tsv"
}

# Verify real tool execution and the diagnostic parser on simple documents.
# Neither fixture is tracked as an intentional finding or a book source.
cat > "$run/controls/clean.tex" <<'TEX'
\documentclass{article}
\begin{document}
A plain sentence.
\end{document}
TEX
cat > "$run/controls/negative.tex" <<'TEX'
\documentclass{article}
\begin{document}
A sentence ... with a reference \ref{example}.
\end{document}
TEX
for tool in chktex lacheck; do
    run_analyzer clean-control "$tool" clean.tex "$run/controls" ./clean.tex
    run_analyzer negative-control "$tool" negative.tex "$run/controls" ./negative.tex
done

# ChkTeX analyzes every tracked TeX/style/class source separately. The path
# is relative to the repository; -I0 prevents duplicate included findings.
source_count=0
while IFS= read -r -d '' source; do
    test -f "$source"
    run_analyzer source chktex "$source" "$PWD" "./$source"
    source_count=$((source_count + 1))
done < "$run/latex-files.nul"

# The same manifest that drives report builds gives the eight context runs.
# Shared input warnings may recur in several books: retain all observations.
book_count=0
while read -r project stem style extra; do
    [[ "$project" =~ ^[a-z0-9-]+$ && "$stem" =~ ^[a-z0-9_]+$ && -z "$extra" ]]
    case "$style" in
        report_style|simulation_style) ;;
        *) echo "Invalid book style: $style" >&2; exit 2 ;;
    esac
    source="analyses/$project/$stem.tex"
    test -f "$source"
    run_analyzer source lacheck "$source" "$PWD/analyses/$project" "./$stem.tex"
    book_count=$((book_count + 1))
done < "$run/books.txt"
[[ "$source_count" -gt 0 && "$book_count" -gt 0 ]]

# Controls do not inflate source findings or disappear into aggregate counts.
# Preserve each execution result and separately total the two raw metrics.
awk -F '\t' '
    BEGIN {print "tool\tinvocations\tdiagnostics\texecution_errors"}
    $1 == "source" {
        runs[$2]++; findings[$2]+=$5
        if ($6 == "execution-error") failures[$2]++
    }
    END {
        print "chktex\t" runs["chktex"]+0 "\t" findings["chktex"]+0 "\t" failures["chktex"]+0
        print "lacheck\t" runs["lacheck"]+0 "\t" findings["lacheck"]+0 "\t" failures["lacheck"]+0
    }
' "$run/status.tsv" > "$run/summary.tsv"
cat "$run/summary.tsv"
if (( operational_failure || control_failure )); then
    echo 'LaTeX analyzer execution or control failure; inspect status.tsv and raw streams.' >&2
    exit 2
fi
if [[ "$mode" == strict ]] &&
    awk -F '\t' '$1 == "source" && $5 > 0 {found=1} END {exit !found}' "$run/status.tsv"; then
    echo 'Strict LaTeX analysis failed: unresolved diagnostics.' >&2
    exit 1
fi
echo "LaTeX analysis completed ($mode); native diagnostics retained."

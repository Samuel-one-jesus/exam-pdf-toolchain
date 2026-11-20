#!/usr/bin/env bash
# Usage: ./build.sh [entry.tex] [pages: 1,3-5] [output-directory] [level-profile]
set -Eeuo pipefail
export LC_ALL=C.UTF-8
tool_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source_file=${1:-"$tool_root/examples/smoke.tex"}
page_spec=${2:-1-3}
output_dir=${3:-"$tool_root/output/pdf/smoke"}
if (($# > 4)) || [[ ! -f "$source_file" || "$source_file" != *.tex ]]; then
    echo 'Usage: build.sh [existing entry.tex] [pages: 1,3-5] [output-directory] [level-profile]' >&2
    exit 1
fi
source_file=$(realpath -- "$source_file")
level_profile=${4:-}
if [[ -z "$level_profile" && "$source_file" == "$tool_root/examples/smoke.tex" ]]; then
    level_profile=chem_intro
fi
[[ -n "$level_profile" ]] || { echo 'Choose an explicit exam-level profile as argument 4 (chem_intro/general_chemistry/custom).' >&2; exit 1; }
mkdir -p -- "$output_dir"
output_dir=$(realpath -- "$output_dir")
job=$(basename -- "$source_file" .tex)
[[ "$job" =~ ^[[:alnum:]_.-]+$ && "$job" != -* ]] || { echo 'Unsafe job name' >&2; exit 1; }
"$tool_root/install-deps.sh"
export TEXINPUTS="$tool_root//:${TEXINPUTS:-}"
python3 "$tool_root/check_equations.py" "$source_file" | tee "$output_dir/chemcheck.txt"
printf 'BUILD CHEMCHECK: %s\n' "$(grep '^SKIPPED ' "$output_dir/chemcheck.txt")" | tee "$output_dir/chemcheck-summary.txt"
python3 "$tool_root/check_answers.py" "$source_file" --profile "$level_profile" \
    --profiles "${EXAM_LEVEL_CONFIG:-$tool_root/config/level_profiles.json}" \
    --level-tolerance "${EXAM_LEVEL_TOLERANCE:-8}"
python3 "$tool_root/check_points.py" "$source_file"
# Only inspect source files actually reachable from this entry, not bad fixtures.
python3 "$tool_root/check_source.py" "$source_file"
cd -- "$(dirname -- "$source_file")"
logs=()
compile_failed=0
for pass in 1 2; do
    pass_log="$output_dir/$job.pass$pass.log"
    # Remove stale diagnostics only inside this explicitly selected build directory.
    rm -f -- "$output_dir/$job.log" "$pass_log"
    status=0
    xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error \
        -recorder -output-directory="$output_dir" "$source_file" \
        >"$output_dir/$job.pass$pass.stdout.txt" 2>&1 || status=$?
    if [[ -f "$output_dir/$job.log" ]]; then
        cp -- "$output_dir/$job.log" "$pass_log"
    else
        cp -- "$output_dir/$job.pass$pass.stdout.txt" "$pass_log"
        status=1
    fi
    logs+=("$pass_log")
    if ((status)); then
        compile_failed=1
        echo "XeLaTeX pass $pass failed ($status): $pass_log" >&2
        break
    fi
done
count_matches() {
    local pattern=$1 file count total=0
    for file in "${logs[@]}"; do
        count=$(grep -c -- "$pattern" "$file" || true)
        total=$((total + count))
    done
    printf '%s' "$total"
}
tex_errors=$(count_matches '^! ')
missing_chars=$(count_matches 'Missing character')
overfull_boxes=$(count_matches 'Overfull \\hbox')
printf 'LOG CHECK: ^! =%s; Missing character=%s; Overfull \\hbox=%s\n' \
    "$tex_errors" "$missing_chars" "$overfull_boxes" | tee "$output_dir/log-summary.txt"
if ((compile_failed || tex_errors || missing_chars || overfull_boxes)); then
    echo 'FAIL compilation/log gate. Inspect pass logs and stdout files.' >&2
    exit 1
fi
# Recorder evidence catches forbidden packages even if loaded transitively.
if grep -Ei '[/\\](ctex[^/\\]*|xeCJK)\.(sty|cls)$' "$output_dir/$job.fls"; then
    echo 'FAIL forbidden package in XeLaTeX recorder' >&2
    exit 1
fi
python3 "$tool_root/render_pages.py" "$output_dir/$job.pdf" "$page_spec" "$output_dir/png"
echo "PASS PDF: $output_dir/$job.pdf"

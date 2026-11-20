#!/usr/bin/env bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
project="$PWD"
state="$project/.state"
mkdir -p "$state/runs"
exec 9>"$state/research.lock"
flock -n 9 || exit 0

pending=$(mktemp -d "$state/runs/batch-XXXXXXXX")
mkdir "$pending/materials"
trap 'rmdir "$pending/materials" "$pending" 2>/dev/null || true' EXIT

kubectl --kubeconfig "$state/kubeconfig" --context kind-cost-research \
    -n cost-research exec deployment/collector -- /collector -export=720h \
    | python3 "$project/analysis/analyze.py" --report "$pending/report.json" \
        --evidence "$pending/materials/experimental_log.md"

if [[ -s "$project/data/codef/19005332/raw/codef.tgz" ]]; then
    printf '\n\n' >> "$pending/materials/experimental_log.md"
    python3 "$project/experiments/codef-cpu/backtest.py" "$project/data/codef/19005332/raw/codef.tgz" >> "$pending/materials/experimental_log.md"
fi
if [[ -s "$state/routing-result.md" ]]; then
    printf '\n\n' >> "$pending/materials/experimental_log.md"
    cat "$state/routing-result.md" >> "$pending/materials/experimental_log.md"
fi
cp "$project/paper/draft.md" "$pending/materials/idea_sparse.md"
if [[ -f "$project/research/reports/Public datasets for Kubernetes cost.md" ]]; then
    printf '\n\n# Dataset and experiment planning notes\n\n' >> "$pending/materials/idea_sparse.md"
    cat "$project/research/reports/Public datasets for Kubernetes cost.md" >> "$pending/materials/idea_sparse.md"
fi
ln -s "$pending" "$pending/latest-link"
mv -Tf "$pending/latest-link" "$state/latest"
printf 'Updated research evidence at %s\n' "$state/latest"

mode=${1:-}
case "$mode" in
    '') exit 0 ;;
    --paper|--scheduled) ;;
    *) printf 'Usage: %s [--paper|--scheduled]\n' "$0" >&2; exit 2 ;;
esac

if [[ -f "$state/paper.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$state/paper.env"
    set +a
fi
milestone=
if [[ "$mode" == --scheduled ]]; then
    [[ "${PAPER_AUTO:-0}" == 1 ]] || exit 0
    milestone=$(python3 - "$pending/report.json" "$state" <<'PY'
import json
from pathlib import Path
import sys

report, state = map(Path, sys.argv[1:])
for window in reversed(json.loads(report.read_text())["windows"]):
    days = window["days"]
    if window["coverage"] >= 0.9 and not (state / f"paper-attempted-{days}").exists():
        print(days)
        break
PY
)
    [[ -n "$milestone" ]] || exit 0
fi
if [[ -z "${PAPER_WRITER_MODEL:-}" ]]; then
    printf 'Paper generation needs PAPER_WRITER_MODEL and credentials in %s/paper.env\n' "$state" >&2
    exit 1
fi
case "$PAPER_WRITER_MODEL" in
    gemini-*)
        if [[ -z "${GEMINI_API_KEY:-}" && ( -z "${VERTEX_AI_PROJECT:-}" || -z "${VERTEX_AI_LOCATION:-}" ) ]]; then
            printf 'Paper generation needs a Gemini key or authenticated Vertex AI configuration\n' >&2
            exit 1
        fi
        ;;
    *)
        if [[ -z "${OPENAI_API_KEY:-}" ]]; then
            printf 'Paper generation needs OPENAI_API_KEY for the configured model\n' >&2
            exit 1
        fi
        ;;
esac
if [[ -x "$state/tex/bin/pdflatex" ]]; then
    export PATH="$state/tex/bin:$PATH"
fi
if ! command -v pdflatex >/dev/null || ! command -v bibtex >/dev/null; then
    printf 'Paper Orchestra needs pdflatex and bibtex on PATH\n' >&2
    exit 1
fi
mkdir -p "$pending/paper"
if [[ -n "$milestone" ]]; then
    printf '%s\n' "$pending" > "$state/paper-attempted-$milestone"
fi
(
    cd "$state/paper-orchestra"
    timeout --kill-after=15s 90m "$state/venv/bin/python" paper_writing_cli.py \
        --raw_materials_dir "$pending/materials" \
        --latex_template_dir "$PWD/templates/iclr2025" \
        --output_dir "$pending/paper" \
        --writer_model_name "$PAPER_WRITER_MODEL" \
        --reflection_model_name "$PAPER_WRITER_MODEL" \
        --use_plotting false
)
if [[ ! -s "$pending/paper/final_paper.pdf" ]]; then
    printf 'Paper Orchestra produced no final PDF. Inspect %s/paper\n' "$pending" >&2
    exit 1
fi
printf 'Generated manuscript at %s/paper/final_paper.pdf\n' "$pending"

#!/usr/bin/env bash
# Run a model on tasks under Harbor (paid: uses the provider key, see below).
#   bash tools/model_run.sh <litellm-model> <attempts> <task>...
#   e.g. bash tools/model_run.sh anthropic/claude-sonnet-5-5 3 fpu-mul-round fpu-add-cancel fpu-convert
# The agent is terminus-2: it calls the model from the host and drives the task box through
# tmux, so the box keeps network_mode = "no-network". The provider key is read by Harbor from
# .env at the repo root (gitignored; this script never prints it), e.g. ANTHROPIC_API_KEY=...
# Three trials run at a time (each box asks for 2 CPUs and 4 GB).
# Summarise afterwards with: python tools/summarize_jobs.py work/jobs/<job-name>
set -uo pipefail
MODEL="$1"; K="$2"; shift 2
ROOT="$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd; })"
HARBOR="${HARBOR:-harbor}"
JOBS="$ROOT/work/jobs"
N="${N_CONCURRENT:-3}"
[ -s "$ROOT/.env" ] || { echo "missing $ROOT/.env with the provider key"; exit 1; }
mkdir -p "$JOBS"
name="model-$(echo "$MODEL" | tr '/:' '--')-$(date +%Y%m%d-%H%M%S)"
inc=()
for t in "$@"; do inc+=(-i "$t"); done   # local tasks match by folder name
echo "job $name: $MODEL, $K attempts each, tasks: $*"
PYTHONIOENCODING=utf-8 "$HARBOR" run -p "$ROOT/tasks" "${inc[@]}" -a terminus-2 -m "$MODEL" \
  -k "$K" -n "$N" -o "$JOBS" --job-name "$name" --env-file "$ROOT/.env" -y \
  > "$JOBS/$name.out" 2>&1
echo "harbor exit $?"
python "$ROOT/tools/summarize_jobs.py" "$JOBS/$name"

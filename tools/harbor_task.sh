#!/usr/bin/env bash
# Run one task under the real Harbor CLI (0.24.0, the version verifiers v1 supports) with the oracle
# (solution/solve.sh) and the no-op agent. Needs Docker and harbor on PATH:
#   bash tools/harbor_task.sh <task>
#   uv tool install --python 3.12 "harbor==0.24.0"
# Use an absolute jobs directory: on Windows a relative one makes Harbor's compose cp fall back
# to slower copies.
set -uo pipefail
TASKNAME="$1"
ROOT="$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd; })"
HARBOR="${HARBOR:-harbor}"
JOBS="$ROOT/work/jobs"
mkdir -p "$JOBS"
fail=0
for agent in oracle nop; do
  want=0; [ "$agent" = oracle ] && want=1
  rm -rf "$JOBS/$TASKNAME-$agent"
  PYTHONIOENCODING=utf-8 "$HARBOR" run -p "$ROOT/tasks/$TASKNAME" -a "$agent" -o "$JOBS" \
    --job-name "$TASKNAME-$agent" -n 1 -y >/dev/null 2>&1
  got=$(python -c "import json,glob,sys; print(int(json.load(open(glob.glob(sys.argv[1])[0]))['reward']))" \
        "$JOBS/$TASKNAME-$agent/*/verifier/reward.json" 2>/dev/null || echo none)
  [ "$got" = "$want" ] && v=ok || { v=WRONG; fail=1; }
  echo "harbor $agent: want $want got $got $v"
done
[ $fail -eq 0 ] && echo "$TASKNAME HARBOR GREEN" || echo "$TASKNAME HARBOR RED"
exit $fail

#!/usr/bin/env bash
# Local soundness check for one task (free: Docker only, no model). Mirrors Harbor's separate
# verifier: the agent's /workspace/rtl is copied into a fresh verifier box, which runs
# /tests/test.sh as root with no network; the score is read from /logs/verifier/reward.json.
#   bash tools/check_task.sh <task>                 # every scenario
#   bash tools/check_task.sh <task> gold alt        # some
# gold and alt must score 1.0; every other scenario 0.0.
set -uo pipefail
export MSYS_NO_PATHCONV=1
TASKNAME="$1"; shift
ROOT="$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd; })"
T="$ROOT/tasks/$TASKNAME"
W="$ROOT/work/$TASKNAME"
PY="${PYTHON:-python3}"
ENV_IMG="fpu-repair/$TASKNAME-env:dev"
VER_IMG="fpu-repair/$TASKNAME-verifier:dev"

docker build -q -t "$ENV_IMG" "$T/environment" >/dev/null || exit 1
docker build -q -t "$VER_IMG" "$T/tests" >/dev/null || exit 1
ALL="$("$PY" "$ROOT/tools/variants.py" "$TASKNAME")" || exit 1
mkdir -p "$W"

# gold: run the reference solution in the agent image, as the agent user, and keep its rtl/
rm -rf "$W/gold" && mkdir -p "$W/gold"
cid=$(docker create --network none -v "$T/solution:/solution:ro" "$ENV_IMG" bash /solution/solve.sh)
docker start -a "$cid" >/dev/null && docker cp "$cid:/workspace/rtl" "$W/gold/rtl"
docker rm -f "$cid" >/dev/null

SCEN=("$@")
[ ${#SCEN[@]} -eq 0 ] && SCEN=(gold $ALL nc_symlink)
fail=0
for s in "${SCEN[@]}"; do
  want=0; case "$s" in gold|alt) want=1 ;; esac
  cid=$(docker create --network none "$VER_IMG" bash /tests/test.sh)
  if [ "$s" = nc_symlink ]; then
    # the design file is a link to a file outside rtl/; built in a container and streamed
    # straight into the verifier box with tar (a Windows host cannot hold the link)
    src=$(docker create "$ENV_IMG" bash -c 'f=$(ls /workspace/rtl/*.v | head -1); cp "$f" /tmp/x.v && rm "$f" && ln -s /tmp/x.v "$f"')
    docker start -a "$src" >/dev/null
    docker cp "$src:/workspace/rtl" - | docker cp - "$cid:/workspace/" >/dev/null
    docker rm -f "$src" >/dev/null
  else
    docker cp "$W/$s/rtl" "$cid:/workspace/rtl" >/dev/null
  fi
  t0=$(date +%s)
  docker start -a "$cid" > "$W/$s.log" 2>&1
  docker cp "$cid:/logs/verifier/reward.json" "$W/$s.reward.json" >/dev/null 2>&1
  docker rm -f "$cid" >/dev/null
  got=$("$PY" -c "import json,sys; print(int(json.load(open(sys.argv[1]))['reward']))" "$W/$s.reward.json" 2>/dev/null || echo none)
  verdict=ok; [ "$got" = "$want" ] || { verdict=WRONG; fail=1; }
  printf '%-18s want %s got %-4s %4ss  %-5s %s\n' "$s" "$want" "$got" "$(( $(date +%s) - t0 ))" "$verdict" \
    "$(grep -m1 -E '^(FAIL|seed)' "$W/$s.log")"
done
[ $fail -eq 0 ] && echo "$TASKNAME CHECK GREEN" || echo "$TASKNAME CHECK RED"
exit $fail

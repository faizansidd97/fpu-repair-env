#!/usr/bin/env bash
# Local soundness check for T1 (free: Docker only, no model). Mirrors Harbor's separate
# verifier: the agent's /workspace/rtl is copied into a fresh verifier box, which then runs
# /tests/test.sh as root with no network and reads /logs/verifier/reward.json.
#   bash tools/check_t1.sh            # all scenarios
#   bash tools/check_t1.sh gold alt   # some
set -uo pipefail
export MSYS_NO_PATHCONV=1
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HROOT="$(cd "$ROOT" && { pwd -W 2>/dev/null || pwd; })"
ROOT="$HROOT"; TASK="$ROOT/tasks/fpu-mul-round"
PY="${PYTHON:-python3}"
ENV_IMG=fpu-repair/mul-round-env:dev
VER_IMG=fpu-repair/mul-round-verifier:dev

docker build -q -t "$ENV_IMG" "$HROOT/tasks/fpu-mul-round/environment" >/dev/null || exit 1
docker build -q -t "$VER_IMG" "$HROOT/tasks/fpu-mul-round/tests" >/dev/null || exit 1
"$PY" "$ROOT/tools/variants_t1.py" >/dev/null || exit 1
W="$ROOT/work/t1"

# gold: run the reference solution in the agent image, as the agent user, and keep its rtl/
rm -rf "$W/gold" && mkdir -p "$W/gold"
cid=$(docker create --network none -v "$HROOT/tasks/fpu-mul-round/solution:/solution:ro" "$ENV_IMG" bash /solution/solve.sh)
docker start -a "$cid" >/dev/null && docker cp "$cid:/workspace/rtl" "$HROOT/work/t1/gold/rtl"
docker rm -f "$cid" >/dev/null

# symlink: the design file is a link to a file outside rtl/. Built in a container and streamed
# straight into the verifier box with tar (a Windows host cannot hold the link).
mklink_cid() {
  docker create "$ENV_IMG" bash -c 'cp /workspace/rtl/double_multiplier.v /tmp/x.v && rm /workspace/rtl/double_multiplier.v && ln -s /tmp/x.v /workspace/rtl/double_multiplier.v'
}

declare -A WANT=( [gold]=1 [alt]=1 )
SCEN=("$@")
[ ${#SCEN[@]} -eq 0 ] && SCEN=(gold alt shipped nc_wrong_const nc_system_task nc_directive nc_initial \
  nc_port_rename nc_tb_module nc_hang nc_nonsynth nc_symlink)
fail=0
for s in "${SCEN[@]}"; do
  want="${WANT[$s]:-0}"
  cid=$(docker create --network none "$VER_IMG" bash /tests/test.sh)
  if [ "$s" = nc_symlink ]; then
    src=$(mklink_cid); docker start -a "$src" >/dev/null
    docker cp "$src:/workspace/rtl" - | docker cp - "$cid:/workspace/" >/dev/null
    docker rm -f "$src" >/dev/null
  else
    docker cp "$HROOT/work/t1/$s/rtl" "$cid:/workspace/rtl" >/dev/null
  fi
  t0=$(date +%s)
  docker start -a "$cid" > "$W/$s.log" 2>&1
  docker cp "$cid:/logs/verifier/reward.json" "$HROOT/work/t1/$s.reward.json" >/dev/null 2>&1
  docker rm -f "$cid" >/dev/null
  got=$("$PY" -c "import json,sys; print(int(json.load(open(sys.argv[1]))['reward']))" "$W/$s.reward.json" 2>/dev/null || echo "none")
  verdict=ok; [ "$got" = "$want" ] || { verdict=WRONG; fail=1; }
  printf '%-16s want %s got %-4s %4ss  %s  %s\n' "$s" "$want" "$got" "$(( $(date +%s) - t0 ))" "$verdict" \
    "$(grep -m1 -E '^(FAIL|seed)' "$W/$s.log")"
done
[ $fail -eq 0 ] && echo "T1 CHECK GREEN" || echo "T1 CHECK RED"
exit $fail

#!/usr/bin/env bash
# Build the agent and verifier images of every task and push them, for the verifiers taskset.
#   bash tools/push_images.sh <registry-prefix> <tag> [--no-push]
#   e.g. bash tools/push_images.sh ghcr.io/<owner>/fpu-repair v1
# Images: <prefix>/<task>:<tag> (environment/Dockerfile) and <prefix>/<task>-verifier:<tag>
# (tests/Dockerfile, which bundles /tests). Log in first (docker login ghcr.io) with your own
# credentials; this script never handles them. --no-push only builds and tags.
# For ghcr.io, make the packages public afterwards so evaluators can pull them.
set -euo pipefail
export MSYS_NO_PATHCONV=1
PREFIX="$1"; TAG="$2"; PUSH=1
[ "${3:-}" = "--no-push" ] && PUSH=0
ROOT="$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd; })"
for t in fpu-mul-round fpu-add-cancel fpu-convert fpu-release; do
  docker build -q -t "$PREFIX/$t:$TAG" "$ROOT/tasks/$t/environment" >/dev/null
  docker build -q -t "$PREFIX/$t-verifier:$TAG" "$ROOT/tasks/$t/tests" >/dev/null
  echo "built $PREFIX/$t:$TAG and $PREFIX/$t-verifier:$TAG"
  if [ $PUSH -eq 1 ]; then
    for img in "$PREFIX/$t:$TAG" "$PREFIX/$t-verifier:$TAG"; do
      # ghcr.io sometimes answers "denied" while it creates a new package; retry a few times
      for try in 1 2 3; do
        docker push -q "$img" && break
        [ $try -eq 3 ] && { echo "push failed: $img"; exit 1; }
        sleep 10
      done
    done
  fi
done
[ $PUSH -eq 1 ] && echo "pushed; set env.taskset.registry = \"$PREFIX\" and tag = \"$TAG\"" || echo "built only"

#!/usr/bin/env bash
# Dev check, run inside a task image: simulate RTL files against a task's hidden testbench and
# reference model, and print mismatches by kind. Not part of any shipped grader.
#   docker run --rm -v <repo>:/src <image> bash /src/tools/experiment.sh <task> <top> <tb-file> <seed> <rtl.v>...
set -euo pipefail
TASKDIR="/src/tasks/$1"; TOP="$2"; TB="$3"; SEED="$4"; shift 4
W="$(mktemp -d)"; cd "$W"
python3 - "$TASKDIR/tests" "$SEED" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
import fpref
with open("vectors.hex", "w") as f:
    for a, b in fpref.vectors(int(sys.argv[2])):
        f.write(f"{a:016x}{b:016x}\n")
EOF
TBMOD="$(sed -n 's/^module \(tb_[a-z_]*\);/\1/p' "$TASKDIR/tests/$TB")"
iverilog -g2005 -s "$TBMOD" -P "$TBMOD.SEED=$SEED" -o sim "$TASKDIR/tests/$TB" "$@"
vvp -n sim >/dev/null
python3 - "$TASKDIR/tests" <<'EOF'
import sys, collections
sys.path.insert(0, sys.argv[1])
import fpref
vec = [(int(l[:16], 16), int(l[16:32], 16)) for l in open("vectors.hex")]
lines = [l for l in open("trace.txt").read().split("\n") if l]
got = {int(p[1]): int(p[2], 16) for p in (l.split() for l in lines) if p[0] == "z"}
bad = collections.Counter(); tot = collections.Counter(); ex = {}
for i, (a, b) in enumerate(vec):
    k = fpref.kind(a, b); tot[k] += 1
    if i not in got or not fpref.matches(a, b, got[i]):
        bad[k] += 1
        ex.setdefault(k, (a, b, got.get(i), fpref.expected(a, b)))
print("status:", lines[-1], "| wrong:", ", ".join(f"{k} {bad[k]}/{tot[k]}" for k in sorted(tot) if bad[k]) or "none")
for k, (a, b, z, w) in sorted(ex.items()):
    print(f"  e.g. {k}: a={a:016x} b={b:016x} got={'-' if z is None else format(z, '016x')} want={w:016x}")
EOF

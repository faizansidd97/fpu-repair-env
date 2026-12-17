#!/usr/bin/env bash
# Dev check, run inside the task image: simulate an RTL file against the hidden testbench and the
# reference model, and print mismatches by kind. Not part of the shipped grader.
#   docker run --rm -v <repo>:/src fpu-repair/mul-round-env:dev bash /src/tools/experiment_t1.sh <rtl.v> [seed]
set -euo pipefail
RTL="$1"; SEED="${2:-7}"
T=/src/tasks/fpu-mul-round/tests
W="$(mktemp -d)"; cd "$W"
python3 - "$SEED" <<'EOF'
import sys
sys.path.insert(0, "/src/tasks/fpu-mul-round/tests")
import fpref
v = fpref.vectors(int(sys.argv[1]))
with open("vectors.hex", "w") as f:
    for a, b in v:
        f.write(f"{a:016x}{b:016x}\n")
EOF
iverilog -g2005 -s tb_dmul_hidden -P tb_dmul_hidden.SEED="$SEED" -o sim "$T/tb_dmul.v" "$RTL"
start=$(date +%s); vvp -n sim >/dev/null; echo "sim seconds: $(( $(date +%s) - start ))"
python3 - <<'EOF'
import sys, collections
sys.path.insert(0, "/src/tasks/fpu-mul-round/tests")
import fpref
vec = [(int(l[:16], 16), int(l[16:32], 16)) for l in open("vectors.hex")]
lines = open("trace.txt").read().split("\n")
got = {}
for l in lines:
    p = l.split()
    if p and p[0] == "z":
        got[int(p[1])] = int(p[2], 16)
print("trace tail:", [l for l in lines if l][-1], "results", len(got), "of", len(vec))
bad = collections.Counter(); tot = collections.Counter(); ex = {}
for i, (a, b) in enumerate(vec):
    k = fpref.kind(a, b); tot[k] += 1
    if i not in got or not fpref.matches(a, b, got[i]):
        bad[k] += 1
        ex.setdefault(k, (a, b, got.get(i), fpref.expected(a, b)))
for k in sorted(tot):
    print(f"{k:18s} {bad[k]:5d} / {tot[k]}")
for k, (a, b, z, w) in ex.items():
    print(f"example {k}: a={a:016x} b={b:016x} got={z if z is None else format(z,'016x')} want={w:016x}")
EOF

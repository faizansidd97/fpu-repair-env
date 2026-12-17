#!/usr/bin/env bash
# Dev check for the converters, run inside a task image with the repo at /src: simulate one
# converter against lib/tb_unary.v and lib/fpconv.py and print mismatches by kind.
#   docker run --rm -v <repo>:/src <image> bash /src/tools/experiment_conv.sh <top> <iw> <ow> <seed> <rtl.v>...
set -euo pipefail
TOP="$1"; IW="$2"; OW="$3"; SEED="$4"; shift 4
W="$(mktemp -d)"; cd "$W"
sed -e "s/@DUT@/$TOP/g" -e "s/@TB@/tb_${TOP}_hidden/g" -e "s/@IW@/$IW/g" -e "s/@OW@/$OW/g" \
  /src/lib/tb_unary.v > tb.v
python3 - "$TOP" "$SEED" "$IW" <<'EOF'
import sys
sys.path.insert(0, "/src/lib")
import fpconv
top, seed, iw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with open(f"{top}.hex", "w") as f:
    for a in fpconv.vectors(top, seed):
        f.write(f"{a:0{iw // 4}x}\n")
EOF
iverilog -g2005 -s "tb_${TOP}_hidden" -P "tb_${TOP}_hidden.SEED=$SEED" -o sim tb.v "$@"
vvp -n sim >/dev/null
python3 - "$TOP" <<'EOF'
import sys, collections
sys.path.insert(0, "/src/lib")
import fpconv
top = sys.argv[1]
vec = [int(l, 16) for l in open(f"{top}.hex")]
lines = [l for l in open(f"{top}.trace").read().split("\n") if l]
got = {int(p[1]): int(p[2], 16) for p in (l.split() for l in lines) if p[0] == "z"}
bad = collections.Counter(); tot = collections.Counter(); ex = {}
for i, a in enumerate(vec):
    k = fpconv.kind(top, a); tot[k] += 1
    if i not in got or not fpconv.matches(top, a, got[i]):
        bad[k] += 1
        ex.setdefault(k, (a, got.get(i), fpconv.REF[top](a)))
print("status:", lines[-1], "| wrong:", ", ".join(f"{k} {bad[k]}/{tot[k]}" for k in sorted(tot) if bad[k]) or "none")
for k, (a, z, w) in sorted(ex.items()):
    print(f"  e.g. {k}: a={a:x} got={'-' if z is None else format(z, '08x')} want={w:08x}")
EOF

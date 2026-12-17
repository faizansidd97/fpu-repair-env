#!/usr/bin/env bash
# Dev check for any of the twelve modules, run inside a task image with the repo at /src:
# simulate one module against lib/tb_{unary,binary}.v and lib/fpall.py, print mismatches by kind.
#   docker run --rm -v <repo>:/src <image> bash /src/tools/experiment_all.sh <top> <seed> <rtl.v>...
set -euo pipefail
TOP="$1"; SEED="$2"; shift 2
W="$(mktemp -d)"; cd "$W"
python3 - "$TOP" "$SEED" <<'PY'
import sys
sys.path.insert(0, "/src/lib")
import fpall
top, seed = sys.argv[1], int(sys.argv[2])
k, fin, fout, iw, ow, _ = fpall.MODULES[top]
tb = open(f"/src/lib/tb_{k}.v").read().replace("@DUT@", top).replace("@TB@", f"tb_{top}_hidden")
tb = tb.replace("@W@", str(iw)).replace("@IW@", str(iw)).replace("@OW@", str(ow))
open("tb.v", "w").write(tb)
with open(f"{top}.hex", "w") as f:
    for v in fpall.vectors(top, seed):
        f.write((f"{v[0]:0{iw // 4}x}{v[1]:0{iw // 4}x}" if k == "binary" else f"{v:0{iw // 4}x}") + "\n")
PY
iverilog -g2005 -s "tb_${TOP}_hidden" -P "tb_${TOP}_hidden.SEED=$SEED" -o sim tb.v "$@"
vvp -n sim >/dev/null
python3 - "$TOP" <<'PY'
import sys, collections
sys.path.insert(0, "/src/lib")
import fpall
top = sys.argv[1]
k, fin, fout, iw, ow, _ = fpall.MODULES[top]
d = iw // 4
vec = [(int(l[:d], 16), int(l[d:2 * d], 16)) if k == "binary" else (int(l, 16), None)
       for l in open(f"{top}.hex").read().split()]
lines = [l for l in open(f"{top}.trace").read().split("\n") if l]
got = {int(p[1]): int(p[2], 16) for p in (l.split() for l in lines) if p[0] == "z" and "x" not in p[2] and "z" not in p[2]}
bad = collections.Counter(); tot = collections.Counter(); ex = {}
for i, (a, b) in enumerate(vec):
    c = fpall.kind(top, a, b); tot[c] += 1
    if i not in got or not fpall.matches(top, got[i], a, b):
        bad[c] += 1
        ex.setdefault(c, (a, b, got.get(i), fpall.expected(top, a, b)))
print(f"{top}: status {lines[-1]} | wrong:", ", ".join(f"{c} {bad[c]}/{tot[c]}" for c in sorted(tot) if bad[c]) or "none")
for c, (a, b, z, w) in sorted(ex.items()):
    print(f"    e.g. {c}: a={a:x}" + ("" if b is None else f" b={b:x}") + f" got={'-' if z is None else format(z, 'x')} want={w:x}")
PY

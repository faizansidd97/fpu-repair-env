#!/bin/bash
# Reference solution.
# double_to_float.v, both rounding paths: round ties to even (the fraction's low bit joins the
# round-up test) and add the increment to exponent and fraction together, so a carry out of
# the fraction moves into the exponent (up to infinity, or from the largest subnormal to the
# smallest normal number).
# int_to_float.v: take the sticky bit after normalisation, from the bits below the round bit.
set -euo pipefail
python3 - /workspace/rtl/double_to_float.v /workspace/rtl/int_to_float.v <<'PY'
import sys
d2f, i2f = sys.argv[1], sys.argv[2]


def edit(path, pairs):
    t = open(path).read()
    for old, new in pairs:
        assert t.count(old) == 1, old
        t = t.replace(old, new)
    open(path, "w").write(t)


edit(d2f, [
    ("            if (a[28] && (a[27] || a[26:0])) begin\n"
     "                z[22:0] <= a[51:29] + 1;\n"
     "            end else begin\n"
     "                z[22:0] <= a[51:29];\n"
     "            end\n",
     "            z[22:0] <= a[51:29];\n"
     "            if (a[28] && (a[27] || a[26:0] != 0 || a[29])) begin\n"
     "                z[30:0] <= {a[62:52] - 11'd896, a[51:29]} + 1;\n"
     "            end\n"),
    ("            if (guard && (round || sticky)) begin\n"
     "                z[22:0] <= z_m + 1;\n",
     "            if (guard && (round || sticky || z_m[0])) begin\n"
     "                z[30:0] <= {7'd0, z_m} + 1;\n"),
])
edit(i2f, [
    ("        sticky <= value[5:0] != 0;\n", ""),
    ("          round_bit <= z_r[6];\n",
     "          round_bit <= z_r[6];\n          sticky <= z_r[5:0] != 0;\n"),
])
PY

#!/bin/bash
# Reference solution: the rounding step must carry into the exponent when the whole 53-bit
# significand is ones, not when only the low 24 bits are (the single-precision constant).
set -euo pipefail
f=/workspace/rtl/double_multiplier.v
grep -q "if (z_m == 53'hffffff) begin" "$f"
sed -i "s/if (z_m == 53'hffffff) begin/if (z_m == 53'h1fffffffffffff) begin/" "$f"
grep -q "if (z_m == 53'h1fffffffffffff) begin" "$f"

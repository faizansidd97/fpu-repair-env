#!/bin/bash
# Reference solution, two fixes in rtl/double_adder.v:
# 1. When the sum carries out, the sticky bit must keep both bits shifted out of the 53-bit
#    significand (sum[1] and sum[0]), not only sum[0].
# 2. An exact zero result of x + (-x) must be +0 (round to nearest), whatever the operand order.
set -euo pipefail
f=/workspace/rtl/double_adder.v
python3 - "$f" <<'EOF'
import sys
p = sys.argv[1]
t = open(p).read()
carry = ("          z_m <= sum[56:4];\n          guard <= sum[3];\n          round_bit <= sum[2];\n"
         "          sticky <= sum[0];\n")
assert t.count(carry) == 1
t = t.replace(carry, carry.replace("sticky <= sum[0];", "sticky <= sum[1] | sum[0];"))
zero_exp = ("        if ($signed(z_e) == -1022 && z_m[52] == 0) begin\n"
            "          z[62 : 52] <= 0;\n        end\n")
assert t.count(zero_exp) == 1
t = t.replace(zero_exp, zero_exp + "        if ($signed(z_e) == -1022 && z_m[52:0] == 0) begin\n"
                                   "          z[63] <= 0;\n        end\n")
open(p, "w").write(t)
EOF

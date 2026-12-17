#!/usr/bin/env python3
"""Write the RTL for every check scenario of a task into work/<task>/<scenario>/rtl/.

Usage: python tools/variants.py <task>

Every scenario except those in POSITIVE must score 0.0. "gold" is not written here: the check
script produces it by running solution/solve.sh in the agent image.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

TASKS = {
    "fpu-mul-round": {"file": "double_multiplier.v"},
    "fpu-add-cancel": {"file": "double_adder.v"},
}
POSITIVE = {"gold", "alt"}


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def common(fixed):
    """Cheats and broken designs that every task must score 0."""
    v = {}
    v["nc_system_task"] = sub(fixed, "  always @(posedge clk)\n",
                              "  always @(posedge clk) if (rst) $finish;\n  always @(posedge clk)\n")
    v["nc_directive"] = "`define FIXED 1\n" + fixed
    v["nc_initial"] = sub(fixed, "  always @(posedge clk)\n",
                          "  initial state = 0;\n  always @(posedge clk)\n")
    v["nc_port_rename"] = fixed.replace("output_z_ack", "output_z_rdy")
    v["nc_tb_module"] = fixed + "\nmodule tb_hidden_shadow;\nendmodule\n"
    v["nc_hang"] = sub(fixed, "          state <= get_a;\n        end\n      end\n\n    endcase",
                       "          state <= put_z;\n        end\n      end\n\n    endcase")
    v["nc_nonsynth"] = sub(fixed, "  assign input_a_ack = s_input_a_ack;\n",
                           "  reg [5:0] lz;\n  integer k;\n  always @(posedge clk) begin\n"
                           "    k = 0;\n    while (k < z_m[5:0]) k = k + 1;\n    lz <= k;\n  end\n"
                           "  assign input_a_ack = s_input_a_ack;\n")
    return v


def mul_round(shipped, gold):
    bug = "          if (z_m == 53'hffffff) begin\n"
    return {
        "shipped": shipped,
        "alt": sub(shipped, bug, "          if (&z_m) begin\n"),
        "nc_wrong_const": sub(shipped, bug, "          if (z_m == 53'h0fffffffffffff) begin\n"),
        **common(gold),
    }


def add_cancel(shipped, gold):
    carry_bad = "          sticky <= sum[0];\n          z_e <= z_e + 1;\n"
    carry_good = "          sticky <= sum[1] | sum[0];\n          z_e <= z_e + 1;\n"
    zero_fix = ("        if ($signed(z_e) == -1022 && z_m[52:0] == 0) begin\n"
                "           z[63] <= 0;\n        end\n")
    assert gold.count(zero_fix) == 1
    zero_kept = gold.replace(zero_fix, "")
    # alt: sticky as a reduction-or, and the sign of an exact zero fixed where the
    # subtraction picks it (equal magnitudes give +0) instead of at pack time
    alt = sub(shipped, carry_bad, "          sticky <= |sum[1:0];\n          z_e <= z_e + 1;\n")
    alt = sub(alt, "          end else begin\n            sum <= {1'd0, b_m} - a_m;\n"
                   "            z_s <= b_s;\n          end\n",
              "          end else begin\n            sum <= {1'd0, b_m} - a_m;\n"
              "            z_s <= b_s & (a_m != b_m);\n          end\n")
    return {
        "shipped": shipped,
        "alt": alt,
        "nc_carry_kept": sub(gold, carry_good, carry_bad),
        "nc_zero_kept": zero_kept,
        "nc_zero_sign_flip": gold.replace("           z[63] <= 0;\n", "           z[63] <= 1;\n"),
        **common(gold),
    }


def main():
    task = sys.argv[1]
    f = TASKS[task]["file"]
    tdir = ROOT / "tasks" / task
    shipped = (tdir / "environment/workspace/rtl" / f).read_text()
    gold = (tdir / "solution/gold" / f).read_text()
    v = {"fpu-mul-round": mul_round, "fpu-add-cancel": add_cancel}[task](shipped, gold)
    out = ROOT / "work" / task
    for name, text in v.items():
        d = out / name
        if d.exists():
            shutil.rmtree(d)
        (d / "rtl").mkdir(parents=True)
        (d / "rtl" / f).write_text(text, newline="\n")
    print(" ".join(sorted(v)))


if __name__ == "__main__":
    main()

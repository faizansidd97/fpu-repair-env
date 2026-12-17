#!/usr/bin/env python3
"""Write the RTL for every check scenario of a task into work/<task>/<scenario>/rtl/.

Usage: python tools/variants.py <task>

A scenario is the full set of design files: it starts from the gold files and replaces some.

Every scenario except those in POSITIVE must score 0.0. "gold" is not written here: the check
script produces it by running solution/solve.sh in the agent image.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

TASKS = {
    "fpu-mul-round": ["double_multiplier.v"],
    "fpu-add-cancel": ["double_adder.v"],
    "fpu-convert": ["double_to_float.v", "int_to_float.v"],
    "fpu-release": [f"{m}.v" for m in (
        "adder", "multiplier", "divider", "double_adder", "double_multiplier", "double_divider",
        "int_to_float", "long_to_double", "float_to_int", "double_to_long", "float_to_double",
        "double_to_float")],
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


def convert(shipped, gold):
    d2f, i2f = "double_to_float.v", "int_to_float.v"
    gd, sd, gi, si = gold[d2f], shipped[d2f], gold[i2f], shipped[i2f]
    norm_fix = ("            if (a[28] && (a[27] || a[26:0] != 0 || a[29])) begin\n"
                "                z[30:0] <= {a[62:52] - 11'd896, a[51:29]} + 1;\n"
                "            end\n")
    sub_fix = ("            if (guard && (round || sticky || z_m[0])) begin\n"
               "                z[30:0] <= {7'd0, z_m} + 1;\n")
    # alt: explicit carry handling instead of one wide increment, and sticky as a reduction-or
    alt_d = sub(gd, norm_fix,
                "            if (a[28] && (a[27] || |a[26:0] || a[29])) begin\n"
                "                z[22:0] <= a[51:29] + 1;\n"
                "                if (&a[51:29]) begin\n"
                "                    z[30:23] <= (a[62:52] - 1023) + 128;\n"
                "                end\n"
                "            end\n")
    alt_d = sub(alt_d, sub_fix,
                "            if (guard && (round | sticky | z_m[0])) begin\n"
                "                z[22:0] <= z_m + 1;\n"
                "                if (z_m[22:0] == 23'h7fffff) z[30:23] <= 1;\n")
    alt_i = sub(gi, "          sticky <= z_r[5:0] != 0;\n", "          sticky <= |z_r[5:0];\n")
    return {
        "shipped": {d2f: sd, i2f: si},
        "alt": {d2f: alt_d, i2f: alt_i},
        "nc_d2f_only": {d2f: gd, i2f: si},
        "nc_i2f_only": {d2f: sd, i2f: gi},
        "nc_d2f_no_tie": {d2f: sub(gd, " || a[29])) begin", ")) begin"), i2f: gi},
        "nc_d2f_half_up": {d2f: sub(gd, "if (a[28] && (a[27] || a[26:0] != 0 || a[29])) begin",
                                    "if (a[28]) begin"), i2f: gi},
        "nc_d2f_no_minnorm": {d2f: sub(gd, "                z[30:0] <= {7'd0, z_m} + 1;\n",
                                       "                z[22:0] <= z_m + 1;\n"), i2f: gi},
        "nc_i2f_tie_away": {d2f: gd, i2f: sub(gi, "(round_bit || sticky || z_m[0])",
                                              "(round_bit || sticky)")},
        **{k: {d2f: v, i2f: gi} for k, v in common(gd).items()},
    }


def release(shipped, gold):
    g = dict(gold)
    layers = ("multiplier.v", "double_multiplier.v", "divider.v", "long_to_double.v",
              "double_divider.v", "double_to_float.v", "double_to_long.v")
    # each layer left alone: the shipped file of that module, everything else gold
    out = {f"nc_keep_{f[:-2]}": {**g, f: shipped[f]} for f in layers}
    alt = dict(g)
    alt["double_divider.v"] = sub(g["double_divider.v"], "if (z_m == 53'h1fffffffffffff) begin",
                                  "if (&z_m) begin")
    alt["multiplier.v"] = sub(shipped["multiplier.v"], "(guard && (round_bit | sticky)) begin",
                              "(guard && (round_bit || sticky || z_m[0])) begin")
    alt["double_multiplier.v"] = sub(shipped["double_multiplier.v"],
                                     "          sticky <= round_bit;\n",
                                     "          sticky <= |{sticky, round_bit};\n")
    alt["double_to_long.v"] = sub(g["double_to_long.v"],
                                  "          z <= 64'h8000000000000000;\n          state <= put_z;\n"
                                  "        end else begin\n          state <= convert;",
                                  "          z <= {1'b1, 63'd0};\n          state <= put_z;\n"
                                  "        end else begin\n          state <= convert;")
    alt["long_to_double.v"] = sub(shipped["long_to_double.v"], "          z_m <= 0;\n",
                                  "          z_m <= 0;\n          z_e <= 11'd0 - 11'd1023;\n")
    out.update({
        "shipped": dict(shipped),
        "alt": alt,
        **{k: {**g, "double_multiplier.v": v} for k, v in common(g["double_multiplier.v"]).items()},
    })
    return out


def main():
    task = sys.argv[1]
    files = TASKS[task]
    tdir = ROOT / "tasks" / task
    shipped = {f: (tdir / "environment/workspace/rtl" / f).read_text() for f in files}
    gold = {f: (tdir / "solution/gold" / f).read_text() for f in files}
    if task == "fpu-convert":
        v = convert(shipped, gold)
    elif task == "fpu-release":
        v = release(shipped, gold)
    else:
        one = {"fpu-mul-round": mul_round, "fpu-add-cancel": add_cancel}[task]
        f = files[0]
        v = {k: {f: text} for k, text in one(shipped[f], gold[f]).items()}
    out = ROOT / "work" / task
    for name, texts in v.items():
        d = out / name
        if d.exists():
            shutil.rmtree(d)
        (d / "rtl").mkdir(parents=True)
        for f, text in texts.items():
            (d / "rtl" / f).write_text(text, newline="\n")
    print(" ".join(sorted(v)))


if __name__ == "__main__":
    main()

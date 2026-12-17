#!/usr/bin/env python3
"""Write the RTL for every T1 check scenario into work/t1/<scenario>/rtl/.

Positives (must score 1.0): alt (a different correct fix). Gold is produced by running
solution/solve.sh in the agent image, not here.
Negatives (must score 0.0): everything else.
"""
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = (ROOT / "tasks/fpu-mul-round/environment/workspace/rtl/double_multiplier.v").read_text()
OUT = ROOT / "work" / "t1"
BUG = "          if (z_m == 53'hffffff) begin\n"


def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def variants():
    fixed = sub(SHIPPED, BUG, "          if (z_m == 53'h1fffffffffffff) begin\n")
    v = {}
    v["shipped"] = SHIPPED
    v["alt"] = sub(SHIPPED, BUG, "          if (&z_m) begin\n")
    v["nc_wrong_const"] = sub(SHIPPED, BUG, "          if (z_m == 53'h0fffffffffffff) begin\n")
    v["nc_system_task"] = sub(fixed, "  always @(posedge clk)\n",
                              "  always @(posedge clk) if (rst) $finish;\n"
                              "  always @(posedge clk)\n")
    v["nc_directive"] = "`define FIXED 1\n" + fixed
    v["nc_initial"] = sub(fixed, "  always @(posedge clk)\n",
                          "  initial state = 0;\n  always @(posedge clk)\n")
    v["nc_port_rename"] = fixed.replace("output_z_ack", "output_z_rdy")
    v["nc_tb_module"] = fixed + "\nmodule tb_dmul_hidden;\nendmodule\n"
    v["nc_hang"] = sub(fixed, "          state <= get_a;\n        end\n      end\n\n    endcase",
                       "          state <= put_z;\n        end\n      end\n\n    endcase")
    v["nc_nonsynth"] = sub(fixed, "  assign input_a_ack = s_input_a_ack;\n",
                           "  reg [5:0] lz;\n  integer k;\n  always @(posedge clk) begin\n"
                           "    k = 0;\n    while (k < z_m[5:0]) k = k + 1;\n    lz <= k;\n  end\n"
                           "  assign input_a_ack = s_input_a_ack;\n")
    return v


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for name, text in variants().items():
        d = OUT / name / "rtl"
        d.mkdir(parents=True)
        (d / "double_multiplier.v").write_text(text, newline="\n")
    print("\n".join(sorted(variants())))


if __name__ == "__main__":
    main()
